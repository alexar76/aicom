#!/usr/bin/env python3
"""Studies 3 (clones) and 4 (tool-name collisions) on the research copy (snapshot 2026-12-14 14:02 UTC).

Population: endpoints and packages that HISTOR saw answer with a tool list in the last 14 days of the window
(last_ok >= 2026-11-30T14:02Z), not delisted, at least one tool. Remote = streamable-http or sse; package =
stdio (npm, PyPI). Tool sets come from `blob_features` (common/blob_features.py).

Three hosts serve 5,594 of the live remote endpoints (one path per registry entry, each list built from one shared
catalogue per host): agent-observatory-sensor.nolimit-observatory.workers.dev, gateway.pipeworx.io, api.mcp.ai. Inside
the population they would weigh as 5,594 independent servers sharing hundreds of tool names, so they are left out and
counted separately (MASS_HOSTS).

Writes summary.json beside this file. No server names in it except where noted as aggregated host suffixes.
"""
import collections
import json
import random
import re
from pathlib import Path

import psycopg

DSN = "dbname=histor_research"
CUTOFF = "2026-11-30T14:02:00Z"
MASS_HOSTS = {"agent-observatory-sensor.nolimit-observatory.workers.dev", "gateway.pipeworx.io", "api.mcp.ai"}
OUT = Path(__file__).with_name("summary.json")


def host_of(endpoint: str) -> str:
    return endpoint.split("://", 1)[-1].split("/", 1)[0].lower()


def suffix(host: str) -> str:
    parts = host.split(":")[0].split(".")
    return ".".join(parts[-2:]) if len(parts) >= 2 else host


def norm(name: str) -> str:
    return re.sub(r"[^a-z0-9]", "", name.lower())


def main():
    with psycopg.connect(DSN) as conn:
        rows = conn.execute(
            """SELECT t.id, t.name, t.endpoint, t.transport, t.current_toolset, f.nameset, f.n_tools, f.names, f.tokens
               FROM targets t JOIN blob_features f ON f.digest = t.current_toolset
               WHERE t.delisted = 0 AND t.last_ok >= %s AND f.n_tools > 0""", (CUTOFF,)).fetchall()
    out = {"snapshot": "2026-12-14T14:02Z", "population_rule": f"not delisted, last_ok >= {CUTOFF}, >= 1 tool",
           "mass_host_endpoints_left_out": dict(collections.Counter(host_of(r[2]) for r in rows if host_of(r[2]) in MASS_HOSTS))}
    rows = [r for r in rows if host_of(r[2]) not in MASS_HOSTS]
    for kind in ("remote", "package"):
        R = [r for r in rows if (r[3] == "stdio") == (kind == "package")]
        by_set = collections.defaultdict(list)
        by_names = collections.defaultdict(list)
        for r in R:
            by_set[r[4]].append(r)
            by_names[r[5]].append(r)
        sizes = sorted((len(v) for v in by_set.values()), reverse=True)
        name_sizes = sorted((len(v) for v in by_names.values()), reverse=True)
        k = {
            "endpoints": len(R),
            "distinct_tool_sets": len(by_set),
            "distinct_name_sets": len(by_names),
            "endpoints_sharing_exact_set": sum(s for s in sizes if s >= 2),
            "endpoints_sharing_name_set": sum(s for s in name_sizes if s >= 2),
            "exact_groups_2plus": sum(1 for s in sizes if s >= 2),
            "exact_groups_10plus": sum(1 for s in sizes if s >= 10),
            "exact_groups_100plus": sum(1 for s in sizes if s >= 100),
            "largest_exact_groups": [],
            "group_size_histogram": collections.Counter(
                "1" if s == 1 else "2-9" if s < 10 else "10-99" if s < 100 else "100+" for s in sizes),
            "endpoints_in_group_size": collections.Counter(),
        }
        for s in sizes:
            k["endpoints_in_group_size"]["1" if s == 1 else "2-9" if s < 10 else "10-99" if s < 100 else "100+"] += s
        for digest, members in sorted(by_set.items(), key=lambda kv: -len(kv[1]))[:15]:
            hosts = collections.Counter(suffix(host_of(m[2])) for m in members)
            prefixes = collections.Counter(m[1].split("/")[0] for m in members)
            k["largest_exact_groups"].append({
                "endpoints": len(members), "tools": members[0][6], "tokens": members[0][8],
                "tool_names_sample": json.loads(members[0][7])[:6] if isinstance(members[0][7], str) else members[0][7][:6],
                "distinct_hosts": len({host_of(m[2]) for m in members}),
                "top_host_suffixes": hosts.most_common(3),
                "top_registry_namespaces": prefixes.most_common(3),
            })
        out[kind] = k

        # Study 4: names across distinct name sets (a cloned server counts once).
        uniq = [(json.loads(v[0][7]) if isinstance(v[0][7], str) else v[0][7]) for v in by_names.values()]
        name_df = collections.Counter(n for names in uniq for n in set(names))
        norm_df = collections.Counter(n for names in uniq for n in {norm(x) for x in names})
        total_tools = sum(len(n) for n in uniq)
        shared_tools = sum(1 for names in uniq for n in names if name_df[n] >= 2)
        rng = random.Random(20261214)
        sets = [set(n) for n in uniq]
        nsets = [{norm(x) for x in n} for n in uniq]
        sim = {}
        for n_servers in (2, 3, 5, 8, 10, 15, 20):
            hit = hit_norm = 0
            trials = 20000
            for _ in range(trials):
                pick = rng.sample(range(len(sets)), n_servers)
                seen, seen_n, clash, clash_n = set(), set(), False, False
                for i in pick:
                    if seen & sets[i]:
                        clash = True
                    if seen_n & nsets[i]:
                        clash_n = True
                    seen |= sets[i]
                    seen_n |= nsets[i]
                hit += clash
                hit_norm += clash_n
            sim[n_servers] = {"exact": round(hit / trials, 4), "normalized": round(hit_norm / trials, 4)}
        out[kind]["names"] = {
            "distinct_servers": len(uniq),
            "tools": total_tools,
            "distinct_names": len(name_df),
            "tools_whose_name_another_server_also_uses": shared_tools,
            "top_names": name_df.most_common(25),
            "top_normalized": norm_df.most_common(15),
            "servers_with_a_name_used_by_100plus_servers": sum(1 for names in uniq if any(name_df[n] >= 100 for n in names)),
            "servers_sharing_at_least_one_name": sum(1 for names in uniq if any(name_df[n] >= 2 for n in names)),
            "names_used_by_2plus_servers": sum(1 for n, c in name_df.items() if c >= 2),
            "single_tool_servers": sum(1 for names in uniq if len(names) == 1),
            "random_pick_clash_probability": sim,
            "simulation": "20,000 random picks of N distinct name sets per N, seed 20261214",
        }
    OUT.write_text(json.dumps(out, indent=1, default=lambda o: dict(o)))
    print(OUT)


if __name__ == "__main__":
    main()
