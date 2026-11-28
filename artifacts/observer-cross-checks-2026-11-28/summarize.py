"""Every number of the observer cross-check article, from the files in this folder.

    python3 summarize.py > results.json

Inputs: recompute/rejudged.json.gz (each compared read with the verdicts the daily run published and the verdict
against HISTOR's full history), recompute/steady.json and recompute/revision_readings.out (the steady disagreements and
HISTOR's readings of those servers under the other protocol revision), reports/ (the published daily reports).
"""
from __future__ import annotations

import collections
import glob
import gzip
import json
import urllib.parse
from pathlib import Path

HERE = Path(__file__).parent
rows = json.load(gzip.open(HERE / "recompute/rejudged.json.gz", "rt"))
out: dict = {"copied_at": "2026-11-28T18:10Z", "rule": "HISTOR's nearest successful read on either side counts as agree; "
             "otherwise a digest HISTOR saw within 24 h is agree_nearby; no successful read within 24 h is "
             "histor_no_digest; anything else is disagree"}


def split(pair: str) -> str:
    return pair.split(" ")[0] if pair else ""


def cause(x: dict) -> str:
    prev, nxt = split(x.get("prev_any", x["prev"])), split(x.get("next_any", x["next"]))
    if x["n_dist"] >= 20:
        return "list differs on every read"
    if not nxt:
        return "no HISTOR read after it yet"
    if prev == nxt:
        return "steady: HISTOR read the same list before and after"
    return "changed between HISTOR's two reads"


for src, label in (("cc-feed", "crawlcheck_feed"), ("cc-list", "crawlcheck_list"), ("mtl", "mcp_transparency_log_2026_11_27")):
    R = [x for x in rows.values() if x["src"] == src]
    full = collections.Counter(x["full"] for x in R)
    both = full["agree"] + full["agree_nearby"] + full["disagree"]
    why = collections.Counter()
    for x in R:
        if x["full"] != "histor_no_digest":
            continue
        w = x["why"]
        if w.startswith("reads failed"):
            sts = set(w.split(": ")[1].split(","))
            w = "robots.txt disallows the endpoint" if sts & {"robots-disallowed", "robots-unreachable"} else "HISTOR's reads failed"
        why[w] += 1
    block = {
        "reads": len(R), "servers": len({x["id"] for x in R}),
        "full_history": dict(full), "both_have_a_digest": both,
        "agree_share_pct": round(100 * full["agree"] / both, 2) if both else None,
        "disagree_servers": len({x["id"] for x in R if x["full"] == "disagree"}),
        "no_histor_digest_why": dict(why),
        "published_last": dict(collections.Counter(x["last"] for x in R)),
        "published_last_to_full": {f"{a} -> {b}": c for (a, b), c in sorted(collections.Counter(
            (x["last"], x["full"]) for x in R).items()) if a != b},
    }
    if src == "cc-feed":
        days = sorted({x["first_day"] for x in R})
        block["days"] = [days[0], days[-1], len(days)]
        block["by_first_day"] = {d: dict(collections.Counter(x["full"] for x in R if x["first_day"] == d)) for d in days}
        dis = [x for x in R if x["full"] == "disagree"]
        block["disagree_causes"] = dict(collections.Counter(cause(x) for x in dis))
        block["disagree_rows"] = sorted(
            ({"server": x["name"], "read_at": x["read_at"][:16] + "Z", "cause": cause(x),
              "histor_digests_within_24h": x["n_dist"]} for x in dis), key=lambda r: (r["cause"], r["server"], r["read_at"]))
        # the steady ones against HISTOR's reading under the other protocol revision (since 2026-11-27)
        steady = json.load(open(HERE / "recompute/steady.json"))
        readings = {}
        seen_sep = False
        for line in open(HERE / "recompute/revision_readings.out"):
            line = line.strip()
            if line == "---":
                seen_sep = True
                continue
            if seen_sep and "|" in line:
                p = line.split("|")
                readings[p[0]] = {"beside": p[1], "protocol": p[2], "toolset": p[3]}
        kinds = collections.Counter()
        detail = []
        for key, name in steady.items():
            tid, theirs = key.split(" ")
            r = readings.get(tid)
            if r and r["toolset"] == theirs:
                kind = "their digest is HISTOR's reading under the other revision"
            elif r and r["toolset"] != r["beside"]:
                kind = "the server answers the two revisions differently; that day's lists are not kept"
            else:
                kind = "open"
            kinds[kind] += 1
            detail.append({"server": name, "kind": kind})
        block["steady_explained"] = dict(kinds)
        block["steady_rows"] = sorted(detail, key=lambda r: (r["kind"], r["server"]))
        block["steady_open_servers"] = len({d["server"] for d in detail if d["kind"] == "open"})
    out[label] = block

# ---- the reports as published
mtl = {}
for f in sorted(glob.glob(str(HERE / "reports/mtl-*.json"))):
    d = json.load(open(f))
    dis = [r for r in d["rows"] if r["verdict"] == "disagree"]
    hosts = collections.Counter((urllib.parse.urlsplit(r["endpoint"]).hostname or "") for r in dis)
    mtl[d["generated_at"]] = {"rows": d["rows_in"], "counts": d["counts"], "part": d["sample"]["part"] + 1,
                              "parts": d["sample"]["parts"], "rows_in_source": d["sample"]["rows_in_source"],
                              "disagree_on_gateway_pipeworx_io": hosts.get("gateway.pipeworx.io", 0)}
out["mcp_transparency_log_runs"] = mtl
hf = {}
for f in sorted(glob.glob(str(HERE / "reports/heldfast/*/state.report.json"))):
    d = json.load(open(f))
    hf[d["generated_at"]] = {"rows": d["rows_in"], "counts": d["counts"], "part": d["sample"]["part"] + 1,
                             "parts": d["sample"]["parts"], "rows_in_source": d["sample"]["rows_in_source"]}
out["heldfast_runs"] = hf
fw, rv = collections.Counter(), collections.Counter()
tot = collections.Counter()
unseen_hosts = collections.Counter()
days = []
for f in sorted(glob.glob(str(HERE / "reports/scraperwatch/20*/results.json"))):
    d = json.load(open(f))
    days.append(d["days"][-1])
    fw.update(d["forward"]["verdicts"])
    rv.update(d["reverse"].get("why", {}))
    tot.update({"records": d["forward"]["records"], "items": d["forward"]["items"], "items_seen": d["forward"]["itemsSeenByHistor"],
                "histor_endpoint_days": d["reverse"]["endpointDaysWithHistorChange"], "in_their_log": d["reverse"]["alsoInPeerLog"],
                "likely_misses_on_their_side": len(d["reverse"]["likelyMisses"])})
    for r in d["forward"]["rows"]:
        if r["verdict"] == "not seen as a change in HISTOR":
            unseen_hosts[urllib.parse.urlsplit(r["endpoint"]).hostname or ""] += 1
out["scraperwatch"] = {"days": [days[0], days[-1], len(days)], **tot, "their_log_against_histor": dict(fw),
                       "histor_against_their_panel_not_in_their_log": dict(rv),
                       "not_seen_on_gateway_pipeworx_io": unseen_hosts.get("gateway.pipeworx.io", 0),
                       "not_seen_total": sum(unseen_hosts.values())}
print(json.dumps(out, indent=1, ensure_ascii=False))
