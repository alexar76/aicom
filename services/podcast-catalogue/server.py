#!/usr/bin/env python3
"""What would it cost to transcribe a whole podcast? Search Apple's public podcast directory, read the show's public RSS
feed, add up the episode lengths and price them at Speech is Cheap's rates.

Two routes, behind nginx on modelmarket.dev (deploy/nginx/snippets/podcast-catalogue.conf):

    GET /services/podcast-catalogue/search?q=<name>    up to eight shows from the iTunes Search API
    GET /services/podcast-catalogue/feed?id=<number>   one show: episodes, total length and the two prices

A feed is chosen only by its Apple directory id, never by a URL the visitor sends, and the feed's own URL is read only
at a public address: the name is resolved once, every address must be global, and the connection goes to the checked
address (no second lookup an attacker could answer differently). Redirects are checked the same way, at most three.
Linked RSS pages share a deadline and byte budget. Only complete results are kept for six hours.
At most four feeds are read at once.
Nothing about the visitor is stored here; nginx keeps its usual access log.

Prices (Speech is Cheap, checked 2026-12-17): x402 jobs cost 0.01 USDC per started five minutes of each file, and the
pay-as-you-go card plan $0.002 per audio minute. Standard library only, Python 3.10+.

    python3 server.py --port 9471
"""
from __future__ import annotations

import argparse
import hashlib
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
from urllib.parse import parse_qs, quote, urldefrag, urljoin, urlsplit

USER_AGENT = "ModelMarket-podcast-catalogue/1.0 (+https://modelmarket.dev/services/podcast-catalogue)"
ITUNES = "itunes.apple.com"
ARTWORK = re.compile(r"^https://is\d+-ssl\.mzstatic\.com/[\w./%-]+\.(?:jpg|png|webp)$")
MAX_FEED = 25 * 1024 * 1024
MAX_CATALOGUE = 64 * 1024 * 1024
MAX_PAGES = 32
MAX_ITEMS = 50000
FEED_SECONDS = 24  # nginx waits 30 seconds
ATOM_LINK = "{http://www.w3.org/2005/Atom}link"
XML_BASE = "{http://www.w3.org/XML/1998/namespace}base"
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


def fetch(url: str, limit: int, deadline: float, resolver=socket.getaddrinfo, accept="*/*") -> tuple[bytes, str]:
    """Return bounded response bytes and the final address for relative RSS links."""
    for _ in range(4):
        if time.monotonic() >= deadline:
            raise Refused("the feed took too long")
        try:
            parts = urlsplit(url)
            port = parts.port
        except ValueError as exc:
            raise Refused("invalid feed address") from exc
        if (len(url) > 8192 or parts.scheme not in ("http", "https") or not parts.hostname
                or parts.username is not None or parts.password is not None or port not in (None, 80, 443)):
            raise Refused("the feed address is not a public web address")
        port = port or (443 if parts.scheme == "https" else 80)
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
                if not location.strip():
                    raise Refused("the feed returned an empty redirect")
                url = urljoin(url, location)
                continue
            if resp.status != 200:
                raise Refused(f"the feed answered HTTP {resp.status}")
            body = io.BytesIO()
            while True:
                if time.monotonic() > deadline:
                    raise Refused("the feed took too long")
                if conn.sock is not None:
                    conn.sock.settimeout(max(0.01, min(15, deadline - time.monotonic())))
                chunk = resp.read1(65536)
                if not chunk:
                    if resp.length:
                        raise Refused("the feed response ended early")
                    return body.getvalue(), urldefrag(url).url
                body.write(chunk)
                if body.tell() > limit:
                    raise Refused("the feed is larger than 25 MB" if limit == MAX_FEED else "response size limit exceeded")
        except (OSError, http.client.HTTPException, ssl.SSLError) as exc:
            raise Refused("the feed could not be read") from exc
        finally:
            conn.close()
    raise Refused("the feed redirects too many times")


def itunes(path: str, deadline: float) -> dict:
    raw, _ = fetch(f"https://{ITUNES}{path}", 2 * 1024 * 1024, deadline, accept="application/json")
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


class Catalogue:
    def __init__(self):
        self.title = ""
        self.pages = self.items = self.duplicates = 0
        self.by_guid = {}
        self.by_fallback = {}
        self.has_guid = set()
        self.lengths = []
        self.dates = []
        self.recent = []

    def add(self, item: ET.Element):
        self.items += 1
        if self.items > MAX_ITEMS:
            raise Refused("too many RSS items to calculate a complete estimate")
        seconds = duration_seconds(item.findtext(ITUNES_NS + "duration"))
        date = (item.findtext("pubDate") or "").strip()
        label = (item.findtext("title") or "").strip()
        enclosure = item.find("enclosure")
        media = enclosure.get("url", "").strip() if enclosure is not None else ""
        # A page may omit a GUID that another page supplies. An exact fallback
        # can join those copies, but must never merge two different GUIDs.
        guid = (item.findtext("guid") or "").strip()
        guid_key = hashlib.sha256(guid.encode()).digest() if guid else None
        fallback = media or (date + "\0" + label if date and label else "")
        fallback_key = hashlib.sha256(fallback.encode()).digest() if fallback else None
        index = self.by_guid.get(guid_key)
        if index is None and fallback_key:
            match = self.by_fallback.get(fallback_key)
            if not guid or match not in self.has_guid:
                index = match
        if index is None:
            index = len(self.lengths)
            self.lengths.append(seconds)
            self.dates.append("")
        else:
            self.duplicates += 1
            # Keep the first usable duration. A later copy can supply missing metadata.
            self.lengths[index] = self.lengths[index] or seconds
        if guid_key:
            self.by_guid[guid_key] = index
            self.has_guid.add(index)
        if fallback_key:
            self.by_fallback.setdefault(fallback_key, index)
        if date and not self.dates[index]:
            try:
                self.dates[index] = parsedate_to_datetime(date).date().isoformat()
            except (TypeError, ValueError, IndexError, OverflowError):
                pass
        seconds = self.lengths[index]
        if seconds and seconds >= 6 and label and media_url(media):
            if not any(i == index for i, _, _ in self.recent):
                self.recent.append((index, label[:200], media))
        self.recent.sort(key=lambda entry: self.dates[entry[0]], reverse=True)
        del self.recent[RECENT_EPISODES:]

    def page(self, raw: bytes, url: str) -> str:
        """Parse channel links only. An item can contain unrelated Atom links."""
        self.pages += 1
        links = set()
        stack = []
        channel = False
        try:
            for event, elem in ET.iterparse(io.BytesIO(raw), events=("start", "end")):
                if event == "start":
                    stack.append(elem)
                    if len(stack) == 2 and stack[0].tag == "rss" and elem.tag == "channel":
                        channel = True
                    continue
                if len(stack) == 3 and stack[1].tag == "channel" and channel:
                    if elem.tag == "item":
                        self.add(elem)
                    elif elem.tag == "title" and not self.title:
                        self.title = (elem.text or "").strip()[:200]
                    elif elem.tag in (ATOM_LINK, "link") and elem.get("rel", "").strip().lower() == "next":
                        href = elem.get("href", "").strip()
                        if not href:
                            raise Refused("empty RSS next link")
                        base = url
                        for parent in stack:
                            base = urljoin(base, parent.get(XML_BASE, ""))
                        links.add(urldefrag(urljoin(base, href)).url)
                    elem.clear()
                stack.pop()
        except (ET.ParseError, LookupError, ValueError) as exc:
            raise Refused("the feed is not valid RSS") from exc
        if not channel:
            raise Refused("the feed is not valid RSS")
        if len(links) > 1:
            raise Refused("the feed has conflicting RSS next links")
        return next(iter(links), "")

    def result(self) -> dict:
        if not self.lengths:
            raise Refused("the feed lists no episodes")
        recent = [{"title": label, "date": self.dates[i], "seconds": self.lengths[i], "url": media}
                  for i, label, media in self.recent]
        return {"lengths": [n for n in self.lengths if n], "missing": self.lengths.count(None),
                "dates": sorted(d for d in self.dates if d), "title": self.title, "recent": recent,
                "pages": self.pages, "duplicates": self.duplicates}


def read_feed(raw: bytes) -> dict:
    catalogue = Catalogue()
    catalogue.page(raw, "")
    return catalogue.result()


def read_catalogue(url: str, deadline: float) -> dict:
    catalogue = Catalogue()
    visited = set()
    remaining = MAX_CATALOGUE
    while url:
        if url in visited:
            raise Refused("the RSS page links form a loop")
        if catalogue.pages >= MAX_PAGES or remaining <= 0:
            raise Refused("the feed exceeds the RSS page or size limit")
        raw, final = fetch(url, min(MAX_FEED, remaining), deadline,
                           accept="application/rss+xml, application/xml, text/xml")
        if len(raw) > remaining:
            raise Refused("the RSS pages exceed the combined size limit")
        if final in visited:
            raise Refused("the RSS page links form a loop")
        visited.update((url, final))
        remaining -= len(raw)
        url = catalogue.page(raw, final)
        del raw
        if time.monotonic() >= deadline:
            raise Refused("the feed took too long")
    return catalogue.result()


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
        feed = read_catalogue(entry["feedUrl"], deadline)
    finally:
        _feeds.release()
    art = entry.get("artworkUrl600") or entry.get("artworkUrl100") or ""
    result = {"id": int(show_id), "name": str(entry.get("collectionName") or feed["title"])[:200],
              "artist": str(entry.get("artistName", ""))[:200], "artwork": art if ARTWORK.match(art) else "",
              "episodes": len(feed["lengths"]) + feed["missing"], "with_length": len(feed["lengths"]),
              "missing": feed["missing"], "first": feed["dates"][0] if feed["dates"] else None,
              "last": feed["dates"][-1] if feed["dates"] else None, "checked": time.strftime("%Y-%m-%d", time.gmtime()),
              "recent": feed["recent"], "pages": feed["pages"], "duplicates": feed["duplicates"],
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
