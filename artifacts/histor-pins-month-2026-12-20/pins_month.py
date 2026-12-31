"""What a month did to pinned MCP tool lists: 20 November to 20 December 2026, remote servers.

    python3 -I pins_month.py EXPORT.gz histor-baseline.jsonl.gz OUTDIR

EXPORT.gz is export.sql's output from the frozen first HISTOR log. A server is counted when HISTOR had read it before
the start, still read it in the last three days, and today's published baseline holds it (so nothing an operator asked
to leave out is named here). Hosts with more than 1,000 endpoints are left out, as on /mcp-statistics.
The FIRST change after the start is the one a pin made at the start would have tripped on.
"""
import collections as C
import csv
import gzip
import json
import re
import statistics
import sys
from datetime import datetime, timedelta
from pathlib import Path

START, END = datetime(2026, 11, 20, 16, 30), datetime(2026, 12, 20, 16, 30)
NUM = re.compile(r"\d[\d,.:/%\-TZ]*")
KINDS = ["a tool was removed or renamed", "tools were added", "an input schema changed", "an output schema changed, no input schema",
         "only descriptions changed", "only a number in a description changed"]


def only_numbers(diff):
    """The description diff [["=",…],["-",…],["+",…]] reads the same once numbers are masked."""
    if not isinstance(diff, list) or not all(isinstance(x, list) and len(x) == 2 and x[0] in ("=", "-", "+") for x in diff):
        return False
    a, b = ("".join(t for s, t in diff if s in keep) for keep in ("=-", "=+"))
    norm = [re.sub(r"\s+", " ", NUM.sub("#", t)) for t in (a, b)]
    return norm[0] == norm[1] and "#" in norm[0] and re.findall(r"\d+", a) != re.findall(r"\d+", b)


def kind(s):
    if s.get("removed"):
        return KINDS[0]
    if s.get("added"):
        return KINDS[1]
    mod = s.get("modified") or []
    fields = {f for m in mod for f in (m.get("fields") or {})}
    if "inputSchema" in fields:
        return KINDS[2]
    if "outputSchema" in fields:
        return KINDS[3]
    if mod and all(isinstance(m["fields"], dict) and only_numbers(m["fields"].get("description")) for m in mod):
        return KINDS[5]
    return KINDS[4]


def main(export, baseline, out):
    base = {json.loads(row)["endpoint"] for n, row in enumerate(gzip.open(baseline, "rt", encoding="utf8")) if n}
    targets, big, first, section = {}, set(), {}, None
    for line in gzip.open(export, "rt", encoding="utf8", newline="\n"):
        line = line.rstrip("\n")
        if line in ("T", "H", "C", "S"):
            section = line
        elif section == "T":
            i, what, host, endpoint, now = line.split("|", 4)
            if what == "remote":
                targets[i] = (host, endpoint, now)
        elif section == "H":
            big.add(line.rsplit("|", 1)[0])
        elif section == "C":
            i = line.split("|", 1)[0]
            if i in targets:
                _, pinned, at, _pkg, version, summary = line.split("|", 5)
                first[i] = (pinned, at, version, json.loads(summary[summary.index('{"'):]) if not summary.startswith("{") else json.loads(summary))
    kept = {i: t for i, t in targets.items() if t[0] not in big and t[1] in base}
    rows, kinds, same_version, back, hosts = [], C.Counter(), 0, 0, C.defaultdict(list)
    for i, (host, endpoint, now) in kept.items():
        hosts[host].append(i in first)
        if i not in first:
            continue
        pinned, at, version, summary = first[i]
        what = kind(summary)
        kinds[what] += 1
        a, _, b = version.partition(">")
        same_version += a == b
        back += pinned == now
        rows.append((endpoint, at, what, "no" if a == b else "yes", "yes" if pinned == now else "no"))
    n = len(kept)
    when = sorted(datetime.fromisoformat(r[1].rstrip("Z").split(".")[0]) for r in rows)
    curve = [round(100 * (1 - sum(w < START + timedelta(days=d) for w in when) / n), 1) for d in range(31)]
    result = {"from": START.isoformat() + "Z", "until": END.isoformat() + "Z", "servers": n, "hosts": len(hosts),
              "hostsLeftOut": sorted(big), "changed": len(rows), "changedShare": round(100 * len(rows) / n, 1),
              "meanShareWithEachHostOnce": round(100 * statistics.mean(sum(v) / len(v) for v in hosts.values()), 1),
              "serverVersionDidNotMove": same_version, "backToThePinnedSet": back,
              "firstChange": {k: kinds[k] for k in KINDS}, "stillMatchingByDay": curve}
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    (out / "summary.json").write_text(json.dumps(result, indent=1) + "\n")
    with (out / "first-changes.csv").open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["endpoint", "first_change_at", "what_changed", "server_version_moved", "same_as_pinned_on_20_december"])
        w.writerows(sorted(rows))
    print(json.dumps(result, indent=1))


main(*sys.argv[1:])
