#!/usr/bin/env python3
"""What would it cost to transcribe a whole podcast? Search Apple's public podcast directory, read the show's public RSS
feed, add up the episode lengths and price them at Speech is Cheap's rates.

Two routes, behind nginx on modelmarket.dev (deploy/nginx/snippets/podcast-catalogue.conf):

    GET /services/podcast-catalogue/search?q=<name>    up to eight shows from the iTunes Search API
    GET /services/podcast-catalogue/feed?id=<number>   one show: episodes, total length and the two prices

A feed is chosen only by its Apple directory id, never by a URL the visitor sends, and the feed's own URL is read only
at a public address: the name is resolved once, every address must be global, and the connection goes to the checked
address (no second lookup an attacker could answer differently). Redirects are checked the same way, at most three.
A feed is read up to 25 MB within 20 seconds; results are kept for six hours; at most four feeds are read at once.
Nothing about the visitor is stored here; nginx keeps its usual access log.

Prices (Speech is Cheap, checked 2026-12-17): x402 jobs cost 0.01 USDC per started five minutes of each file, and the
pay-as-you-go card plan $0.002 per audio minute. Standard library only, Python 3.10+.

    python3 server.py --port 9471
"""
from __future__ import annotations

import argparse
import http.client
import io
import ipaddress
import json
import math
import re
import socket
import ssl
import threading
import time
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, quote, urlsplit

USER_AGENT = "ModelMarket-podcast-catalogue/1.0 (+https://modelmarket.dev/services/podcast-catalogue)"
ITUNES = "itunes.apple.com"
ARTWORK = re.compile(r"^https://is\d+-ssl\.mzstatic\.com/[\w./%-]+\.(?:jpg|png|webp)$")
MAX_FEED = 25 * 1024 * 1024
FEED_SECONDS = 20
CACHE_SECONDS = 6 * 3600
CACHE_MAX = 500
MAX_DURATION = 24 * 3600
RECENT_EPISODES = 5
ITUNES_NS = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"
X402_PER_BLOCK, BLOCK_SECONDS = 1, 300      # cents per started five minutes of one file
CARD_PER_MINUTE = 0.2                       # cents per audio minute

_cache: dict[str, tuple[float, dict]] = {}
_cache_lock = threading.Lock()
_feeds = threading.BoundedSemaphore(4)


class Refused(Exception):
    """A request we will not make or a feed we cannot use; the message is safe to show."""


def public_address(host: str, port: int, resolver=socket.getaddrinfo) -> str:
    try:
        infos = resolver(host, port, type=socket.SOCK_STREAM)
    except (socket.gaierror, UnicodeError) as exc:
        raise Refused("the feed's host does not resolve") from exc
    addresses = sorted({info[4][0] for info in infos})
    if not addresses:
        raise Refused("the feed's host does not resolve")
    for address in addresses:
        ip = ipaddress.ip_address(address.split("%", 1)[0])
        if not ip.is_global or ip.is_multicast:
            raise Refused("the feed's host is not a public address")
    return next((a for a in addresses if ":" not in a), addresses[0])


class _PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self, host, address, port, timeout):
        super().__init__(host, port, timeout=timeout, context=ssl.create_default_context())
        self._address = address

    def connect(self):
        sock = socket.create_connection((self._address, self.port), self.timeout)
        self.sock = self._context.wrap_socket(sock, server_hostname=self.host)


class _PinnedHTTP(http.client.HTTPConnection):
    def __init__(self, host, address, port, timeout):
        super().__init__(host, port, timeout=timeout)
        self._address = address

    def connect(self):
        self.sock = socket.create_connection((self._address, self.port), self.timeout)


def fetch(url: str, limit: int, deadline: float, resolver=socket.getaddrinfo, accept="*/*") -> bytes:
    for _ in range(4):
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password:
            raise Refused("the feed address is not a public web address")
        port = parts.port or (443 if parts.scheme == "https" else 80)
        address = public_address(parts.hostname, port, resolver)
        left = deadline - time.monotonic()
        if left <= 0:
            raise Refused("the feed took too long")
        cls = _PinnedHTTPS if parts.scheme == "https" else _PinnedHTTP
        conn = cls(parts.hostname, address, port, timeout=min(left, 15))
        path = (parts.path or "/") + (("?" + parts.query) if parts.query else "")
        try:
            conn.request("GET", path, headers={"User-Agent": USER_AGENT, "Accept": accept,
                                               "Accept-Encoding": "identity"})
            resp = conn.getresponse()
            if resp.status in (301, 302, 303, 307, 308):
                location = resp.getheader("Location") or ""
                url = location if "://" in location else f"{parts.scheme}://{parts.netloc}{location}"
                continue
            if resp.status != 200:
                raise Refused(f"the feed answered HTTP {resp.status}")
            body = io.BytesIO()
            while True:
                if time.monotonic() > deadline:
                    raise Refused("the feed took too long")
                chunk = resp.read(65536)
                if not chunk:
                    return body.getvalue()
                body.write(chunk)
                if body.tell() > limit:
                    raise Refused("the feed is larger than 25 MB")
        except (OSError, http.client.HTTPException, ssl.SSLError) as exc:
            raise Refused("the feed could not be read") from exc
        finally:
            conn.close()
    raise Refused("the feed redirects too many times")


def itunes(path: str, deadline: float) -> dict:
    raw = fetch(f"https://{ITUNES}{path}", 2 * 1024 * 1024, deadline, accept="application/json")
    return json.loads(raw)


def duration_seconds(text: str | None) -> int | None:
    """itunes:duration as written in feeds: seconds, MM:SS or HH:MM:SS. None when absent or not believable."""
    text = (text or "").strip()
    if not text:
        return None
    try:
        if ":" in text:
            parts = [float(p) for p in text.split(":")]
            if len(parts) > 3 or any(p < 0 for p in parts):
                return None
            seconds = 0.0
            for p in parts:
                seconds = seconds * 60 + p
        else:
            seconds = float(text)
    except ValueError:
        return None
    if not 1 <= seconds <= MAX_DURATION or seconds != seconds:
        return None
    return math.ceil(seconds)


def read_feed(raw: bytes) -> dict:
    lengths, missing, dates, title, recent = [], 0, [], "", []
    try:
        for _event, elem in ET.iterparse(io.BytesIO(raw), events=("end",)):
            if elem.tag == "item":
                seconds = duration_seconds(elem.findtext(ITUNES_NS + "duration"))
                if seconds is None:
                    missing += 1
                else:
                    lengths.append(seconds)
                date = elem.findtext("pubDate")
                published = ""
                if date:
                    try:
                        published = parsedate_to_datetime(date.strip()).date().isoformat()
                        dates.append(published)
                    except (TypeError, ValueError, IndexError):
                        pass
                enclosure = elem.find("enclosure")
                if seconds is not None and seconds >= 6 and enclosure is not None:
                    media = enclosure.get("url", "").strip()
                    label = (elem.findtext("title") or "").strip()[:200]
                    if label and media_url(media):
                        recent.append({"title": label, "date": published, "seconds": seconds, "url": media})
                        recent.sort(key=lambda episode: episode["date"], reverse=True)
                        del recent[RECENT_EPISODES:]
                elem.clear()
            elif elem.tag == "title" and not title:
                title = (elem.text or "").strip()[:200]
    except ET.ParseError as exc:
        raise Refused("the feed is not valid RSS") from exc
    if not lengths and not missing:
        raise Refused("the feed lists no episodes")
    return {"lengths": lengths, "missing": missing, "dates": sorted(dates), "title": title, "recent": recent}


def media_url(url: str) -> bool:
    """An enclosure is only a suggested link; no audio is fetched by this service."""
    if not url or len(url) > 2000 or any(c.isspace() or ord(c) < 32 for c in url):
        return False
    try:
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.username or parts.password or parts.fragment:
            return False
        if parts.port not in (None, 80, 443):
            return False
    except ValueError:
        return False
    try:
        address = ipaddress.ip_address(parts.hostname)
    except ValueError:
        return "." in parts.hostname and not parts.hostname.endswith((".local", ".localhost", ".internal"))
    return address.is_global and not address.is_multicast


def prices(lengths: list[int]) -> dict:
    total = sum(lengths)
    x402_cents = sum(X402_PER_BLOCK * math.ceil(s / BLOCK_SECONDS) for s in lengths)
    card_cents = math.ceil(total / 60 * CARD_PER_MINUTE)
    return {"seconds": total, "hours": round(total / 3600, 1), "x402_usd": round(x402_cents / 100, 2),
            "card_usd": round(card_cents / 100, 2),
            "longest_minutes": math.ceil(max(lengths) / 60) if lengths else 0,
            "average_minutes": round(total / len(lengths) / 60) if lengths else 0}


def search(term: str) -> list[dict]:
    term = " ".join(term.split())[:100]
    if len(term) < 2:
        raise Refused("type at least two characters")
    data = itunes(f"/search?media=podcast&entity=podcast&limit=8&term={quote(term)}", time.monotonic() + 10)
    out = []
    for r in data.get("results", [])[:8]:
        if not isinstance(r.get("collectionId"), int) or not r.get("feedUrl"):
            continue
        art = r.get("artworkUrl100") or ""
        out.append({"id": r["collectionId"], "name": str(r.get("collectionName", ""))[:200],
                    "artist": str(r.get("artistName", ""))[:200], "episodes": r.get("trackCount"),
                    "artwork": art if ARTWORK.match(art) else ""})
    return out


def show(show_id: str) -> dict:
    if not re.fullmatch(r"\d{1,12}", show_id or ""):
        raise Refused("unknown podcast")
    now = time.time()
    with _cache_lock:
        hit = _cache.get(show_id)
        if hit and now - hit[0] < CACHE_SECONDS:
            return hit[1]
    if not _feeds.acquire(blocking=False):
        raise Refused("busy, try again in a minute")
    try:
        deadline = time.monotonic() + FEED_SECONDS
        found = itunes(f"/lookup?id={show_id}&entity=podcast", deadline).get("results", [])
        entry = next((r for r in found if r.get("collectionId") == int(show_id) and r.get("feedUrl")), None)
        if not entry:
            raise Refused("unknown podcast")
        feed = read_feed(fetch(entry["feedUrl"], MAX_FEED, deadline,
                               accept="application/rss+xml, application/xml, text/xml"))
    finally:
        _feeds.release()
    art = entry.get("artworkUrl600") or entry.get("artworkUrl100") or ""
    result = {"id": int(show_id), "name": str(entry.get("collectionName") or feed["title"])[:200],
              "artist": str(entry.get("artistName", ""))[:200], "artwork": art if ARTWORK.match(art) else "",
              "episodes": len(feed["lengths"]) + feed["missing"], "with_length": len(feed["lengths"]),
              "missing": feed["missing"], "first": feed["dates"][0] if feed["dates"] else None,
              "last": feed["dates"][-1] if feed["dates"] else None, "checked": time.strftime("%Y-%m-%d", time.gmtime()),
              "recent": feed["recent"],
              **prices(feed["lengths"])}
    with _cache_lock:
        if len(_cache) >= CACHE_MAX:
            _cache.pop(min(_cache, key=lambda k: _cache[k][0]))
        _cache[show_id] = (now, result)
    return result


class Handler(BaseHTTPRequestHandler):
    server_version = "podcast-catalogue"
    sys_version = ""

    def log_message(self, *_args):   # nginx keeps the access log
        pass

    def _send(self, status: int, body: dict, cache: int = 0):
        data = json.dumps(body, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", f"public, max-age={cache}" if cache else "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        parts = urlsplit(self.path)
        query = parse_qs(parts.query)
        try:
            if parts.path == "/services/podcast-catalogue/search":
                return self._send(200, {"results": search(query.get("q", [""])[0])}, 3600)
            if parts.path == "/services/podcast-catalogue/feed":
                return self._send(200, show(query.get("id", [""])[0]), 3600)
            return self._send(404, {"error": "not found"})
        except Refused as exc:
            return self._send(422, {"error": str(exc)})
        except Exception:  # noqa: BLE001 - one bad feed must not take the service down
            return self._send(502, {"error": "the podcast could not be read"})


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--port", type=int, default=9471)
    args = ap.parse_args()
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
