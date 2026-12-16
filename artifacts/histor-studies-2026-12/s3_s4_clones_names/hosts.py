#!/usr/bin/env python3
"""Study 3, per-host view: live remote endpoints per host, and the anatomy of the hosts that serve over 1,000
endpoints each (shared core of tool names = names on at least 90% of the host's endpoints). Writes hosts.json.

    .venv/bin/python hosts.py
"""
import collections
import json
from pathlib import Path

import psycopg

CUTOFF = "2026-11-30T14:02:00Z"
HOST = "lower(split_part(split_part(t.endpoint, '://', 2), '/', 1))"
with psycopg.connect("dbname=histor_research") as c:
    live = c.execute(f"""SELECT {HOST}, t.name, f.names, f.tokens, t.current_toolset FROM targets t
                         JOIN blob_features f ON f.digest = t.current_toolset
                         WHERE t.transport <> 'stdio' AND t.delisted = 0 AND t.last_ok >= %s""", (CUTOFF,)).fetchall()
    registered = c.execute(f"""SELECT {HOST}, count(*) FROM targets t WHERE t.transport <> 'stdio' AND t.delisted = 0
                               GROUP BY 1 ORDER BY 2 DESC""").fetchall()
per_host = collections.Counter(r[0] for r in live)
buckets = collections.OrderedDict((b, {"hosts": 0, "endpoints": 0}) for b in ("1", "2-9", "10-99", "100-999", "1000+"))
for h, n in per_host.items():
    b = "1" if n == 1 else "2-9" if n < 10 else "10-99" if n < 100 else "100-999" if n < 1000 else "1000+"
    buckets[b]["hosts"] += 1
    buckets[b]["endpoints"] += n
mass = {}
for h, n in per_host.items():
    if n < 1000:
        continue
    rows = [r for r in live if r[0] == h]
    df = collections.Counter(x for r in rows for x in set(r[2]))
    core = sorted(k for k, c in df.items() if c >= 0.9 * len(rows))
    tools = sorted(len(r[2]) for r in rows)
    toks = sorted(r[3] for r in rows)
    mass[h] = {"live_endpoints": n, "registry_namespaces": len({r[1].split('/')[0] for r in rows}),
               "distinct_tool_sets": len({r[4] for r in rows}), "core_names": core,
               "median_tools": tools[len(tools) // 2], "median_tokens": toks[len(toks) // 2], "sum_tokens": sum(toks)}
reg_total = sum(n for _, n in registered)
out = {"snapshot": "2026-12-14T14:02Z", "live_rule": f"remote, not delisted, last_ok >= {CUTOFF}",
       "live_endpoints": len(live), "live_hosts": len(per_host), "buckets": buckets, "mass_hosts": mass,
       "registered_listed_remote": reg_total,
       "registered_hosts_over_900": [[h, n] for h, n in registered if n >= 900]}
Path(__file__).with_name("hosts.json").write_text(json.dumps(out, indent=1))
print(json.dumps({k: v for k, v in out.items() if k != "mass_hosts"}, indent=1))
for h, m in mass.items():
    print(h, {k: v for k, v in m.items() if k != "core_names"}, len(m["core_names"]))
