#!/usr/bin/env python3
"""Second reading of the vectors with HISTOR's own code (histor.checkpoint, histor.merkle, histor.logbook), which
shares nothing with check.py. Run from the repository with histor/.venv/bin/python."""
import json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "histor"))
from histor import checkpoint as cp, merkle  # noqa: E402
from histor.logbook import verify_document  # noqa: E402

suite, facts, bad = HERE.parents[1] / "histor/docs/incidents/2026-12-08/vectors", 0, 0


def same(what, got, want):
    global facts, bad
    facts += 1
    if got != want:
        bad += 1
        print("DIFFERS", what, got, want)


raw = lambda p: [bytes.fromhex(h) for h in p]
for v in json.loads((suite / "manifest.json").read_text())["vectors"]:
    d = suite / v["dir"]
    ev, ex = (json.loads((d / n).read_text()) for n in ("evidence.json", "expected.json"))
    rows, leaf = {r["file"]: r for r in ex["views"]}, bytes.fromhex(ev["entry_leaf_hash"])
    log = cp.VerifierKey.parse((d / "log.vkey").read_text().strip())
    keys = [cp.VerifierKey.parse(k) for k in (d / "witnesses.vkeys").read_text().split()]
    for f, r in rows.items():
        text = (d / f).read_text(encoding="utf-8")
        if f.endswith(".txt"):
            note = cp.parse_note(text)
            head = cp.parse_checkpoint_text(note.text)
            same((v["id"], f, "size and root"), (head.tree_size, head.root.hex()), (r["tree_size"], r["root"]))
            same((v["id"], f, "log signature"), cp.verify_log_signature(note, log), r["log_signature"] == "valid")
            times = {k.name: t for k in keys for s in note.signatures if (s.name, s.key_id) == (k.name, k.key_id)
                     for t in [cp.verify_cosignature(note.text, s, k)] if t is not None}
            same((v["id"], f, "witness times"), times, r["witness_times"])
        else:
            doc = json.loads(text)
            same((v["id"], f, "size and root"), (doc["treeSize"], doc["rootHash"]), (r["tree_size"], r["root"]))
            same((v["id"], f, "log signature"), verify_document(doc, doc["log"], "histor.sth/v1"), True)
        p = ev["inclusion_proofs"].get(f)
        got = p is not None and merkle.verify_inclusion(leaf, ev["entry_index"], r["tree_size"], raw(p), bytes.fromhex(r["root"]))
        same((v["id"], f, "inclusion"), got, r["inclusion_verified"])
    for k, p in ev["consistency_proofs"].items():
        a, b = (rows[x] for x in k.split(" -> "))
        got = merkle.verify_consistency(a["tree_size"], b["tree_size"], raw(p), bytes.fromhex(a["root"]), bytes.fromhex(b["root"]))
        same((v["id"], k), got, a["consistent_with_current"] if b["file"] == "current.txt" else b["extends_witnessed_checkpoint"])
print("%d facts compared, %d differ" % (facts, bad))
sys.exit(1 if bad or not facts else 0)
