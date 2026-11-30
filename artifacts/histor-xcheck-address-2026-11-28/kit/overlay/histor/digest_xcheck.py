"""Compare another observer's MCP tool-set digests with HISTOR's public record.

    python3 scripts/xcheck_digests.py THEIRS [--histor URL] [--window-hours 24] [--out report.json] [--md report.md]

THEIRS is a file path or an https URL holding JSON (a list, or an object with "servers"), JSON Lines or CSV, one row
per server read:

    name      registry name, e.g. io.github.owner/server     also: server, registry_name, serverName
    endpoint  the remote URL that was read                   also: url, remote
    digest    tool-set digest, SRI (sha256-<base64>) or hex   also: tool_set_digest, toolSetDigest,
                                                                    tools_jcs_sha256, jcs_tools_sha256
    read_at   when it was read, RFC 3339                     also: observed_at, checked_at, at

CrawlCheck's public change feed (https://crawlcheck.io/api/v1/mcp/changes, kind crawlcheck-mcp-tool-changes) is read
as it is: each event with an RFC 8785 digest gives a row for the list after the change (tools_jcs_sha256_after at
`at`) and, when present, one for the list before it (tools_jcs_sha256_before at previous_read_at).

The digest has to be the MTL/1 tool-set digest (histor/docs/labels.md), which CrawlCheck publishes as
jcs_v1.tools_sha256: name, description, inputSchema and outputSchema of every tool, sorted by name in UTF-16 code
units, RFC 8785, SHA-256. Any other digest of the list disagrees everywhere.

Each row is judged against HISTOR's timeline for that name and endpoint (GET /api/v1/servers/<id>, where <id> is the
first 16 hex of sha256(name + "\\n" + endpoint)). A server can change between two reads, so a different digest is a
disagreement only when HISTOR did not see the other one at all in the window around read_at:

    agree             HISTOR's digest in force at read_at is the same (between two of HISTOR's reads, either
                      neighbour counts)
    agree_nearby      not the one in force at read_at, but HISTOR saw that digest within the window
    disagree          HISTOR had a digest in the window and never this one
    histor_no_digest  HISTOR lists the endpoint but has no digest in the window (not read, or a list MTL/1 cannot
                      digest)
    histor_out_of_reach  the read is older than the history this HISTOR returns for the server, so it was not
                      compared (a HISTOR without the `?at=` form of the server route)
    not_listed        HISTOR does not list this name and endpoint
    theirs_no_digest  the other observer could not read the list (digest null, with an `outcome` saying why)
    bad_row           a field is missing or unreadable

HISTOR's server page carries the newest reads only (about eight days for a server read every half hour). A row whose
window starts before the oldest of them is judged against `GET /api/v1/servers/<id>?at=<read_at>`, the timeline around
that moment. Until 2026-11-28 such rows were judged against the newest reads alone, which gave `disagree` and
`histor_no_digest` for reads HISTOR had agreed with.

Exit status: 0 with no disagree row, 1 with at least one, 2 when THEIRS cannot be read. Standard library only, so the
script runs from a checkout without installing HISTOR; histor/peers.py runs it for every peer in /etc/histor/peers.json.
"""

from __future__ import annotations

import argparse
import base64
import csv
import hashlib
import http.client
import io
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

UA = "histor-xcheck/1 (+https://histor.modelmarket.dev/)"
VERDICTS = ("agree", "agree_nearby", "disagree", "histor_no_digest", "histor_out_of_reach", "not_listed",
            "theirs_no_digest", "bad_row")
# Pauses before another try of a request that failed on the connection or with 502, 503 or 504: a restart of the
# service during a run (a deploy) takes about half a minute and must not cost the run.
RETRY_PAUSES = (2.0, 10.0, 30.0, 60.0)
# The longest stated rate limit that is waited out, twice at most per request. GitHub's API gives an address without
# a token 60 requests an hour and says when the hour ends; HISTOR's host shares its address with other readers, so
# the three requests that list heldfast's feed can meet a used-up hour.
RATE_LIMIT_WAIT_MAX = 3900.0
# Where the versions of a listing are read from, for the addresses it had before (see xcheck).
REGISTRY = "https://registry.modelcontextprotocol.io"
FIELDS = {
    "name": ("name", "server", "registry_name", "serverName"),
    "endpoint": ("endpoint", "url", "remote"),
    "digest": ("digest", "tool_set_digest", "toolSetDigest", "tools_jcs_sha256", "jcs_tools_sha256"),
    "read_at": ("read_at", "observed_at", "checked_at", "at"),
}
SRI = re.compile(r"^sha256-[A-Za-z0-9+/]{43}=$")
HEX = re.compile(r"^(?:sha256:)?([0-9a-fA-F]{64})$")


class NotListed(Exception):
    pass


def target_id(name: str, endpoint: str) -> str:
    return hashlib.sha256(f"{name}\n{endpoint}".encode()).hexdigest()[:16]


def normalise_digest(value: Any) -> str | None:
    """SRI as HISTOR writes it; a hex SHA-256 is converted. Anything else is None."""
    if not isinstance(value, str):
        return None
    value = value.strip()
    if SRI.match(value):
        return value
    m = HEX.match(value)
    if m:
        return "sha256-" + base64.b64encode(bytes.fromhex(m.group(1))).decode("ascii")
    return None


def parse_time(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        t = datetime.fromisoformat(value.strip().replace("Z", "+00:00"))
    except ValueError:
        return None
    return t if t.tzinfo else t.replace(tzinfo=UTC)


def _pick(row: dict, key: str) -> Any:
    for k in FIELDS[key]:
        if row.get(k) not in (None, ""):
            return row[k]
    return None


def read_rows(text: str) -> list[dict]:
    """JSON list, {"servers": [...]}, JSON Lines, or CSV with a header row."""
    stripped = text.lstrip()
    if stripped.startswith("[") or stripped.startswith("{"):
        try:
            data = json.loads(stripped)
        except json.JSONDecodeError:
            data = None
        if isinstance(data, list):
            return [r for r in data if isinstance(r, dict)]
        if isinstance(data, dict) and data.get("kind") == "crawlcheck-mcp-tool-changes":
            return crawlcheck_feed_rows(data)
        if isinstance(data, dict):
            for key in ("servers", "rows", "items"):
                if isinstance(data.get(key), list):
                    return [r for r in data[key] if isinstance(r, dict)]
            return [data]
        rows = []
        for line in stripped.split("\n"):   # not splitlines(): U+2028 may sit raw inside a JSON string
            line = line.strip()
            if line:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    rows.append(obj)
        return rows
    return list(csv.DictReader(io.StringIO(text)))


def crawlcheck_feed_rows(feed: dict) -> list[dict]:
    """Rows from CrawlCheck's change feed: only events that carry the RFC 8785 digest (from 2026-11-07 on).

    An event gives the list after the change and the one before it, but one address: the listing's address at the
    time of the event. The earlier read may have been made at another address (the registry listing moved in
    between), so the "before" row is marked `"earlier": True` for xcheck, and it is left out altogether when the
    feed also holds that read as the "after" of its own event, which names the address it was made at."""
    rows = []
    seen = set()
    events = [ev for ev in feed.get("events") or [] if isinstance(ev, dict)]
    for digest_key, time_key, earlier in (("tools_jcs_sha256_after", "at", False),
                                          ("tools_jcs_sha256_before", "previous_read_at", True)):
        for ev in events:
            digest, at = ev.get(digest_key), ev.get(time_key)
            key = (ev.get("server"), digest, at)
            if digest and at and key not in seen:
                seen.add(key)
                rows.append({"name": ev.get("server"), "endpoint": ev.get("url"), "digest": digest, "read_at": at,
                             "source": "crawlcheck-change-feed", "event_id": ev.get("event_id"),
                             **({"earlier": True} if earlier else {})})
    return rows


def judge(digest: str, read_at: datetime, timeline: list[dict], window: timedelta) -> tuple[str, str | None, list[dict]]:
    """(verdict, HISTOR's digest at read_at or None, HISTOR's digests seen in the window)."""
    runs = []
    for row in timeline:
        d = row.get("toolSetDigest")
        start, end = parse_time(row.get("from")), parse_time(row.get("until"))
        if d and start and end:
            runs.append((start, end, d))
    runs.sort()
    lo, hi = read_at - window, read_at + window
    seen = [{"digest": d, "from": s.isoformat().replace("+00:00", "Z"), "until": e.isoformat().replace("+00:00", "Z")}
            for s, e, d in runs if s <= hi and e >= lo]
    covering = [d for s, e, d in runs if s <= read_at <= e]
    if covering:
        at_read = covering
    else:
        before = [d for s, e, d in runs if e < read_at]
        after = [d for s, e, d in runs if s > read_at]
        at_read = before[-1:] + after[:1]
    histor_at_read = at_read[0] if len(at_read) == 1 else (" or ".join(at_read) if at_read else None)
    if digest in at_read:
        return "agree", histor_at_read, seen
    if any(x["digest"] == digest for x in seen):
        return "agree_nearby", histor_at_read, seen
    if not seen and not at_read:
        return "histor_no_digest", None, seen
    if not seen:
        # HISTOR's nearest reads are outside the window: nothing to compare inside it.
        return "histor_no_digest", histor_at_read, seen
    return "disagree", histor_at_read, seen


def rate_limit_wait(exc: urllib.error.HTTPError, now: float | None = None) -> float | None:
    """Seconds until the rate limit this answer states is over (five more for the clocks), or None when it states
    none or one longer than RATE_LIMIT_WAIT_MAX. 429 with Retry-After or X-RateLimit-Reset; 403 only with
    X-RateLimit-Remaining: 0, which is how GitHub's API says it."""
    headers = exc.headers
    if exc.code not in (403, 429) or headers is None:
        return None
    if exc.code == 403 and headers.get("X-RateLimit-Remaining") != "0":
        return None
    try:
        if headers.get("Retry-After"):
            wait = float(headers["Retry-After"])
        elif headers.get("X-RateLimit-Reset"):
            wait = float(headers["X-RateLimit-Reset"]) - (time.time() if now is None else now)
        else:
            return None
    except ValueError:
        return None
    wait = max(wait, 0.0) + 5.0
    return wait if wait <= RATE_LIMIT_WAIT_MAX else None


def open_retrying(req: urllib.request.Request, timeout: float, pauses: tuple[float, ...] | None = None) -> bytes:
    """The body of a GET, tried again after each of `pauses` when the connection fails or the answer is 502, 503
    or 504, and (twice at most) after a rate limit the answer states. Any other HTTP error is raised at once."""
    pauses = RETRY_PAUSES if pauses is None else pauses
    attempt = limits = 0
    while True:
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310 - https or the loopback API
                return resp.read()
        except urllib.error.HTTPError as exc:
            wait = rate_limit_wait(exc)
            if wait is not None and limits < 2:
                limits += 1
                print(f"rate limit at {req.full_url.split('?')[0]}: waiting {wait:.0f} s", file=sys.stderr)
                time.sleep(wait)
                continue
            if exc.code not in (502, 503, 504) or attempt == len(pauses):
                raise
        except (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError):
            if attempt == len(pauses):
                raise
        time.sleep(pauses[attempt])
        attempt += 1


def fetch_json(url: str, timeout: float = 30) -> Any:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        return json.loads(open_retrying(req, timeout).decode("utf-8"))
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise NotListed(url) from exc
        raise


# What the server page holds at most: the newest PAGE_READS reads as PAGE_RUNS runs (histor/app.py, histor/store.py).
PAGE_READS, PAGE_RUNS = 400, 100


def reaches(timeline: list[dict], moment: datetime) -> bool:
    """True when the page's timeline is enough to judge a read at `moment`: it has a read at or before it, or it is
    the server's whole history (fewer reads and runs than a page holds), so nothing older exists."""
    starts = [t for t in (parse_time(row.get("from")) for row in timeline) if t]
    if not starts or min(starts) <= moment:
        return True
    reads = sum(int(row.get("count") or 0) for row in timeline)
    return reads < PAGE_READS and len(timeline) < PAGE_RUNS


def xcheck(rows: list[dict], fetch: Callable[[str], Any], histor: str, window_hours: float = 24,
           pause: float = 0.0) -> dict:
    window = timedelta(hours=window_hours)
    out = []
    records: dict[str, Any] = {}  # one HISTOR request per server, however many rows name it
    older: dict[tuple[str, str], Any] = {}  # and one more per read the newest history does not reach
    listings: dict[str, list[str]] = {}  # a listing's addresses, asked only for an earlier read that did not agree

    def get(url: str) -> Any:
        try:
            return fetch(url)
        except NotListed:
            return None
        finally:
            if pause:
                time.sleep(pause)

    def at_address(tid: str, digest: str, read_at: datetime) -> dict:
        if tid not in records:
            records[tid] = get(f"{histor.rstrip('/')}/api/v1/servers/{tid}")
        record = records[tid]
        if record is None:
            return {"id": tid, "verdict": "not_listed"}
        timeline = record.get("timeline") or []
        if not reaches(timeline, read_at - window):
            stamp = read_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
            if (tid, stamp) not in older:
                older[tid, stamp] = get(f"{histor.rstrip('/')}/api/v1/servers/{tid}?at={urllib.parse.quote(stamp)}")
            page = older[tid, stamp]
            if not isinstance(page, dict) or not page.get("timelineAt"):
                # A HISTOR without the ?at= form answers with the page of the newest reads: nothing to judge with.
                return {"id": tid, "verdict": "histor_out_of_reach",
                        "note": "older than the history HISTOR returns for this server"}
            timeline = page.get("timeline") or []
        verdict, at_read, seen = judge(digest, read_at, timeline, window)
        # Some servers change their list on every read (HISTOR reads a changing server about every 30 minutes),
        # so keep the run that matched and the runs nearest to read_at, and count the rest.
        near = sorted(seen, key=lambda s: abs((parse_time(s["from"]) - read_at).total_seconds()))
        kept = [s for s in seen if s["digest"] == digest][:1] + [s for s in near if s["digest"] != digest][:4]
        return {"id": tid, "verdict": verdict, "histor_at_read": at_read,
                "histor_seen": sorted(kept, key=lambda s: s["from"]), "histor_digests_in_window": len({s["digest"] for s in seen})}

    def other_addresses(name: str, endpoint: str) -> list[str]:
        """The listing's other remote addresses: the ones HISTOR lists now, then the ones earlier versions of the
        listing named in the registry (an address a listing has left is no longer in HISTOR's search)."""
        if name not in listings:
            found = get(f"{histor.rstrip('/')}/api/v1/servers?q={urllib.parse.quote(name)}&limit=50")
            urls = [row.get("endpoint") for row in (found or {}).get("servers") or []
                    if isinstance(row, dict) and row.get("name") == name]
            try:
                versions = get(f"{REGISTRY}/v0.1/servers/{urllib.parse.quote(name, safe='')}/versions")
            except Exception:  # noqa: BLE001 - the registry not answering must not cost the comparison
                versions = None
            for item in (versions or {}).get("servers") or []:
                server = item.get("server") if isinstance(item, dict) else None
                if isinstance(server, dict) and server.get("name") == name:
                    urls += [r.get("url") for r in server.get("remotes") or [] if isinstance(r, dict)]
            listings[name] = list(dict.fromkeys(u for u in urls if isinstance(u, str) and u.startswith(("https://", "http://"))))
        return [e for e in listings[name] if e != endpoint]

    for raw in rows:
        name, endpoint = _pick(raw, "name"), _pick(raw, "endpoint")
        digest, read_at = normalise_digest(_pick(raw, "digest")), parse_time(_pick(raw, "read_at"))
        entry = {"name": name, "endpoint": endpoint, "digest": digest, "read_at": _pick(raw, "read_at")}
        if raw.get("event_id"):
            entry["event_id"] = raw["event_id"]
        if name and endpoint and read_at and raw.get("digest") is None and raw.get("outcome"):
            # CrawlCheck's shared list marks a server it could not read this way; it is a result, not a bad row.
            out.append({**entry, "verdict": "theirs_no_digest", "note": str(raw["outcome"])[:200]})
            continue
        missing = [k for k, v in (("name", name), ("endpoint", endpoint), ("digest", digest), ("read_at", read_at)) if not v]
        if missing:
            out.append({**entry, "verdict": "bad_row", "note": "missing or unreadable: " + ", ".join(missing)})
            continue
        tid = target_id(str(name), str(endpoint))
        result = at_address(tid, digest, read_at)
        if raw.get("earlier") and result["verdict"] not in ("agree", "agree_nearby"):
            # The read may belong to another address of the same listing (see crawlcheck_feed_rows).
            for other in other_addresses(str(name), str(endpoint)):
                moved = at_address(target_id(str(name), other), digest, read_at)
                if moved["verdict"] in ("agree", "agree_nearby"):
                    result = {**moved, "endpoint_then": other,
                              "note": "the listing had another address at the time of this read"}
                    break
        out.append({**entry, **result})
    counts = {v: sum(1 for r in out if r["verdict"] == v) for v in VERDICTS}
    return {
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "histor": histor, "window_hours": window_hours, "rows_in": len(rows), "counts": counts, "rows": out,
    }


def markdown(report: dict) -> str:
    c = report["counts"]
    lines = [f"# Tool-set digest cross-check with HISTOR, {report['generated_at']}", "",
             f"{report['rows_in']} servers; window ±{report['window_hours']:g} h around each read.", "",
             *([f"Today's share of a larger file: part {report['sample']['part'] + 1} of {report['sample']['parts']} "
                f"({report['rows_in']} of {report['sample']['rows_in_source']} rows; rule: {report['sample']['rule']}).", ""]
               if report.get("sample") else []),
             "| verdict | servers |", "|---|---|"]
    lines += [f"| {v} | {c[v]} |" for v in VERDICTS]
    odd = [r for r in report["rows"] if r["verdict"] not in ("agree", "agree_nearby")]
    if odd:
        lines += ["", "| verdict | server | endpoint | theirs | HISTOR at read |", "|---|---|---|---|---|"]
        for r in odd:
            lines.append(f"| {r['verdict']} | {r.get('name') or ''} | {r.get('endpoint') or ''} | {r.get('digest') or ''} "
                         f"| {r.get('histor_at_read') or r.get('note') or ''} |")
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("theirs", help="file path or https URL")
    ap.add_argument("--histor", default="https://histor.modelmarket.dev")
    ap.add_argument("--window-hours", type=float, default=24)
    ap.add_argument("--out")
    ap.add_argument("--md")
    ap.add_argument("--pause", type=float, default=0.2, help="seconds between HISTOR requests")
    a = ap.parse_args(argv)
    try:
        if a.theirs.startswith("https://"):
            req = urllib.request.Request(a.theirs, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=60) as resp:
                text = resp.read().decode("utf-8")
        else:
            with open(a.theirs, encoding="utf-8") as fh:
                text = fh.read()
        rows = read_rows(text)
    except (OSError, ValueError) as exc:
        print(f"cannot read {a.theirs}: {exc}", file=sys.stderr)
        return 2
    report = xcheck(rows, fetch_json, a.histor, a.window_hours, a.pause)
    if a.out:
        with open(a.out, "w", encoding="utf-8") as fh:
            json.dump(report, fh, indent=2)
            fh.write("\n")
    md = markdown(report)
    if a.md:
        with open(a.md, "w", encoding="utf-8") as fh:
            fh.write(md)
    print(md, end="")
    return 1 if report["counts"]["disagree"] else 0


if __name__ == "__main__":
    sys.exit(main())
