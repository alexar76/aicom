#!/usr/bin/env python3
"""Study 1 export: first and last token counts and tool counts of every long-lived target (first ok reading before
2026-10-15, last ok reading in the last 14 days), remote and package, the three mass hosts flagged; no names.
Writes growth.json. Needs s1_span (growth.sql).

    .venv/bin/python export.py
"""
import json
from pathlib import Path

import psycopg

with psycopg.connect("dbname=histor_research") as c:
    rows = c.execute("""SELECT kind, mass_host, first_tokens, last_tokens, first_tools, last_tools FROM s1_span
                        WHERE first_at < '2026-10-15' AND last_at >= '2026-11-30T14:02:00Z'""").fetchall()
    weekly = c.execute("SELECT wk::text, endpoints, median_tokens, p90_tokens, total_tokens, median_tools FROM s1_weekly ORDER BY wk").fetchall()
out = {"snapshot": "2026-12-14T14:02Z", "rule": "first ok reading before 2026-10-15, last ok reading >= 2026-11-30T14:02Z",
       "columns": ["first_tokens", "last_tokens", "first_tools", "last_tools"],
       "remote": [r[2:] for r in rows if r[0] == "remote" and not r[1]],
       "package": [r[2:] for r in rows if r[0] == "package"],
       "weekly_remote": [[w, n, float(m), float(p), int(t), float(mt)] for w, n, m, p, t, mt in weekly]}
Path(__file__).with_name("growth.json").write_text(json.dumps(out))
print(len(out["remote"]), len(out["package"]))
