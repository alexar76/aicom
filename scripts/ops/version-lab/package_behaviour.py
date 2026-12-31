#!/usr/bin/env python3
"""Reduce a Version Lab archive to comparison flags without exporting trace contents.

Run with the repo's HISTOR environment and PYTHONPATH=histor. The manifest fixes
pair order and observation identities. The output CSV uses the same denominator
for both views of each trace phase and separates three MCP response fields.
"""

import argparse
import csv
import json
import lzma
import posixpath
import re
from pathlib import Path

from histor.subject import tool_set_digest


PHASES = ("installScripts", "startup", "calls")
PROTOCOL_FIELDS = ("protocolVersion", "entry", "instructions")
OBSERVED_LISTS = ("exec", "network", "decoys", "writes", "lookups")
RUN_TAG = re.compile(r"(canary-|histor-envkey-|histor-decoy-)[0-9a-f]{12}(?![0-9a-f])")


def trace_signals(section, *, activity):
    signals = set()
    for kind in OBSERVED_LISTS:
        for event in section.get(kind, []):
            value = RUN_TAG.sub(r"\1<run>", event)
            if kind == "exec" and activity:
                value = value.split(maxsplit=1)[0]
            if kind == "network" and activity and value.startswith("unix:"):
                path = value.removeprefix("unix:")
                if path.startswith("/") and path.endswith(".sock"):
                    value = f"unix:{posixpath.dirname(path)}/<socket>.sock"
            if kind == "lookups":
                value = value.lower().rstrip(".")
            signals.add((kind, value))
    for request in section.get("requests", []):
        destination = RUN_TAG.sub(r"\1<run>", request["destination"])
        if activity:
            destination = re.split(r"[/#?]", destination, maxsplit=1)[0].lower().rstrip(".")
        signals.add(("request", request["protocol"], destination,
                     bool(request.get("decoyTransmitted")), bool(request.get("envKeySent"))))
    return signals


def classify(old1, old2, new):
    old_noise = bool(old1 ^ old2)
    new_candidate = bool(new - (old1 | old2) or (old1 & old2) - new)
    if new_candidate:
        return "both" if old_noise else "new_candidate_only"
    return "old_noise_only" if old_noise else "quiet"


def tool_objects(tools):
    # Keep every tool field and ignore list order, retaining duplicates.
    return tuple(sorted(json.dumps(tool, sort_keys=True, separators=(",", ":")) for tool in tools))


def observations(archive, manifest):
    pairs = [json.loads(line) for line in manifest.read_text().splitlines()]
    plan = [((pair["registry"], pair["name"]), pair["old"], pair["new"]) for pair in pairs]
    expected = {(registry, name, version, take) for (registry, name), old, new in plan
                for version, take in ((old, 1), (old, 2), (new, 1))}
    if len(expected) != 3 * len(plan):
        raise ValueError("manifest repeats an observation")
    results = {}
    with lzma.open(archive, "rt") as stream:
        for row in map(json.loads, stream):
            key = row["registry"], row["name"], row["version"], row["take"]
            if key not in expected or key in results:
                raise ValueError("unexpected or repeated observation")
            report = row["report"]
            if (report["registry"], report["name"]) != key[:2]:
                raise ValueError("observer returned the wrong package")
            if report["status"] != "not-found" and report.get("version") != key[2]:
                raise ValueError("observer returned the wrong package version")
            results[key] = row
    if results.keys() != expected:
        raise ValueError("archive is missing observations")
    for package, old, new in plan:
        rows = [results[(*package, version, take)] for version, take in ((old, 1), (old, 2), (new, 1))]
        if len({row["worker"] for row in rows}) != 1:
            raise ValueError("pair ran on multiple workers")
        reports = [row["report"] for row in rows]
        if not all(report["status"] == "ok" and report.get("image") for report in reports):
            continue
        if len({(report["image"], report["observer"], report["behaviour"]["observer"]) for report in reports}) != 1:
            continue
        if not reports[0].get("integrity") or reports[0]["integrity"] != reports[1].get("integrity"):
            continue
        if len({tool_set_digest(report["tools"])[0] for report in reports}) != 1:
            continue
        yield (*package, old, new), reports


def comparisons(archive, manifest):
    for identity, reports in observations(archive, manifest):
        same_objects = int(len({tool_objects(report["tools"]) for report in reports}) == 1)
        for field in PROTOCOL_FIELDS:
            if all(field in report for report in reports):
                outcome = classify(*({r[field]} for r in reports))
                yield (*identity, "response", field, "observed", same_objects, outcome)
        for phase in PHASES:
            sections = [r["behaviour"][phase] for r in reports]
            if not all(section.get("complete") is True for section in sections):
                continue
            if phase == "calls" and not reports[0]["tools"]:
                continue
            if phase == "installScripts" and all(s.get("status") == "not-applicable" for s in sections):
                continue
            for scope in ("detailed", "activity"):
                outcome = classify(*(trace_signals(s, activity=scope == "activity") for s in sections))
                yield (*identity, "trace", phase, scope, same_objects, outcome)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("archive", type=Path)
    cli.add_argument("manifest", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    with args.output.open("w", newline="", encoding="utf-8") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(("registry", "package", "old_version", "new_version", "group", "measurement", "scope",
                         "same_tool_objects", "result"))
        writer.writerows(comparisons(args.archive, args.manifest))


if __name__ == "__main__":
    main()
