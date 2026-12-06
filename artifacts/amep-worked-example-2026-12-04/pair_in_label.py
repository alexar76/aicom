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

It checks that the label's set is the one fetched, not that the label is in the witnessed log or signed: that is
verify.py's inclusion check, and an AWR/2 verifier for the label's own signature. Standard library and the
specification's reference implementation (with per_tool, 2026-12-06 or later).
"""
from __future__ import annotations

import argparse
import json
import sys
import urllib.request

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

def main(argv: list[str] | None = None, get=fetch) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--digest-lib", required=True, help="folder holding tool_set_digest.py")
    ap.add_argument("label", help="label id (urn:uuid:…)")
    ap.add_argument("tool", help="tool name")
    ap.add_argument("contract", help="per-tool contract digest, lowercase hex")
    ap.add_argument("extras", help='per-tool extras digest, lowercase hex, or "-" for a tool with none')
    a = ap.parse_args(argv)
    T = load_digest_lib(a.digest_lib)

    if not hasattr(T, "per_tool"):
        print("this tool_set_digest.py has no per_tool (section 9): use the specification of 2026-12-06 or later")
        return 2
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
