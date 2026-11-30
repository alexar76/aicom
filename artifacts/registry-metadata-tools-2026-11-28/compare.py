"""Registry entries that describe their tools in publisher-provided metadata, against what HISTOR read from them.

    python3 compare.py results/export.jsonl        # writes results/summary.json and results/entries.csv

Input: one JSON line per latest active entry of the official MCP registry whose
`_meta["io.modelcontextprotocol.registry/publisher-provided"]` has `tools`, `tool_count`/`toolCount` or a tool-sets
block (export.sql, HISTOR's PostgreSQL, read-only). Each line carries HISTOR's targets for that server name with the
tool list HISTOR last read (remote endpoint or package sandbox).

What the metadata says is compared by tool name only: most lists here are names, or objects with a name and a price.
A name list is compared with each target HISTOR read; the entry takes the best target (equal beats the rest).
"""

from __future__ import annotations

import csv
import json
import sys
from collections import Counter
from pathlib import Path

EQUAL, META_MORE, SERVED_MORE, BOTH, DISJOINT = "equal", "metadata lists more", "server serves more", \
    "some added, some missing", "no name in common"
ORDER = [EQUAL, SERVED_MORE, META_MORE, BOTH, DISJOINT]


def meta_names(tools):
    """Tool names from a `tools` value, or None when it is not a list of names (a count, a grouping, prose)."""
    if not isinstance(tools, list) or not tools:
        return None
    names = []
    for t in tools:
        if isinstance(t, str):
            names.append(t.strip())
        elif isinstance(t, dict) and isinstance(t.get("name"), str):
            names.append(t["name"].strip())
        else:
            return None
    return {n for n in names if n} or None


def classify(meta: set[str], served: set[str]) -> str:
    if meta == served:
        return EQUAL
    common = meta & served
    if not common:
        return DISJOINT
    if meta < served:
        return SERVED_MORE
    if served < meta:
        return META_MORE
    return BOTH


def main(path: str) -> None:
    rows = [json.loads(line) for line in Path(path).read_text().splitlines() if line.startswith("{")]
    out_dir = Path(path).parent
    entries = []
    for r in rows:
        targets = [t for t in (r["targets"] or []) if not t["delisted"]]
        read = [t for t in targets if t["served_body"]]
        names = meta_names(r["tools"])
        shape = ("names" if names else
                 "count" if isinstance(r["tools"], (int, float)) or (r["tools"] is None and r["tool_count"] is not None)
                 else "histor block only" if r["tools"] is None and r["histor_block"] is not None
                 else "other")
        e = {"name": r["name"], "version": r["version"], "publisher": r["name"].split("/")[0], "shape": shape,
             "meta_n": len(names) if names else (r["tools"] if isinstance(r["tools"], (int, float)) else r["tool_count"]),
             "remotes": r["n_remotes"], "packages": r["n_packages"], "targets": len(targets), "read": len(read),
             "histor_block": r["histor_block"] is not None, "class": None, "served_n": None, "target": None,
             "endpoint": None, "transport": None, "served": None, "unchanged_since": None, "last_ok": None,
             "only_meta": "", "only_served": ""}
        if names and read:
            best = None
            for t in read:
                served = {x["name"] for x in t["served_body"] if isinstance(x, dict) and isinstance(x.get("name"), str)}
                k = classify(names, served)
                key = (ORDER.index(k), -len(names & served))
                if best is None or key < best[0]:
                    best = (key, k, t, served)
            _, k, t, served = best
            e.update({"class": k, "served_n": len(served), "target": t["id"], "endpoint": t["endpoint"],
                      "transport": t["transport"], "served": t["served"], "unchanged_since": t["unchanged_since"],
                      "last_ok": t["last_ok"], "only_meta": " ".join(sorted(names - served)[:20]),
                      "only_served": " ".join(sorted(served - names)[:20])})
        elif shape == "count" and read:
            t = read[0]
            e.update({"class": "count equal" if e["meta_n"] == t["served_n"] else "count differs",
                      "served_n": t["served_n"], "target": t["id"], "endpoint": t["endpoint"],
                      "transport": t["transport"], "served": t["served"], "last_ok": t["last_ok"]})
        entries.append(e)

    named = [e for e in entries if e["shape"] == "names"]
    compared = [e for e in named if e["class"]]
    by_class = Counter(e["class"] for e in compared)
    pubs = lambda es: len({e["publisher"] for e in es})  # noqa: E731
    summary = {
        "source": "HISTOR registry_entries + targets + blobs, read-only export (export.sql)",
        "entries_with_tool_metadata": len(entries), "publishers": pubs(entries),
        "by_shape": dict(Counter(e["shape"] for e in entries)),
        "name_lists": {"entries": len(named), "publishers": pubs(named),
                       "remote": sum(1 for e in named if e["remotes"]), "package_only": sum(1 for e in named if not e["remotes"]),
                       "read_by_histor": len(compared), "publishers_read": pubs(compared),
                       "by_class": {k: by_class.get(k, 0) for k in ORDER},
                       "equal_publishers": pubs([e for e in compared if e["class"] == EQUAL]),
                       "differ_publishers": pubs([e for e in compared if e["class"] != EQUAL])},
        "counts": dict(Counter(e["class"] for e in entries if e["shape"] == "count" and e["class"])),
        "count_only_entries": sum(1 for e in entries if e["shape"] == "count"),
        "with_histor_block": sorted(e["name"] for e in entries if e["histor_block"]),
        "top_publishers_name_lists": Counter(e["publisher"] for e in named).most_common(15),
    }
    (out_dir / "summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    with (out_dir / "entries.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(entries[0].keys()))
        w.writeheader()
        w.writerows(entries)
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "results/export.jsonl")
