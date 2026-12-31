"""Does a remote MCP server list the same tools to clients of different protocol revisions?

    python revision_study.py TARGETS.tsv OUTDIR [--workers 16] [--limit N]

TARGETS.tsv: one "id<TAB>endpoint" a line (remote servers HISTOR read successfully in the last days). For each
server, six readings one after another on one worker, so they fall within about a minute:

    A   initialize asking for 2025-06-18        (what HISTOR's own handshake reading asks)
    B   initialize asking for 2024-11-05
    C   initialize asking for 2025-03-26
    D   initialize asking for 2025-11-25
    S   the stateless revision 2026-07-28 (server/discover, then tools/list); only counted when the server answers it
    A2  initialize asking for 2025-06-18 again  (the control: a server whose list differs between A and A2 changes
        on its own, whatever the client asks, and is counted apart)

It is HISTOR's own reader (histor.mcpclient.McpReader): same User-Agent, same robots.txt rules, same address checks,
same size limits; read-only (initialize, notifications/initialized, tools/list). Only the protocolVersion asked for in
initialize changes: capabilities stay {} and clientInfo stays histor's. One reading at a time per host. A server whose
first reading fails is not read again. Nothing is written to HISTOR's database; the output is OUTDIR/readings.jsonl
(one line per server: per reading the status, the negotiated revision, the MTL/1 tool-set digest, the digest of the
members outside it, the tool count) and OUTDIR/differing.jsonl.gz (the tool lists themselves, only for servers whose
readings do not all agree). Resumable: servers already in readings.jsonl are skipped.
"""

from __future__ import annotations

import argparse
import gzip
import json
import sys
import threading
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import urlsplit

from histor import __version__
from histor.extras import tool_extras
from histor.mcpclient import _PROTOCOL_RE, _SESSION_RE, USER_AGENT, McpReader, _complete, _Stop
from histor.robots import Fetcher, Policy
from histor.subject import tool_set_digest

import httpx

STATELESS = "2026-07-28"
PLAN = (("A", "2025-06-18"), ("B", "2024-11-05"), ("C", "2025-03-26"), ("D", "2025-11-25"), ("S", STATELESS),
        ("A2", "2025-06-18"))


class VersionReader(McpReader):
    """McpReader whose legacy handshake asks for *requested* instead of the module's PROTOCOL_VERSION. The body of
    _initialize is the reader's own (histor 0.14.28), with that one value replaced."""

    def __init__(self, requested: str, **kw) -> None:
        super().__init__(**kw)
        self.requested = requested

    def _initialize(self, client, pinned, deadline, obs):
        init, headers, _ = self._post(
            client, pinned,
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
                "protocolVersion": self.requested,
                "capabilities": {},
                "clientInfo": {"name": "histor", "version": __version__},
            }},
            session=None, protocol=None, want_id=1, deadline=deadline,
        )
        result = _complete(init, "initialize")
        info = result.get("serverInfo")
        obs.server_info = info if isinstance(info, dict) else {}
        obs.instructions, obs.instructions_read = result.get("instructions"), True
        negotiated = result.get("protocolVersion")
        obs.protocol_version = negotiated[:40] if isinstance(negotiated, str) else ""
        session = headers.get("mcp-session-id")
        if session is not None and not _SESSION_RE.fullmatch(session):
            raise _Stop("protocol", "Mcp-Session-Id is not visible ASCII")
        protocol = obs.protocol_version if _PROTOCOL_RE.fullmatch(obs.protocol_version) else self.requested
        try:
            self._post(client, pinned, {"jsonrpc": "2.0", "method": "notifications/initialized"},
                       session=session, protocol=protocol, want_id=None, deadline=deadline)
        except (_Stop, httpx.HTTPError) as exc:
            if isinstance(exc, _Stop) and exc.status == "timeout":
                raise
        return session, protocol


def reading(reader: McpReader, url: str, *, handshake: bool) -> tuple[dict, list | None]:
    started = time.monotonic()
    obs = reader.list_tools(url, handshake_only=handshake)
    row = {"status": obs.status, "negotiated": obs.protocol_version, "pages": obs.pages,
           "ms": round((time.monotonic() - started) * 1000)}
    if obs.status != "ok":
        row["detail"] = str(obs.detail)[:120]
        return row, None
    try:
        row["digest"], entries = tool_set_digest(obs.tools or [])
        row["count"] = len(entries)
        row["extras"] = tool_extras(obs.tools or [])[0]
    except Exception as exc:  # noqa: BLE001 - a list the canonicalizer refuses is recorded as such
        row["status"], row["detail"] = "undigestible", type(exc).__name__
        return row, None
    return row, obs.tools


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--limit", type=int, default=0)
    args = ap.parse_args(argv)
    args.out.mkdir(parents=True, exist_ok=True)
    rows_path, diff_path = args.out / "readings.jsonl", args.out / "differing.jsonl.gz"
    done = set()
    if rows_path.exists():
        with rows_path.open() as stream:
            done = {json.loads(line)["id"] for line in stream if line.strip()}
    targets = [line.rstrip("\n").split("\t", 1) for line in args.targets.read_text().splitlines() if "\t" in line]
    targets = [(i, u) for i, u in targets if i not in done]
    if args.limit:
        targets = targets[:args.limit]

    robots = Policy(fetch=Fetcher(user_agent=USER_AGENT, timeout=10.0))
    common = {"timeout": 20.0, "robots": robots, "deadline": 45.0}
    readers = {v: VersionReader(v, **common) for _, v in PLAN if v != STATELESS}
    plain = McpReader(**common)
    host_locks: dict[str, threading.Lock] = defaultdict(threading.Lock)
    guard, write = threading.Lock(), threading.Lock()
    counter = {"n": 0, "differ": 0}
    started = time.time()

    def one(target: tuple[str, str]) -> None:
        tid, url = target
        host = (urlsplit(url).hostname or "").lower()
        with guard:
            lock = host_locks[host]
        out = {"id": tid, "endpoint": url, "host": host, "at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
               "readings": {}}
        lists: dict[str, list] = {}
        with lock:
            for key, version in PLAN:
                if key == "S":
                    row, tools = reading(plain, url, handshake=False)
                    row["stateless"] = row.get("negotiated", "") >= STATELESS
                else:
                    row, tools = reading(readers[version], url, handshake=True)
                row["asked"] = version
                out["readings"][key] = row
                if tools is not None:
                    lists[key] = tools
                if key == "A" and row["status"] != "ok":
                    break
        seen = {(r.get("digest"), r.get("extras")) for r in out["readings"].values() if r["status"] == "ok"}
        differs = len(seen) > 1
        with write:
            with rows_path.open("a") as stream:
                stream.write(json.dumps(out, separators=(",", ":")) + "\n")
            if differs:
                with gzip.open(diff_path, "at") as stream:
                    stream.write(json.dumps({"id": tid, "endpoint": url, "lists": lists}, separators=(",", ":")) + "\n")
            counter["n"] += 1
            counter["differ"] += differs
            if counter["n"] % 200 == 0:
                print(f"{counter['n']}/{len(targets)} servers, {counter['differ']} with differing readings, "
                      f"{time.time() - started:.0f}s", file=sys.stderr, flush=True)

    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        list(pool.map(one, targets))
    print(f"done: {counter['n']} servers, {counter['differ']} with differing readings", file=sys.stderr, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
