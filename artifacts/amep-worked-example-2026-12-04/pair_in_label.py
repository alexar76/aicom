#!/usr/bin/env python3
"""Is a tool's per-tool digest pair one of the tools in the set a HISTOR label covers?

The question an AMEP verdict leaves to the log: the host's interpretation record names the definition it relied on
by the tool's two per-tool digests (mcp-tool-set-digest/1 section 9, contract and extras); did the server publish
that definition to everyone? A label of profile revision MTL/1.3 names the set's contract digest and extras digest,
and HISTOR serves both bodies by digest, so the pair can be found, or not, in exactly the set the label covers.

    python3 pair_in_label.py --digest-lib mcp-tool-set-digest/implementations/python \\
        urn:uuid:bea1d2c6-3607-4902-a445-6b5d3a24513a proje_getir \\
        076cccdfabbfc6a17d36deffce1d2d7503a0c5a82395ebc9e4917d308b50e930 \\
        3fd38dc4656f346e04d024af9b28e3ece27b245633b2ece9ac99f2ec0281970b

Exit status 0: the pair is that tool's row in the labelled set. 1: it is not (the row the set does have is printed).
2: the label cannot answer (no extras digest: a label from before MTL/1.3, or a set whose extras could not be
digested), or the bodies do not match the label's digests. Use the extras digest "-" for a tool with no extras.

When the record names a time rather than a label, give the server's HISTOR id and the time instead of the label:

    python3 pair_in_label.py --digest-lib mcp-tool-set-digest/implementations/python \\
        --server ccbc458711f6a91d --at 2026-12-06T12:00:00Z proje_getir <contract> <extras>

The label used is the one that speaks for that moment: of HISTOR's read at or before it (the latest such read; the
gap to the time is printed). A read made after it says what was served then, not at that time, and between two reads
the log says nothing; with no read at or before the time the answer is 2. This needs HISTOR's `labelsAt` (the
`?at=` answer of /api/v1/servers/<id>).

It checks that the label's set is the one fetched, not that the label is in the witnessed log or signed: that is
verify.py's inclusion check, and an AWR/2 verifier for the label's own signature. Standard library and the
specification's reference implementation (with per_tool, 2026-12-06 or later).
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timezone

HISTOR = "https://histor.modelmarket.dev"


def fetch(path: str) -> bytes:
    req = urllib.request.Request(HISTOR + path, headers={"User-Agent": "amep-pair-in-label/1"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()



def load_digest_lib(folder: str):
    """tool_set_digest.py from exactly this folder, not whichever module of that name was imported first."""
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("tool_set_digest_" + str(abs(hash(folder))), Path(folder) / "tool_set_digest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def _stamp(text: str) -> datetime:
    moment = datetime.fromisoformat(text.strip().replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError("a time needs its zone (Z or an offset)")
    return moment.astimezone(timezone.utc)


def label_at(server: str, at: str, get=fetch) -> tuple[str | None, str]:
    """The label that speaks for `at`: the last, in log order, of those at HISTOR's latest read at or before it."""
    moment = _stamp(at)
    answer = json.loads(get(f"/api/v1/servers/{urllib.parse.quote(server, safe='')}?at="
                            + urllib.parse.quote(moment.strftime("%Y-%m-%dT%H:%M:%SZ"), safe="")))
    if "labelsAt" not in answer:
        return None, "this HISTOR does not answer labelsAt yet, so give the label id instead"
    before = answer["labelsAt"].get("atOrBefore") or []
    if not before:
        after = answer["labelsAt"].get("after") or []
        nxt = f"; its first read after that is {after[0]['observed_at']}" if after else ""
        return None, f"HISTOR has no read of {server} at or before {at}{nxt}, so nothing speaks for that moment"
    chosen = before[-1]
    gap = moment - _stamp(chosen["observed_at"])
    return chosen["id"], f"{chosen['id']}, the read at {chosen['observed_at']}, {gap} before {at}"


def main(argv: list[str] | None = None, get=fetch) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--digest-lib", required=True, help="folder holding tool_set_digest.py")
    ap.add_argument("--server", help="the server's HISTOR id, with --at instead of a label id")
    ap.add_argument("--at", help="RFC 3339 time of the call, with --server")
    ap.add_argument("args", nargs="+", metavar="[label] tool contract extras",
                    help='label id (urn:uuid:…, left out with --server/--at), tool name, per-tool contract digest, '
                         'per-tool extras digest (lowercase hex, or "-" for a tool with none)')
    a = ap.parse_args(argv)
    by_time = bool(a.server or a.at)
    if by_time and not (a.server and a.at):
        ap.error("--server and --at go together")
    if len(a.args) != (3 if by_time else 4):
        ap.error("give tool, contract and extras" + ("" if by_time else ", after the label id"))
    T = load_digest_lib(a.digest_lib)

    if not hasattr(T, "per_tool"):
        print("this tool_set_digest.py has no per_tool (section 9): use the specification of 2026-12-06 or later")
        return 2
    if by_time:
        try:
            label_id, said = label_at(a.server, a.at, get)
        except ValueError as exc:
            ap.error(f"--at: {exc}")
        print(f"label for {a.at}: {said}")
        if label_id is None:
            return 2
        a.label, (a.tool, a.contract, a.extras) = label_id, a.args
    else:
        a.label, a.tool, a.contract, a.extras = a.args
    label = json.loads(get(f"/api/v1/labels/{a.label}"))
    mtl = label["credentialSubject"]["mcpTrustLabel"]
    tool_set = mtl["toolSet"]
    extras_ref = tool_set.get("extras") or {}
    print(f"label {a.label}: profile revision {mtl.get('profileRevision', 'before 1.3')}, observed {mtl.get('observedAt')}")
    if not extras_ref.get("digestSRI") and not extras_ref.get("none"):
        print("the label names no extras digest, so it cannot say which hint the tool carried")
        return 2
    tools = json.loads(get(f"/api/v1/toolsets/{tool_set['digestSRI']}"))
    if T.contract(tools)[0] != tool_set["digestSRI"]:
        print("the set HISTOR served is not the one the label names")
        return 2
    extras = {}
    if extras_ref.get("digestSRI"):
        body = json.loads(get(f"/api/v1/tool-extras/{extras_ref['digestSRI']}"))
        extras = body.get("tools", {})
        whole = [dict(t, **extras.get(t["name"], {})) for t in tools]
        if T.extras(whole)[0] != extras_ref["digestSRI"]:
            print("the extras HISTOR served are not the ones the label names")
            return 2
    whole = [dict(t, **extras.get(t["name"], {})) for t in tools]
    rows = [r for r in T.per_tool(whole) if r["name"] == a.tool]
    want = {"name": a.tool, "contract": {"hex": a.contract.lower()},
            "extras": None if a.extras == "-" else {"hex": a.extras.lower()}}
    if want in rows:
        print(f"{a.tool}: the pair is its row in the labelled set (contract {a.contract[:8]}…, extras {a.extras[:8]}…)")
        return 0
    print(f"{a.tool}: the pair is NOT in the labelled set; the set has {json.dumps(rows) if rows else 'no tool by that name'}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
