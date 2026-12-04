#!/usr/bin/env python3
"""Check the worked example for AMEP: one MCP tool whose readOnlyHint went false -> true while its description says
it writes to disk, with its per-tool digests (mcp-tool-set-digest/1 section 9) and HISTOR's log entries around the
switch.

    git clone https://github.com/alexar76/mcp-tool-set-digest
    python3 verify.py --digest-lib mcp-tool-set-digest/implementations/python example.json

Python 3.9+, standard library only, plus tool_set_digest.py (the specification's reference implementation). It
fetches three label documents, their inclusion proofs and the cosigned checkpoint from https://histor.modelmarket.dev
(about ten small GETs). What it checks:

  1. the per-tool contract digest of the tool in the set before and after the switch (equal: description and schemas
     did not change), and its per-tool extras digest before and after (different: the hint moved);
  2. each set's contract digest equals the toolSet.digestSRI in the label of that read;
  3. each set's extras digest equals the fromExtrasDigest / toExtrasDigest HISTOR recorded for the switch;
  4. each label's leaf hash, SHA-256(0x00 || RFC 8785 text of the label), is included in the tree at the size of the
     newest checkpoint outside witnesses co-signed, and the recomputed root equals the root in that checkpoint note.

What it does not check: the signatures (the log's and the witnesses' lines in the checkpoint note, the label's own
Data Integrity proof, the snapshot manifest's signature). Those need Ed25519 / ML-DSA code beyond the standard
library; the note and keys are at the URLs printed.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
import urllib.request

HISTOR = "https://histor.modelmarket.dev"


def get(path: str) -> bytes:
    req = urllib.request.Request(HISTOR + path, headers={"User-Agent": "amep-worked-example-verify/1"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        return resp.read()


def sri(data: bytes) -> str:
    return "sha256-" + base64.b64encode(hashlib.sha256(data).digest()).decode()


def root_from_inclusion(index: int, size: int, leaf: bytes, path: list[bytes]) -> bytes:
    """RFC 9162 section 2.1.3.2."""
    fn, sn, r = index, size - 1, leaf
    for p in path:
        if sn == 0:
            raise ValueError("proof longer than the tree")
        if fn & 1 or fn == sn:
            r = hashlib.sha256(b"\x01" + p + r).digest()
            if not fn & 1:
                while fn and not fn & 1:
                    fn >>= 1
                    sn >>= 1
        else:
            r = hashlib.sha256(b"\x01" + r + p).digest()
        fn >>= 1
        sn >>= 1
    if sn != 0:
        raise ValueError("proof shorter than the tree")
    return r


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("example")
    ap.add_argument("--digest-lib", required=True, help="folder holding tool_set_digest.py")
    a = ap.parse_args()
    sys.path.insert(0, a.digest_lib)
    import tool_set_digest as T  # noqa: E402

    ex = json.load(open(a.example, encoding="utf-8"))
    name = ex["tool"]
    ok = True

    def check(label: str, cond: bool, detail: str = "") -> None:
        nonlocal ok
        ok &= cond
        print(("ok    " if cond else "FAIL  ") + label + (f"  {detail}" if detail else ""))

    # 1-3: digests from the recorded definitions
    per_tool = {}
    for side in ("before", "after"):
        s = ex[side]
        tools = s["tools"]
        contract_set, _ = T.contract(tools)
        check(f"{side}: set contract digest = label toolSet.digestSRI", contract_set == s["toolSetDigest"],
              contract_set)
        extras_body = json.loads(s["extrasJson"])
        extras_set = sri(T.canonical(extras_body).encode("utf-8"))
        check(f"{side}: set extras digest = HISTOR's recorded digest", extras_set == s["extrasDigest"], extras_set)
        tool = next(t for t in tools if t["name"] == name)
        c = hashlib.sha256(T.canonical(T.contract_entry(tool)).encode("utf-8")).hexdigest()
        x = hashlib.sha256(T.canonical(extras_body["tools"][name]).encode("utf-8")).hexdigest()
        per_tool[side] = (c, x)
        print(f"      {side}: {name} contract {c}")
        print(f"      {side}: {name} extras   {x}  {json.dumps(extras_body['tools'][name])}")
    check("per-tool contract digest unchanged across the switch", per_tool["before"][0] == per_tool["after"][0])
    check("per-tool extras digest moved", per_tool["before"][1] != per_tool["after"][1])
    for side, key in (("before", 0), ("before", 1), ("after", 0), ("after", 1)):
        want = ex["perTool"][side]["contract" if key == 0 else "extras"]
        check(f"{side}: per-tool {'contract' if key == 0 else 'extras'} digest = the one in example.json",
              per_tool[side][key] == want)

    # 4: labels in the witnessed tree
    note = get("/api/v1/log/checkpoint/cosigned").decode("utf-8")
    lines = note.split("\n")
    size, root = int(lines[1]), base64.b64decode(lines[2])
    witnesses = sorted({ln.split(" ")[1] for ln in lines if ln.startswith("— ")} - {lines[0]})
    print(f"      cosigned checkpoint: size {size}, root {root.hex()}, cosigned by {', '.join(witnesses)}")
    for lab in ex["labels"]:
        doc = json.loads(get(f"/api/v1/labels/{lab['id']}"))
        leaf = hashlib.sha256(b"\x00" + T.canonical(doc).encode("utf-8")).digest()
        proof = json.loads(get(f"/api/v1/labels/{lab['id']}/proof?tree_size={size}"))
        got = root_from_inclusion(proof["leafIndex"], size, leaf, [bytes.fromhex(h) for h in proof["inclusionProof"]])
        m = doc["credentialSubject"]["mcpTrustLabel"]
        check(f"label {lab['id']} ({doc['credentialSubject']['method']['id'].rsplit(':', 1)[-1]}, "
              f"observed {m['observedAt']}, leaf {proof['leafIndex']}) is in the cosigned tree", got == root)
        check(f"      its toolSet.digestSRI is the {lab['read']} set", m["toolSet"]["digestSRI"] == ex[lab["read"]]["toolSetDigest"])
    print("all checks passed" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
