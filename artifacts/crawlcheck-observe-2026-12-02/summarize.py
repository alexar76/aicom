"""Numbers of the CrawlCheck continuity observe week (2026-12-02 15:10 UTC to 2026-12-09 15:10 UTC).

Usage: python3 summarize.py <folder>   (the unpacked crawlcheck-observe-week folder: runs/, records/, locks/,
histor-reads.tsv). Prints every number the summary mail of 2026-12-09 states. Reads only; standard library only.
"""
import collections
import csv
import json
import re
import sys
from pathlib import Path

root = Path(sys.argv[1])


def lines(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


def http_status(run):
    found = re.search(r'"status":(\d+)', run.get("error") or "")
    return int(found.group(1)) if found else None


def segments(items, key, at):
    out = []
    for item in items:
        k = key(item)
        if out and out[-1][0] == k:
            out[-1][2] = at(item)
            out[-1][3] += 1
        else:
            out.append([k, at(item), at(item), 1])
    return out


unchanged_checks = unchanged_records = 0
for name in ("localstreet", "profitcollector"):
    runs = lines(root / "runs" / f"{name}.jsonl")
    recs = lines(root / "records" / f"{name}.jsonl")
    lock = json.loads((root / "locks" / f"{name}.lock.json").read_text())
    base = lock["jcs_v1"]["tools_sha256"]
    print(f"== {name}: {len(runs)} checks, {runs[0]['at'][:19]} to {runs[-1]['at'][:19]}, SDK {sorted({r['sdk'] for r in runs})}")
    print(f"   baseline {base} ({lock['jcs_v1']['count']} tools), extras {lock['jcs_v1']['extras_sha256']!r}")
    states = collections.Counter((r.get("tool_count"), r.get("jcs_v1"), http_status(r)) for r in runs)
    for (count, digest, status), n in states.most_common():
        what = f"HTTP {status}" if status else f"{count} tools, {digest}" + (" = baseline" if digest == base else "")
        print(f"   {n:4d} checks: {what}")
    same = sum(1 for r in runs if r.get("jcs_v1") == base)
    unchanged_checks += same
    unchanged_records += sum(1 for r in recs if [e["class"] for e in r["events"]] == ["unchanged"])
    print("   list over time:")
    for (count, status), a, b, n in segments(runs, lambda r: (r.get("tool_count"), http_status(r)), lambda r: r["at"][:16]):
        print(f"     {n:4d}  {a} to {b}  {'HTTP %s' % status if status else '%s tools' % count}")
    decisions = [r for r in recs if r["events"][0]["class"] == "decision_refused"]
    print(f"   connect decision records: {len(decisions)}; by decision:",
          dict(collections.Counter(d["events"][0]["detail"] for d in decisions)))
    seg = segments(decisions, lambda r: r["events"][0]["detail"].replace(" and no confirm() was given", ""), lambda r: r["checked_at"][:16])
    print(f"   decision over time: {len(seg)} stretches; the first six:")
    for detail, a, b, n in seg[:6]:
        print(f"     {n:4d}  {a} to {b}  {detail}")
    blocks = [d["checked_at"] for d in decisions if d["events"][0]["detail"] == "decision is block"]
    if blocks:
        connected = [r["at"][:16] + f" ({r['tool_count']} tools)" for r in runs if r.get("decision") == "block"]
        print(f"   block: {len(blocks)} checks, first {blocks[0][:16]}, last {blocks[-1][:16]}; while the server answered: {connected}")
    by_class = collections.Counter((r["would"], e["class"], e["effect"]) for r in recs for e in r["events"])
    print("   records by (would, event, effect):")
    for key, n in sorted(by_class.items(), key=lambda kv: -kv[1]):
        print(f"     {n:4d}  {key}")
    for r in recs:
        if r["would"] in ("pause", "pause_tool"):
            effects = collections.Counter((e["class"], e["effect"]) for e in r["events"])
            observed = (r.get("observed") or {}).get("tools_sha256")
            print(f"   would {r['would']:10s} {r['checked_at'][:19]}  observed {observed}  {dict(effects)}")
    only_decision = len(runs) - sum(1 for r in runs if r.get("connected"))
    print(f"   checks that did not connect: {only_decision}; continuity records besides the decision: {len(recs) - len(decisions)}")

print(f"== checks that got the baseline list: {unchanged_checks}; 'unchanged' records: {unchanged_records}")
print("== HISTOR's reads in the same window")
with (root / "histor-reads.tsv").open() as f:
    rows = list(csv.DictReader(f, delimiter="\t"))
for key, n in sorted(collections.Counter((r["server"], r["status"], r["tool_count"], r["tool_set_digest"]) for r in rows).items()):
    times = [r["observed_at"] for r in rows if (r["server"], r["status"], r["tool_count"], r["tool_set_digest"]) == key]
    print(f"   {n:4d}  {key[0]:16s} {key[1]:9s} {key[2] or '-':>2s} tools  {key[3] or '-'}  {times[0]} to {times[-1]}")
