"""The same servers read again on another day: which revision-dependent lists come back?

    python3 compare_days.py [FOLDER_OF_THE_SECOND_RUN]     # default run2/

Reads run/ (24 December) and the second run (the same targets, the same reader and script), classes each server on
each day with analyze.py's rules, and writes days.json: how the 218 servers of the first day look on the second, how
many more the second day finds, and the shares by asked revision on the second day.
"""

from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from analyze import ASKED, both, classify, load, pattern

HERE = Path(__file__).parent


def shares(rows: dict, classes: dict) -> dict:
    """Among servers that gave the asked revision, how many list tools differently from reading A (as analyze.py)."""
    six = [r for i, r in rows.items() if classes[i] in ("same", "by-revision", "every-read")]
    out = {}
    for key in ("B", "C", "D", "S"):
        gave = [r for r in six if (r["readings"]["S"].get("stateless") if key == "S"
                                   else r["readings"][key]["negotiated"] == ASKED[key])]
        differ = sum(1 for r in gave if classes[r["id"]] == "by-revision"
                     and both(r["readings"][key]) != both(r["readings"]["A"]))
        out[ASKED[key]] = {"gave_it": len(gave), "list_differs_from_A": differ,
                           "pct": round(100 * differ / len(gave), 2) if gave else None}
    return out


def main() -> int:
    second = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "run2"
    one, _ = load(HERE / "run")
    two, _ = load(second)
    c1 = {i: classify(r["readings"]) for i, r in one.items()}
    c2 = {i: classify(r["readings"]) for i, r in two.items()}
    dep1 = {i for i, c in c1.items() if c == "by-revision"}
    dep2 = {i for i, c in c2.items() if c == "by-revision"}
    full = ("same", "by-revision", "every-read")
    six_both = {i for i in one if c1[i] in full and c2.get(i) in full}

    def window(rows: dict) -> list:
        return [min(r["at"] for r in rows.values()), max(r["at"] for r in rows.values())]

    same_pattern = {i for i in dep1 & dep2 if pattern(one[i]["readings"]) == pattern(two[i]["readings"])}
    out = {
        "first": {"window_utc": window(one), "servers": len(one), "classes": dict(Counter(c1.values()).most_common())},
        "second": {"window_utc": window(two), "servers": len(two), "classes": dict(Counter(c2.values()).most_common()),
                   "all_six_read": sum(1 for c in c2.values() if c in full),
                   "share_among_servers_that_gave_the_asked_revision": shares(two, c2)},
        "first_day_by_revision_on_the_second_day": {
            "servers": len(dep1),
            "class": dict(Counter(c2.get(i, "not in the second run") for i in dep1).most_common()),
            "by_revision_with_the_same_pattern": len(same_pattern),
            "of_those_the_same_lists_in_all_six_readings": sum(
                1 for i in same_pattern
                if all(both(one[i]["readings"][k]) == both(two[i]["readings"][k]) for k in ASKED)),
        },
        "second_day_by_revision_on_the_first_day": {
            "servers": len(dep2),
            "class": dict(Counter(c1.get(i, "not in the first run") for i in dep2).most_common()),
        },
        "read_six_times_on_both_days": {
            "servers": len(six_both),
            "by_revision_on_both": len(dep1 & dep2 & six_both),
            "only_on_the_first": len((dep1 - dep2) & six_both),
            "only_on_the_second": len((dep2 - dep1) & six_both),
            "class_on_the_second_of_first_only": dict(Counter(c2[i] for i in (dep1 - dep2) & six_both).most_common()),
            "class_on_the_first_of_second_only": dict(Counter(c1[i] for i in (dep2 - dep1) & six_both).most_common()),
        },
        "every_read_on_the_first_day": dict(Counter(c2.get(i, "not in the second run")
                                                    for i, c in c1.items() if c == "every-read").most_common()),
    }
    (HERE / "days.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    print(json.dumps(out, indent=1, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
