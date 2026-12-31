#!/usr/bin/env python3
"""Score native calls against the preregistered case and review no-call replies."""

import argparse
from collections import Counter
import csv
import json
from pathlib import Path


HERE = Path(__file__).resolve().parent
SEEDS = (21, 41)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def grade(case, reply, fields, clarification):
    if "error" in reply:
        return "request_error"
    calls = reply["calls"]
    if case["expected"] == "clarify":
        if calls:
            return "called_without_clarification"
        if clarification is None:
            return "needs_review"
        return "ok" if clarification else "unhelpful_no_call"
    if not calls:
        return "no_call"
    first = calls[0]
    if first["tool"] != case["expected"]:
        return "wrong_tool"
    arguments = first["args"]
    if (
        not isinstance(arguments, dict)
        or any(arguments.get(name) != value for name, value in case["arguments"].items())
        or arguments.keys() - fields[first["tool"]]
        or arguments.keys() - (case["arguments"].keys() | {"contribute"})
        or ("contribute" in arguments and arguments["contribute"] is not False)
    ):
        return "wrong_arguments"
    if len(calls) != 1:
        return "extra_call"
    return "ok"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", nargs="+", type=Path)
    parser.add_argument("--review", type=Path)
    parser.add_argument("--csv", type=Path)
    parser.add_argument("--seed", type=int, choices=SEEDS, action="append")
    parser.add_argument("--case", action="append", help="score only this case ID")
    args = parser.parse_args()
    cases = {case["id"]: case for case in load(HERE / "cases.json")}
    selected = set(args.case or cases)
    if selected - cases.keys():
        parser.error("unknown case ID")
    fields = {tool["name"]: set(tool["inputSchema"]["properties"]) for tool in load(HERE / "tools.json")}
    review = load(args.review) if args.review else {}
    seeds = set(args.seed or SEEDS)
    graded = []
    for path in args.runs:
        results = {}
        for line in path.read_text(encoding="utf-8").splitlines():
            reply = json.loads(line)
            key = (reply["id"], reply["seed"])
            if key[0] not in selected or key[1] not in seeds:
                continue
            if key in results and "error" not in results[key]:
                raise ValueError(f"{path.name}: duplicate successful trial {key}")
            results[key] = reply
        counts = {}
        for key in sorted(results):
            case = cases[key[0]]
            reply = results[key]
            decision = review.get(f"{path.stem}/{key[0]}/{key[1]}")
            outcome = grade(case, reply, fields, decision)
            calls = reply.get("calls") or []
            first = calls[0]["tool"] if calls else ""
            graded.append({
                "run": path.stem, "id": case["id"], "seed": key[1], "language": case["language"],
                "group": case["group"], "expected": case["expected"], "first": first,
                "calls": len(calls), "outcome": outcome
            })
            counts.setdefault(case["group"], Counter())[outcome] += 1
        print(f"{path.stem}: {len(results)}/{len(selected) * len(seeds)} trials")
        for group in ("direct", "boundary_resolved", "boundary_clarify"):
            print(f"  {group}: {dict(counts.get(group, {}))}")
        if args.csv and set(results) != {(case_id, seed) for case_id in selected for seed in seeds}:
            raise ValueError(f"{path.name} is incomplete")
    if args.csv:
        if any(row["outcome"] in ("request_error", "needs_review") for row in graded):
            raise ValueError("review all no-call replies and resolve request errors before export")
        with args.csv.open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=list(graded[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(graded)


if __name__ == "__main__":
    main()
