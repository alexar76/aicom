#!/usr/bin/env python3
"""Study 6: for registry names whose package and remote serve the same tool names but different definitions, which
fields differ, tool by tool (description, inputSchema, outputSchema). One pair per name (the first by package, remote).
Also writes the per-name verdict counts. Output: pairs.json (no server names).

    .venv/bin/python fields.py
"""
import collections
import json
from pathlib import Path

import psycopg

with psycopg.connect("dbname=histor_research") as c:
    pairs = c.execute("""SELECT DISTINCT ON (name) name, verdict, p_set, r_set, p_tools, r_tools, p_tokens, r_tokens
                         FROM s6_p ORDER BY name, CASE verdict WHEN 'identical' THEN 1
                           WHEN 'same names, other text or schemas' THEN 2 WHEN 'remote has more tools' THEN 3
                           WHEN 'package has more tools' THEN 4 WHEN 'overlap, each has tools the other lacks' THEN 5 ELSE 6 END,
                           package, remote""").fetchall()
    bodies = {}
    need = {d for p in pairs if p[1] == "same names, other text or schemas" for d in (p[2], p[3])}
    for d, b in c.execute("SELECT digest, body FROM blobs WHERE kind = 'toolset' AND digest = ANY(%s)", (list(need),)):
        bodies[d] = {t["name"]: t for t in json.loads(b)}
verdicts = collections.Counter(p[1] for p in pairs)
field_tools = collections.Counter()
field_names = collections.Counter()
tools_compared = 0
desc_examples = []
for name, verdict, ps, rs, *_ in pairs:
    if verdict != "same names, other text or schemas":
        continue
    a, b = bodies[ps], bodies[rs]
    seen = set()
    for tool in a:
        tools_compared += 1
        for f in ("description", "inputSchema", "outputSchema"):
            if json.dumps(a[tool].get(f), sort_keys=True) != json.dumps(b[tool].get(f), sort_keys=True):
                field_tools[f] += 1
                seen.add(f)
    for f in seen:
        field_names[f] += 1
out = {"snapshot": "2026-12-14T14:02Z", "names": len(pairs), "verdicts": verdicts.most_common(),
       "same_names_other_text": {"names": verdicts["same names, other text or schemas"], "tools_compared": tools_compared,
                                 "tools_differing_by_field": dict(field_tools), "names_differing_by_field": dict(field_names)}}
Path(__file__).with_name("pairs.json").write_text(json.dumps(out, indent=1))
print(json.dumps(out, indent=1))
