#!/usr/bin/env python3
"""Check the worked example for AMEP: one MCP tool whose readOnlyHint went false -> true while its description says
it writes to disk, with its per-tool digests (mcp-tool-set-digest/1 section 9) and HISTOR's log entries around the
switch, and the same tool read again under HISTOR's labels of profile revision 1.3, which carry the extras digest.

    git clone https://github.com/alexar76/mcp-tool-set-digest
    python3 verify.py --digest-lib mcp-tool-set-digest/implementations/python example.json

Python 3.9+, standard library only, plus tool_set_digest.py (the specification's reference implementation; its
per_tool function, added 2026-12-06, is used when present). It fetches four label documents, their inclusion proofs
and the cosigned checkpoint from https://histor.modelmarket.dev (about a dozen small GETs). What it checks:

  1. the per-tool contract digest of the tool in the 0.2.1, 0.8.5 and 0.8.24 sets (equal: description and schemas
     did not change), and its per-tool extras digest (0.2.1 differs from 0.8.5: the hint moved; 0.8.24 equals 0.8.5);
  2. each set's contract digest equals the toolSet.digestSRI in the label of that read;
  3. each set's extras digest equals the one HISTOR recorded for that read; for the 0.8.24 read, it equals the
     toolSet.extras.digestSRI the MTL/1.3 label itself carries (profile mcp-tool-set-digest/1#8.1);
  4. each label's leaf hash, SHA-256(0x00 || RFC 8785 text of the label), is included in the tree at the size of the
     newest checkpoint outside witnesses co-signed, and the recomputed root equals the root in that checkpoint note;
  5. the two per-tool digests AMEP's interpretation record binds (contract 076cccdf..., extras 3fd38dc4...) are the
     tool's row in the 0.8.24 set, whose contract and extras digests that witnessed label carries.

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


RECORDED: dict[str, str] | None = None  # path -> file, with --recorded


def get(path: str) -> bytes:
    if RECORDED is not None:
        # --recorded: the answers saved by --record, so the example runs without the network. The checks are the
        # same; what they then show is that the saved answers are consistent, not that HISTOR serves them today.
        with open(RECORDED[path], "rb") as fh:
            return fh.read()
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



def load_digest_lib(folder: str):
    """tool_set_digest.py from exactly this folder, not whichever module of that name was imported first."""
    import importlib.util
    from pathlib import Path

    spec = importlib.util.spec_from_file_location("tool_set_digest_" + str(abs(hash(folder))), Path(folder) / "tool_set_digest.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("example")
    ap.add_argument("--digest-lib", required=True, help="folder holding tool_set_digest.py")
    ap.add_argument("--record", metavar="DIR", help="also save every answer fetched from HISTOR in DIR")
    ap.add_argument("--recorded", metavar="DIR", help="read the answers saved by --record instead of fetching them")
    a = ap.parse_args(argv)
    global RECORDED, get
    if a.recorded:
        index = json.load(open(f"{a.recorded}/index.json", encoding="utf-8"))
        RECORDED = {path: f"{a.recorded}/{file}" for path, file in index.items()}
    elif a.record:
        import os
        os.makedirs(a.record, exist_ok=True)
        fetch, saved = get, {}

        def get(path: str) -> bytes:  # noqa: F811 - wraps the network fetch to keep a copy
            body = fetch(path)
            file = hashlib.sha256(path.encode()).hexdigest()[:16] + ".json"
            with open(f"{a.record}/{file}", "wb") as fh:
                fh.write(body)
            saved[path] = file
            with open(f"{a.record}/index.json", "w", encoding="utf-8") as fh:
                json.dump(saved, fh, indent=1, sort_keys=True)
            return body
    T = load_digest_lib(a.digest_lib)

    ex = json.load(open(a.example, encoding="utf-8"))
    name = ex["tool"]
    ok = True

    def check(label: str, cond: bool, detail: str = "") -> None:
        nonlocal ok
        ok &= cond
        print(("ok    " if cond else "FAIL  ") + label + (f"  {detail}" if detail else ""))

    # 1-3: digests from the recorded definitions
    sides = [side for side in ("before", "after", "current") if side in ex]
    per_tool = {}
    for side in sides:
        s = ex[side]
        tools = s["tools"]
        contract_set, _ = T.contract(tools)
        check(f"{side} ({s['packageVersion']}): set contract digest = label toolSet.digestSRI",
              contract_set == s["toolSetDigest"], contract_set)
        extras_body = json.loads(s["extrasJson"])
        extras_set = sri(T.canonical(extras_body).encode("utf-8"))
        check(f"{side} ({s['packageVersion']}): set extras digest = HISTOR's recorded digest",
              extras_set == s["extrasDigest"], extras_set)
        tool = next(t for t in tools if t["name"] == name)
        c = hashlib.sha256(T.canonical(T.contract_entry(tool)).encode("utf-8")).hexdigest()
        x = hashlib.sha256(T.canonical(extras_body["tools"][name]).encode("utf-8")).hexdigest()
        if hasattr(T, "per_tool"):
            # The reference's section 9 list over the whole definitions (stored definitions plus stored extras).
            whole = [dict(t, **extras_body["tools"].get(t["name"], {})) for t in tools]
            rows = [r for r in T.per_tool(whole) if r["name"] == name]
            check(f"{side}: per_tool() gives the same row", rows == [{"name": name, "contract": {"hex": c}, "extras": {"hex": x}}])
        per_tool[side] = (c, x)
        print(f"      {side}: {name} contract {c}")
        print(f"      {side}: {name} extras   {x}  {json.dumps(extras_body['tools'][name])}")
    check("per-tool contract digest unchanged across the switch", per_tool["before"][0] == per_tool["after"][0])
    check("per-tool extras digest moved", per_tool["before"][1] != per_tool["after"][1])
    for side, key in (("before", 0), ("before", 1), ("after", 0), ("after", 1)):
        want = ex["perTool"][side]["contract" if key == 0 else "extras"]
        check(f"{side}: per-tool {'contract' if key == 0 else 'extras'} digest = the one in example.json",
              per_tool[side][key] == want)
    if "current" in per_tool:
        check("0.8.24: per-tool contract digest = 0.8.5's (description and schemas unchanged)", per_tool["current"][0] == per_tool["after"][0])
        check("0.8.24: per-tool extras digest = 0.8.5's (readOnlyHint still true)", per_tool["current"][1] == per_tool["after"][1])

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
        extras = m["toolSet"].get("extras")
        if extras is None:
            print(f"      profile revision {m.get('profileRevision', 'before 1.3')}: the label names no extras digest")
            continue
        check(f"      profile revision {m.get('profileRevision')}: toolSet.extras names mcp-tool-set-digest/1#8.1",
              extras.get("profile") == "mcp-tool-set-digest/1#8.1")
        check(f"      its toolSet.extras.digestSRI is the {lab['read']} set's extras digest, recomputed above",
              extras.get("digestSRI") == ex[lab["read"]]["extrasDigest"], str(extras.get("digestSRI")))
        if lab["read"] == "current" and "interpretationRecord" in ex:
            rec = ex["interpretationRecord"]
            check(f"5: AMEP's interpretation record (contract {rec['contract'][:8]}..., extras {rec['extras'][:8]}...) "
                  f"is {name}'s row in the set this witnessed label covers",
                  (rec["contract"], rec["extras"]) == per_tool["current"])
    print("all checks passed" if ok else "SOME CHECKS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
