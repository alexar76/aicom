"""Fold the protocol-revision run into counts.

Input: run/readings.jsonl.xz (one line per server, six readings), run/differing.jsonl.xz (the tool lists
of the servers whose readings disagree), and the same two files of the second pass in run/confirm/.
Output: summary.json and servers.tsv (one line per server whose readings disagree).

A reading is compared by two digests HISTOR already publishes: the tool-set digest (name, description,
inputSchema, outputSchema) and the digest of everything else a tool carries (title, annotations,
execution, icons, _meta and so on).
"""
from __future__ import annotations

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

KEYS = ("A", "B", "C", "D", "S", "A2")
ASKED = {"A": "2025-06-18", "B": "2024-11-05", "C": "2025-03-26", "D": "2025-11-25", "S": "2026-07-28",
         "A2": "2025-06-18"}
SCHEMA_KEYS = ("inputSchema", "outputSchema")


def both(reading: dict) -> tuple:
    return reading.get("digest"), reading.get("extras")


def pattern(readings: dict, pick=both) -> str:
    """Which readings agree: equal letters are equal lists, in the order A B C D S A2."""
    seen: dict = {}
    return "".join(str(seen.setdefault(pick(readings[k]), len(seen))) for k in KEYS)


def classify(readings: dict) -> str:
    if readings["A"]["status"] != "ok":
        return "unread"
    if len(readings) < 6 or any(readings[k]["status"] != "ok" for k in KEYS):
        return "incomplete"
    if len({both(readings[k]) for k in KEYS}) == 1:
        return "same"
    return "every-read" if both(readings["A"]) != both(readings["A2"]) else "by-revision"


def by_name(tools: list) -> dict:
    return {t.get("name"): t for t in tools if isinstance(t, dict)}


def schema_paths(a, b, path: str):
    """Generalised paths at which two schemas differ; property names are folded into '*'."""
    if type(a) is not type(b):
        yield path + " type"
    elif isinstance(a, dict):
        fold = path.endswith(("/properties", "/$defs", "/definitions"))
        for k in sorted(set(a) | set(b)):
            step = path + "/" + ("*" if fold else k)
            if k not in a:
                yield step + " added"
            elif k not in b:
                yield step + " removed"
            elif a[k] != b[k]:
                yield from schema_paths(a[k], b[k], step)
    elif isinstance(a, list):
        if len(a) != len(b):
            yield path + "[] length"
        else:
            for x, y in zip(a, b, strict=True):
                if x != y:
                    yield from schema_paths(x, y, path + "[]")
    else:
        yield path + " changed"


def difference(base: list, other: list) -> set[str]:
    """What a reading shows differently from reading A, as a set of short labels."""
    a, b = by_name(base), by_name(other)
    out: set[str] = set()
    if set(b) - set(a):
        out.add("tools added")
    if set(a) - set(b):
        out.add("tools removed")
    for name in set(a) & set(b):
        for member in set(a[name]) | set(b[name]):
            if a[name].get(member) == b[name].get(member):
                continue
            if member not in a[name]:
                out.add(f"{member} added")
            elif member not in b[name]:
                out.add(f"{member} removed")
            elif member in SCHEMA_KEYS:
                paths = set(schema_paths(a[name][member], b[name][member], member))
                only_dialect = paths == {f"{member}/$schema changed"}
                out.add(f"{member}: $schema value only" if only_dialect else f"{member} changed")
            else:
                out.add(f"{member} changed")
    return out


class _IdSet(set):
    def __contains__(self, row) -> bool:
        return super().__contains__(row["id"])


def load(folder: Path) -> tuple[dict, dict]:
    rows = {}
    with lzma.open(folder / "readings.jsonl.xz", "rt") as stream:
        for line in stream:
            row = json.loads(line)
            rows[row["id"]] = row
    lists = {}
    with lzma.open(folder / "differing.jsonl.xz", "rt") as stream:
        for line in stream:
            row = json.loads(line)
            lists[row["id"]] = row["lists"]
    return rows, lists


def main() -> int:
    here = Path(__file__).parent
    rows, lists = load(here / "run")
    again, _ = load(here / "run" / "confirm")

    out: dict = {"window_utc": [min(r["at"] for r in rows.values()), max(r["at"] for r in rows.values())],
                 "servers": len(rows), "hosts": len({r["host"] for r in rows.values()})}
    classes = {i: classify(r["readings"]) for i, r in rows.items()}
    out["classes"] = dict(Counter(classes.values()).most_common())
    out["unread_by_status"] = dict(Counter(r["readings"]["A"]["status"] for i, r in rows.items()
                                           if classes[i] == "unread").most_common())
    read = [r for i, r in rows.items() if classes[i] != "unread"]
    out["read"] = {"servers": len(read), "hosts": len({r["host"] for r in read})}
    six = [r for i, r in rows.items() if classes[i] in ("same", "every-read", "by-revision")]
    out["all_six_read"] = {"servers": len(six), "hosts": len({r["host"] for r in six})}

    # What the server answers to each asked revision.
    out["negotiated"] = {}
    for key in KEYS:
        got = Counter(r["readings"][key].get("negotiated") or "(none)" for r in read
                      if r["readings"].get(key, {}).get("status") == "ok")
        out["negotiated"][f"{key} asked {ASKED[key]}"] = dict(got.most_common())
    stateless = [r for r in read if r["readings"].get("S", {}).get("status") == "ok"]
    out["stateless"] = {"read": len(stateless),
                        "answer_stateless": sum(1 for r in stateless if r["readings"]["S"]["stateless"]),
                        "hosts_answer_stateless": len({r["host"] for r in stateless if r["readings"]["S"]["stateless"]})}
    echo = Counter()
    for r in six:
        for key in ("B", "C", "D"):
            echo[key, "echoes" if r["readings"][key]["negotiated"] == ASKED[key] else "answers another"] += 1
    out["old_revisions_echoed"] = {f"{k} asked {ASKED[k]}: {what}": n for (k, what), n in sorted(echo.items())}

    # Servers whose list depends on the revision.
    dep = [r for i, r in rows.items() if classes[i] == "by-revision"]
    dep_set = _IdSet(r["id"] for r in dep)
    out["by_revision"] = {"servers": len(dep), "hosts": len({r["host"] for r in dep}),
                          "share_of_all_six_read_pct": round(100 * len(dep) / len(six), 2)}
    out["by_revision"]["patterns_A_B_C_D_S_A2"] = dict(Counter(pattern(r["readings"]) for r in dep).most_common())
    out["by_revision"]["digest_differs"] = sum(1 for r in dep if len({r["readings"][k]["digest"] for k in KEYS}) > 1)
    out["by_revision"]["only_other_members_differ"] = len(dep) - out["by_revision"]["digest_differs"]
    which = Counter()
    for r in dep:
        for key in ("B", "C", "D", "S"):
            if both(r["readings"][key]) != both(r["readings"]["A"]):
                which[key] += 1
    out["by_revision"]["readings_that_differ_from_A"] = {f"{k} asked {ASKED[k]}": which[k] for k in ("B", "C", "D", "S")}
    only_s = [r for r in dep if pattern(r["readings"]) == "000010"]
    out["by_revision"]["only_stateless_reading_differs"] = {
        "servers": len(only_s), "of_them_answer_stateless": sum(1 for r in only_s if r["readings"]["S"]["stateless"])}
    out["by_revision"]["tool_count_differs"] = sum(1 for r in dep if len({r["readings"][k]["count"] for k in KEYS}) > 1)

    out["by_revision"]["share_among_servers_that_gave_the_asked_revision"] = {}
    for key in ("B", "C", "D", "S"):
        gave = [r for r in six if (r["readings"]["S"]["stateless"] if key == "S"
                                   else r["readings"][key]["negotiated"] == ASKED[key])]
        differ = sum(1 for r in gave if r in dep_set and both(r["readings"][key]) != both(r["readings"]["A"]))
        out["by_revision"]["share_among_servers_that_gave_the_asked_revision"][f"{key} asked {ASKED[key]}"] = {
            "gave_it": len(gave), "list_differs_from_A": differ, "pct": round(100 * differ / len(gave), 2)}
    names = []
    for r in sorted(dep, key=lambda r: r["endpoint"]):
        if len({r["readings"][k]["count"] for k in KEYS}) > 1:
            names.append({"endpoint": r["endpoint"], "tools": {k: r["readings"][k]["count"] for k in KEYS}})
    out["by_revision"]["tool_count_differs_servers"] = names

    kinds: dict[str, Counter] = defaultdict(Counter)
    any_kind = Counter()
    table = []
    for r in sorted(dep, key=lambda r: r["endpoint"]):
        per = {}
        union: set[str] = set()
        for key in ("B", "C", "D", "S"):
            if both(r["readings"][key]) == both(r["readings"]["A"]):
                continue
            labels = difference(lists[r["id"]]["A"], lists[r["id"]][key])
            per[key] = sorted(labels)
            union |= labels
            for label in labels:
                kinds[key][label] += 1
        for label in union:
            any_kind[label] += 1
        table.append((r, per))
    out["by_revision"]["what_differs_servers"] = dict(any_kind.most_common())
    out["by_revision"]["what_differs_by_reading"] = {f"{k} asked {ASKED[k]}": dict(kinds[k].most_common())
                                                     for k in ("B", "C", "D", "S")}

    # Second pass: the servers whose readings disagreed, read again.
    again_classes = Counter()
    same_pattern = 0
    for r in dep:
        second = again.get(r["id"])
        cls = classify(second["readings"]) if second else "missing"
        again_classes[cls] += 1
        if cls == "by-revision" and pattern(second["readings"]) == pattern(r["readings"]):
            same_pattern += 1
    out["second_pass"] = {"window_utc": [min(r["at"] for r in again.values()), max(r["at"] for r in again.values())],
                          "by_revision_servers_again": dict(again_classes.most_common()),
                          "same_pattern_again": same_pattern}
    every = [r for i, r in rows.items() if classes[i] == "every-read"]
    out["every_read"] = {"servers": len(every),
                         "again": dict(Counter(classify(again[r["id"]]["readings"]) if r["id"] in again else "missing"
                                               for r in every).most_common())}
    incomplete = [r for i, r in rows.items() if classes[i] == "incomplete"]
    out["incomplete"] = {"servers": len(incomplete),
                         "with_http_429": sum(1 for r in incomplete
                                              if any(v["status"] == "http-429" for v in r["readings"].values())),
                         "ok_readings_disagree": sum(1 for r in incomplete if len(
                             {both(v) for v in r["readings"].values() if v["status"] == "ok"}) > 1)}

    (here / "summary.json").write_text(json.dumps(out, indent=1, ensure_ascii=False) + "\n")
    with (here / "servers.tsv").open("w") as stream:
        stream.write("endpoint\tpattern_A_B_C_D_S_A2\tnegotiated_A_B_C_D_S_A2\ttools_A_B_C_D_S_A2\tdiffers_from_A\n")
        for r, per in table:
            rd = r["readings"]
            stream.write("\t".join([
                r["endpoint"], pattern(rd), " ".join(rd[k]["negotiated"] or "-" for k in KEYS),
                " ".join(str(rd[k]["count"]) for k in KEYS),
                "; ".join(f"{k}: {', '.join(v)}" for k, v in per.items())]) + "\n")
    json.dump(out, sys.stdout, indent=1, ensure_ascii=False)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
