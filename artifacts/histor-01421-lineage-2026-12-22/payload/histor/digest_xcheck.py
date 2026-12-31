"""Compare another observer's MCP tool-set digests with HISTOR's public record.

    python3 scripts/xcheck_digests.py THEIRS [--histor URL] [--window-hours 24] [--out report.json] [--md report.md]

THEIRS is a file path or an https URL holding JSON (a list, or an object with "servers"), JSON Lines or CSV, one row
per server read:

    name      registry name, e.g. io.github.owner/server     also: server, registry_name, serverName
    endpoint  the remote URL that was read                   also: url, remote
    digest    tool-set digest, SRI (sha256-<base64>) or hex   also: tool_set_digest, toolSetDigest,
                                                                    tools_jcs_sha256, jcs_tools_sha256
    read_at   when it was read, RFC 3339                     also: observed_at, checked_at, at
    protocol_version  optional: the MCP revision the server chose for that read   also: protocolVersion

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
    agree_other_revision  not a digest of HISTOR's log in the window, but exactly the set HISTOR read from the server
                      after `initialize` (the record's `otherRevision`): the server lists other definitions to a
                      client that opens with a handshake than to one that sends 2026-07-28, and the two observers
                      asked differently. That reading is the latest one, not one made at read_at
    differ_numbers_only  HISTOR had a digest in the window and never this one, but HISTOR saw the server change in
                      the window and every one of those changes only replaced numbers inside tool descriptions (a live
                      counter, such as a gateway's "one of 7,865 tools": the two reads most likely fell between two
                      ticks). Judged from HISTOR's change records (the server record's recent `changes`, then
                      `/api/v1/changes?watch=<id>` back to the window); when a change in the window is not found, or
                      replaced anything else, the row stays `disagree`
    differ_other_revision  HISTOR had a digest in the window and never this one, but the row names the protocol
                      revision it was read in and HISTOR's read at read_at was made in another one, with no reading
                      of HISTOR's in the row's revision to set against it. Not counted as a disagreement: the server
                      may list other definitions per revision (com.stackerscan/stackerscan does), and nothing here
                      can tell that apart from a real difference
    disagree          HISTOR had a comparable digest in the window and never this one. If the peer gives a
                      revision and HISTOR has a read in it within the window, those reads take precedence
                      over reads in other revisions, including the separate reading after initialize.
    histor_no_digest  HISTOR lists the endpoint but has no digest in the window (not read, or a list MTL/1 cannot
                      digest), or its attempt in force at read_at gave none (robots.txt disallows the endpoint, an
                      error) and it has no later digest in the window: the digest it holds is from before
    histor_robots     as histor_no_digest, and the reason is the server's robots.txt: it disallows the endpoint to
                      HISTOR, or could not be read (RFC 9309 then says to assume it disallows). HISTOR leaves such a
                      server alone, so the other observer's read is the only one there is. The row keeps the rule
                      HISTOR recorded (`robots`)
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
VERDICTS = ("agree", "agree_nearby", "agree_other_revision", "differ_numbers_only", "differ_other_revision", "disagree",
            "histor_no_digest", "histor_robots", "histor_out_of_reach", "not_listed", "theirs_no_digest", "bad_row")
AGREE = ("agree", "agree_nearby", "agree_other_revision")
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
    "protocol": ("protocol_version", "protocolVersion"),
}
NUMBER = re.compile(r"[0-9][0-9.,\u00a0\u202f ]*")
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


def protocol_at(read_at: datetime, timeline: list[dict]) -> str | None:
    """The MCP revision of HISTOR's read in force at read_at (the run covering it, else the last one before), or None."""
    runs = []
    for row in timeline:
        start, end = parse_time(row.get("from")), parse_time(row.get("until"))
        if start and end and row.get("toolSetDigest"):
            runs.append((start, end, row.get("protocolVersion")))
    runs.sort(key=lambda r: r[:2])
    covering = [p for s, e, p in runs if s <= read_at <= e]
    before = [p for s, e, p in runs if e < read_at]
    found = (covering or before[-1:] or [None])[-1]
    return found if isinstance(found, str) and found else None


def reads_in_revision(timeline: list[dict], protocol: str, read_at: datetime, window: timedelta) -> list[dict]:
    """Successful runs in the peer's MCP revision that overlap the comparison window."""
    first, last = read_at - window, read_at + window
    comparable = []
    for row in timeline:
        if row.get("protocolVersion") != protocol or not row.get("toolSetDigest"):
            continue
        start, end = parse_time(row.get("from")), parse_time(row.get("until"))
        if start is not None and end is not None and start <= last and end >= first:
            comparable.append(row)
    return comparable


def numbers_only(change: Any) -> bool:
    """Whether one of HISTOR's changes (its `summary`, diffing.tool_set_diff) only replaced numbers inside tool
    descriptions: no tool added or removed, no schema touched, no new address, every removed and inserted run of the
    word diff a number. A description too long for a word diff (whole texts on both sides) does not count."""
    summary = change.get("summary") if isinstance(change, dict) else None
    if not isinstance(summary, dict) or summary.get("detail") != "full":
        return False
    if summary.get("added") or summary.get("removed") or summary.get("newAddresses") or not summary.get("modified"):
        return False
    edits = 0
    for mod in summary["modified"]:
        fields = mod.get("fields") if isinstance(mod, dict) else None
        if not isinstance(fields, dict) or set(fields) != {"description"} or not isinstance(fields["description"], list):
            return False
        for op in fields["description"]:
            if not (isinstance(op, list) and len(op) == 2 and isinstance(op[1], str)):
                return False
            if op[0] in ("-", "+"):
                if not NUMBER.fullmatch(op[1].strip()):
                    return False
                edits += 1
            elif op[0] != "=":
                return False
    return edits > 0


def numbers_only_between(seen: list[dict], changes: Any) -> bool:
    """Every change between HISTOR's consecutive digests in the window is among `changes` and numbers_only."""
    pairs = [(a["digest"], b["digest"]) for a, b in zip(seen, seen[1:], strict=False) if a["digest"] != b["digest"]]
    known = {(c.get("from_toolset"), c.get("to_toolset")): c for c in changes or [] if isinstance(c, dict)}
    return bool(pairs) and all(p in known and numbers_only(known[p]) for p in pairs)


def disagreements_by_host(rows: list[dict]) -> dict[str, int]:
    """Hosts with two or more `disagree` rows, most first: a gateway that serves many listings from one host (and
    changes them all at once) shows as one line instead of as many unrelated servers."""
    hosts: dict[str, int] = {}
    for r in rows:
        if r.get("verdict") == "disagree":
            host = urllib.parse.urlsplit(str(r.get("endpoint") or "")).hostname or ""
            hosts[host] = hosts.get(host, 0) + 1
    return dict(sorted(((h, n) for h, n in hosts.items() if n >= 2), key=lambda x: (-x[1], x[0])))


def unread_at(read_at: datetime, timeline: list[dict], window: timedelta) -> str | None:
    """The status of HISTOR's attempt in force at read_at when that attempt gave no digest and HISTOR has no digest
    later in the window either (robots.txt began to disallow the endpoint, the server stopped answering); else None.
    Then the digest HISTOR holds is from before it lost sight of the server, and a different one read by somebody
    else in the meantime is not a disagreement. A failed attempt between two successful ones does not count: the
    later digest is in the window and is compared."""
    runs = []
    for row in timeline:
        start, end = parse_time(row.get("from")), parse_time(row.get("until"))
        if start and end:
            runs.append((start, end, row.get("toolSetDigest"), str(row.get("status") or "no digest")))
    runs.sort(key=lambda r: r[:2])
    before = [r for r in runs if r[0] <= read_at]
    if not before or before[-1][2]:
        return None
    if any(d for s, _e, d, _st in runs if read_at < s <= read_at + window):
        return None
    return before[-1][3]


ROBOTS_STATUSES = ("robots-disallowed", "robots-unreachable")


def robots_reason(read_at: datetime, timeline: list[dict], server: dict) -> str | None:
    """robots-disallowed or robots-unreachable when that is why HISTOR had no digest at read_at: the status of its
    attempt in force then (the last run starting at or before read_at, when that run gave no digest), or, with no
    run before read_at, the server's current status. Else None."""
    runs = []
    for row in timeline:
        start, end = parse_time(row.get("from")), parse_time(row.get("until"))
        if start and end:
            runs.append((start, end, row.get("toolSetDigest"), str(row.get("status") or "")))
    runs.sort(key=lambda r: r[:2])
    before = [r for r in runs if r[0] <= read_at]
    if before:
        status = "" if before[-1][2] else before[-1][3]
    else:
        status = str(server.get("lastStatus") or "")
    return status if status in ROBOTS_STATUSES else None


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
    history: dict[str, list[dict]] = {}  # a server's change records back to the oldest window asked for
    history_ends: set[str] = set()  # servers whose change feed was read to its end

    def get(url: str) -> Any:
        try:
            return fetch(url)
        except NotListed:
            return None
        finally:
            if pause:
                time.sleep(pause)

    def changes_back_to(tid: str, record: dict, since: datetime) -> list[dict]:
        """The server's change records, newest first, reaching back to `since` when HISTOR has them (at most five
        pages of 200); the record's own recent `changes` first, the change feed only when they do not reach."""
        found = history.get(tid) or [c for c in record.get("changes") or [] if isinstance(c, dict)]

        def reaches_since(rows: list[dict]) -> bool:
            oldest = parse_time(rows[-1].get("observed_at")) if rows else None
            return oldest is not None and oldest <= since

        for _ in range(5):
            if reaches_since(found) or tid in history_ends:
                break
            before = f"&before={found[-1]['id']}" if found and isinstance(found[-1].get("id"), int) else ""
            page = get(f"{histor.rstrip('/')}/api/v1/changes?watch={tid}&limit=200{before}")
            rows = [c for c in (page or {}).get("changes") or [] if isinstance(c, dict)]
            known = {c.get("id") for c in found}
            rows = [c for c in rows if c.get("id") not in known]
            if not rows:
                history_ends.add(tid)
                break
            found = sorted(found + rows, key=lambda c: c.get("id") or 0, reverse=True)
        history[tid] = found
        return found

    def with_predecessor(tid: str, record: dict, timeline: list[dict], read_at: datetime) -> list[dict]:
        """A successor log's history starts at its switch (histor-tlog/2 §3.4). When the window reaches before this
        log's first read and the record names the predecessor's record of the server (`predecessor.record`), the
        predecessor's timeline around read_at is read too, so a read from before the switch is judged against the
        history HISTOR had then, not against nothing."""
        pred = record.get("predecessor") if isinstance(record.get("predecessor"), dict) else {}
        url = pred.get("record")
        if not isinstance(url, str) or not url.startswith(("https://", "http://")):
            return timeline
        starts = [t for t in (parse_time(row.get("from")) for row in timeline) if t]
        if starts and min(starts) <= read_at - window:
            return timeline
        stamp = read_at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
        key = (tid, "predecessor:" + stamp)
        if key not in older:
            older[key] = get(f"{url.split('?', 1)[0]}?at={urllib.parse.quote(stamp)}")
        page = older[key]
        earlier = [r for r in (page.get("timeline") or []) if isinstance(r, dict)] if isinstance(page, dict) else []
        return [*earlier, *timeline]

    def at_address(tid: str, digest: str, read_at: datetime, their_protocol: str | None = None) -> dict:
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
        timeline = with_predecessor(tid, record, timeline, read_at)
        same_revision = reads_in_revision(timeline, their_protocol, read_at, window) if their_protocol else []
        verdict, at_read, seen = judge(digest, read_at, same_revision or timeline, window)
        other = record.get("otherRevision") if isinstance(record.get("otherRevision"), dict) else {}
        other_digest, other_at = other.get("toolSetDigest"), parse_time(other.get("readAt"))
        comparable_handshake = (bool(their_protocol and other_digest and other.get("protocolVersion") == their_protocol)
                                and other_at is not None and abs(other_at - read_at) <= window)
        extra: dict[str, Any] = {}
        our_protocol = their_protocol
        if their_protocol and not same_revision:
            our_protocol = protocol_at(read_at, timeline)
        if comparable_handshake and (not same_revision or verdict == "disagree"):
            verdict = "agree_other_revision" if other_digest == digest else "disagree"
            at_read, our_protocol = other_digest, their_protocol
            stamp = other_at.isoformat().replace("+00:00", "Z")
            seen = [*(seen if same_revision else []), {"digest": other_digest, "from": stamp, "until": stamp}]
            extra = {"other_revision": {k: other[k] for k in ("protocolVersion", "readAt", "toolSetDigest")},
                     "note": f"compared with HISTOR's initialize reading in {their_protocol}"}
        elif verdict == "disagree":
            unread = unread_at(read_at, timeline, window)
            if not same_revision and other_digest == digest:
                verdict = "agree_other_revision"
                extra = {"other_revision": {k: other[k] for k in ("protocolVersion", "readAt") if other.get(k)},
                         "note": "the set HISTOR read after initialize"
                                 + (f" ({other['protocolVersion']})" if other.get("protocolVersion") else "")}
            elif unread:
                verdict = "histor_robots" if unread in ROBOTS_STATUSES else "histor_no_digest"
                extra = {"note": f"HISTOR's attempt at that time gave no digest ({unread}); the one shown is from before"}
            elif (len({x["digest"] for x in seen}) > 1 and numbers_only_between(
                    sorted(seen, key=lambda x: x["from"]), changes_back_to(tid, record, read_at - window))):
                verdict = "differ_numbers_only"
                extra = {"note": "every change HISTOR saw in the window only replaced numbers in tool descriptions"}
            elif their_protocol and our_protocol and our_protocol != their_protocol:
                verdict = "differ_other_revision"
                extra = {"note": f"read in {their_protocol}; HISTOR's read at that time was in {our_protocol}"}
        server = record.get("server") if isinstance(record.get("server"), dict) else {}
        if verdict == "histor_no_digest" and robots_reason(read_at, timeline, server):
            verdict = "histor_robots"
        if verdict == "histor_robots":
            detail = server.get("lastDetail") if server.get("lastStatus") in ROBOTS_STATUSES else None
            extra = {**extra, "robots": detail or robots_reason(read_at, timeline, server) or "robots.txt"}
        if their_protocol:
            extra = {"protocol": {"theirs": their_protocol, "histor": our_protocol}, **extra}
        # Some servers change their list on every read (HISTOR reads a changing server about every 30 minutes),
        # so keep the run that matched and the runs nearest to read_at, and count the rest.
        near = sorted(seen, key=lambda s: abs((parse_time(s["from"]) - read_at).total_seconds()))
        kept = [s for s in seen if s["digest"] == digest][:1] + [s for s in near if s["digest"] != digest][:4]
        return {"id": tid, "verdict": verdict, "histor_at_read": at_read,
                "histor_seen": sorted(kept, key=lambda s: s["from"]), "histor_digests_in_window": len({s["digest"] for s in seen}),
                **extra}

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
        protocol = _pick(raw, "protocol")
        protocol = protocol.strip()[:32] if isinstance(protocol, str) and protocol.strip() else None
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
        result = at_address(tid, digest, read_at, protocol)
        if raw.get("earlier") and result["verdict"] not in AGREE:
            # The read may belong to another address of the same listing (see crawlcheck_feed_rows).
            for other in other_addresses(str(name), str(endpoint)):
                moved = at_address(target_id(str(name), other), digest, read_at, protocol)
                if moved["verdict"] in AGREE:
                    result = {**moved, "endpoint_then": other,
                              "note": "the listing had another address at the time of this read"}
                    break
        out.append({**entry, **result})
    counts = {v: sum(1 for r in out if r["verdict"] == v) for v in VERDICTS}
    return {
        "generated_at": datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z"),
        "histor": histor, "window_hours": window_hours, "rows_in": len(rows), "counts": counts,
        "disagree_by_host": disagreements_by_host(out), "rows": out,
    }


def markdown(report: dict) -> str:
    c = report["counts"]
    lines = [f"# Tool-set digest cross-check with HISTOR, {report['generated_at']}", "",
             f"{report['rows_in']} servers; window ±{report['window_hours']:g} h around each read.", "",
             *([f"Today's share of a larger file: part {report['sample']['part'] + 1} of {report['sample']['parts']} "
                f"({report['rows_in']} of {report['sample']['rows_in_source']} rows; rule: {report['sample']['rule']}).", ""]
               if report.get("sample") else []),
             "| verdict | servers |", "|---|---|"]
    lines += [f"| {v} | {c.get(v, 0)} |" for v in VERDICTS]
    by_host = report.get("disagree_by_host") or {}
    if by_host:
        lines += ["", "Disagreements by endpoint host (a gateway that serves many listings from one host is one line):",
                  "", "| host | disagree |", "|---|---|"] + [f"| {h} | {n} |" for h, n in by_host.items()]
    odd = [r for r in report["rows"] if r["verdict"] not in ("agree", "agree_nearby")]  # the other revision is listed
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
