"""What exactly differs, for the parts of the count the summary only names: tool sets, schemas, descriptions.

    python3 details.py

Reads run/ and run2/ beside it (as analyze.py and compare_days.py do) and writes details.json:
- every server whose set of tool names differs by revision: which tools go and come under which reading, how many
  of them carry MCP Apps metadata (`_meta.ui`) or `execution`, and whether the same sets came back in the second run;
- where schemas differ beyond the `$schema` value, by generalised path and asked revision;
- how many servers drop a `{"result": ...}` wrapper from `outputSchema`;
- which servers change a description, and by how many characters (the texts are in run/differing.jsonl.xz).
"""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from analyze import ASKED, by_name, classify, difference, load, schema_paths

HERE = Path(__file__).parent
READINGS = ("B", "C", "D", "S")
ALL = ("A", "B", "C", "D", "S", "A2")


def has_ui(tool: dict) -> bool:
    meta = tool.get("_meta") or {}
    return "ui" in meta or any(key.startswith("ui/") for key in meta)


def main() -> int:
    rows, lists = load(HERE / "run")
    rows2, lists2 = load(HERE / "run2")
    dep = sorted((i for i, r in rows.items() if classify(r["readings"]) == "by-revision"),
                 key=lambda i: rows[i]["endpoint"])
    sets, paths, wrapper, descriptions = [], {ASKED[k]: defaultdict(set) for k in READINGS}, set(), []
    for i in dep:
        base = by_name(lists[i]["A"])
        per_reading = []
        for k in READINGS:
            other = by_name(lists[i][k])
            gone, new = sorted(set(base) - set(other)), sorted(set(other) - set(base))
            if gone or new:
                per_reading.append({
                    "asked": ASKED[k], "negotiated": rows[i]["readings"][k]["negotiated"],
                    "tools_under_2025-06-18": len(base), "tools_under_this_reading": len(other),
                    "gone": gone, "new": new,
                    "gone_with_ui_metadata": sum(1 for n in gone if has_ui(base[n])),
                    "gone_with_execution": sum(1 for n in gone if "execution" in base[n]),
                    "new_with_execution": sum(1 for n in new if "execution" in other[n])})
            labels = difference(lists[i]["A"], lists[i][k])
            changed = []
            for name in sorted(set(base) & set(other)):
                for key in ("inputSchema", "outputSchema"):
                    a, x = base[name].get(key), other[name].get(key)
                    if a is None or x is None or a == x:
                        continue
                    found = set(schema_paths(a, x, key))
                    for path in {p for p in found if not p.endswith("/$schema changed")}:
                        paths[ASKED[k]][path].add(i)
                    if (key == "outputSchema" and isinstance(a, dict) and isinstance(x, dict)
                            and set(a.get("properties") or {}) == {"result"} and "result" not in (x.get("properties") or {})):
                        wrapper.add(i)
                a, x = base[name].get("description") or "", other[name].get("description") or ""
                if a != x:
                    changed.append({"tool": name, "characters_under_2025-06-18": len(a), "characters_under_this_reading": len(x)})
            if changed and "description changed" in labels:
                descriptions.append({"id": i, "endpoint": rows[i]["endpoint"], "asked": ASKED[k], "tools": changed})
        if per_reading:
            again = None
            if i in lists2:
                again = all(set(by_name(lists[i][k])) == set(by_name(lists2[i][k])) for k in ALL)
            sets.append({"endpoint": rows[i]["endpoint"], "readings": per_reading,
                         "second_run": ("the same sets in all six readings" if again else
                                        "other sets" if again is False else classify(rows2[i]["readings"]))})
    out = {
        "tool_sets_differ": {"servers": len(sets),
                             "second_run_same_sets": sum(1 for s in sets if s["second_run"].startswith("the same")),
                             "by_server": sets},
        "schema_paths_servers_by_asked_revision": {
            asked: dict(sorted(((p, len(s)) for p, s in found.items()), key=lambda kv: (-kv[1], kv[0])))
            for asked, found in paths.items()},
        "outputSchema_loses_result_wrapper_servers": len(wrapper),
        # A server is a registry entry, as everywhere in the study: two entries may share one address.
        "descriptions_differ": {"servers": len({d["id"] for d in descriptions}), "by_server": descriptions},
    }
    (HERE / "details.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    t = out["tool_sets_differ"]
    print(t["servers"], "servers with other tool sets;", t["second_run_same_sets"], "the same in the second run;",
          out["outputSchema_loses_result_wrapper_servers"], "drop the result wrapper;",
          out["descriptions_differ"]["servers"], "change a description")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
