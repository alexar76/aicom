#!/usr/bin/env python3
"""Build the SCITT vectors of HISTOR's log fork of 8 December 2026 from what was kept of both histories.

    build.py wanted            prints the SQL that reads the needed tree nodes (read only) from the frozen log's database
    build.py make              writes histor/docs/incidents/2026-12-08/vectors/ from source/ (nodes.tsv, entry.json, the notes, the heads)

Node sources: 'lost' = evidence/lost-branch-nodes.json of the host-move record (the first history, recovered from
disk), 'table' = log_nodes (the shared history and the restored log), 'second' = log_nodes_before_rebuild_20261208.
"""
import base64, datetime, hashlib, json, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "histor"))
from histor import merkle  # noqa: E402  (the service's own proof code; check.py is written separately)

SPLIT, WIT, HEAD, NOW = 4418706, 4419348, 4419696, 4458657
FIRST_ENTRY, FORK_ENTRY, MOVED_ENTRY = 4419340, 4419498, 4419498 + (WIT - SPLIT)
SRC, OUT = HERE / "source", REPO / "histor/docs/incidents/2026-12-08/vectors"
LOST = {tuple(map(int, k.split(":"))): bytes.fromhex(v[0]) for k, v in json.loads(
    (REPO / "artifacts/histor-host-move-2026-12-08/evidence/lost-branch-nodes.json").read_text()).items() if len(v) == 1}


class Reader:
    def __init__(self, nodes=None):
        self.nodes, self.wanted = nodes, set()

    def get(self, table, level, idx):
        if self.nodes is None:
            self.wanted.add((table, level, idx))
            return b"\0" * 32
        return self.nodes[(table, level, idx)]

    def first(self, level, idx):
        if ((idx + 1) << level) <= SPLIT:
            return self.get("table", level, idx)
        if (level, idx) in LOST:
            return LOST[(level, idx)]
        if level == 0:
            raise KeyError("leaf %d of the first history was not recovered" % idx)
        return merkle.node_hash(self.first(level - 1, 2 * idx), self.first(level - 1, 2 * idx + 1))

    def second(self, level, idx):
        return self.get("table" if ((idx + 1) << level) <= SPLIT else "second", level, idx)

    def now(self, level, idx):
        return self.get("table", level, idx)


VIEWS = {"checkpoint-4419348.txt": (WIT, "first"), "head-first.json": (HEAD, "first"),
         "head-second.json": (HEAD, "second"), "current.txt": (NOW, "now")}


def everything(reader):
    roots = {f: merkle.tree_root(n, getattr(reader, v)) for f, (n, v) in VIEWS.items()}
    incl = {i: {f: [h.hex() for h in merkle.inclusion_proof(i, n, getattr(reader, v))]
                for f, (n, v) in VIEWS.items() if i < n} for i in (FIRST_ENTRY, FORK_ENTRY, MOVED_ENTRY)}
    cons = {a + " -> " + b: [h.hex() for h in merkle.consistency_proof(VIEWS[a][0], VIEWS[b][0], getattr(reader, VIEWS[b][1]))]
            for a, b in (("checkpoint-4419348.txt", "head-first.json"), ("checkpoint-4419348.txt", "head-second.json"),
                         ("checkpoint-4419348.txt", "current.txt"), ("head-first.json", "current.txt"),
                         ("head-second.json", "current.txt"))}
    leaves = {"first": reader.first(0, FIRST_ENTRY), "first-fork": reader.first(0, FORK_ENTRY),
              "second-fork": reader.second(0, FORK_ENTRY), "moved": reader.now(0, MOVED_ENTRY)}
    return roots, incl, cons, leaves


def unix(text):
    return int(datetime.datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=datetime.timezone.utc).timestamp())


def make():
    nodes = {}
    for line in (SRC / "nodes.tsv").read_text().split("\n"):
        if line.count("|") == 3:
            table, level, idx, digest = line.split("|")
            nodes[(table, int(level), int(idx))] = bytes.fromhex(digest)
    roots, incl, cons, leaves = everything(Reader(nodes))
    heads = json.loads((REPO / "histor/docs/incidents/2026-12-08/fork-heads.json").read_text())
    entry = (SRC / "entry.json").read_bytes()
    assert roots["head-first.json"].hex() == heads[0]["rootHash"] and roots["head-second.json"].hex() == heads[1]["rootHash"]
    assert merkle.leaf_hash(entry) == leaves["second-fork"] == leaves["moved"]
    cosigs = (REPO / "histor/docs/incidents/2026-12-08/cosignatures-4419348.txt").read_text()
    files = {
        "log.vkey": (SRC / "log.vkey").read_text(), "witnesses.vkeys": (SRC / "witnesses.vkeys").read_text(),
        "checkpoint-4419348.txt": "histor.modelmarket.dev/log\n%d\n%s\n\n%s" % (
            WIT, base64.b64encode(roots["checkpoint-4419348.txt"]).decode(), cosigs),
        "head-first.json": json.dumps(heads[0], indent=2) + "\n", "head-second.json": json.dumps(heads[1], indent=2) + "\n",
        "current.txt": (SRC / "checkpoint-4458657.txt").read_text()}
    W, F, S, C = "checkpoint-4419348.txt", "head-first.json", "head-second.json", "current.txt"
    cases = [
        ("witnessed-entry-T0820", FIRST_ENTRY, "first", None, "2026-12-08T08:20:00Z", [W], None,
         "Entry in the last checkpoint both the witnesses and the first history share. The restored log extends it."),
        ("first-branch-entry-T0830", FORK_ENTRY, "first-fork", None, "2026-12-08T08:30:00Z", [W, F], None,
         "Entry of the first history, added after the witnessed checkpoint. The log signed a head over it; no witness did."),
        ("second-branch-entry-T1000", FORK_ENTRY, "second-fork", entry, "2026-12-08T10:00:00Z", [W, S], "2026-12-08T08:57:48Z",
         "Entry of the second history at the same index and tree size. The log signed a head over it; the witnesses refused that history."),
        ("second-branch-entry-moved-T1000", MOVED_ENTRY, "moved", entry, "2026-12-08T10:00:00Z", [W], "2026-12-08T08:57:48Z",
         "The same document after the repair: appended again to the restored log, 642 positions later. Its anchor time is that of the repair."),
        ("second-branch-entry-moved-T1600", MOVED_ENTRY, "moved", entry, "2026-12-08T16:00:00Z", [W], "2026-12-08T08:57:48Z",
         "The same evidence asked at a later T."),
    ]
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(OUT))
    import check
    index = []
    for name, i, leaf, document, at, saved, claim, text in cases:
        d = OUT / "v1" / name
        d.mkdir(parents=True, exist_ok=True)
        use = ["log.vkey", "witnesses.vkeys", *saved, C]
        for f in use:
            (d / f).write_text(files[f], encoding="utf-8")
        if document is not None:
            (d / "entry.json").write_bytes(document)
        evidence = {"entry_index": i, "entry_leaf_hash": leaves[leaf].hex(), "entry_file": "entry.json" if document else None,
                    "T": unix(at), "T_utc": at, "tolerance": 60, "tolerance_basis": "verifier convention",
                    "service_registration_time": unix(claim) if claim else None, "saved": saved,
                    "inclusion_proofs": {f: incl[i][f] for f in [*saved, C] if f in incl[i]},
                    "consistency_proofs": {k: v for k, v in cons.items() if set(k.split(" -> ")) <= {*saved, C}}}
        (d / "evidence.json").write_text(json.dumps(evidence, indent=2) + "\n")
        expected = {"description": text, **check.evaluate(d)}
        (d / "expected.json").write_text(json.dumps(expected, indent=2) + "\n")
        index.append({"id": name, "dir": "v1/" + name, "description": text,
                      **{k: expected[k] for k in ("not_after", "held_at_T", "view_consistent")}})
    (OUT / "manifest.json").write_text(json.dumps({"vectors": index}, indent=2) + "\n")
    listed = sorted(p for p in OUT.rglob("*") if p.is_file() and p.name not in ("SHA256SUMS", "README.md", "index.html", ".gitattributes")
                    and "__pycache__" not in p.parts)
    (OUT / "SHA256SUMS").write_text("".join("%s  %s\n" % (hashlib.sha256(p.read_bytes()).hexdigest(), p.relative_to(OUT)) for p in listed))


if __name__ == "__main__":
    if sys.argv[1:] == ["wanted"]:
        r = Reader()
        everything(r)
        print("set default_transaction_read_only=on; set statement_timeout='20s';")
        for table, name in (("table", "log_nodes"), ("second", "log_nodes_before_rebuild_20261208")):
            pairs = ",".join("(%d,%d)" % (l, i) for t, l, i in sorted(r.wanted) if t == table)
            print("select '%s',level,idx,hash from %s where (level,idx) in (%s);" % (table, name, pairs))
    else:
        make()
