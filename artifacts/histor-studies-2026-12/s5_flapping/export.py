#!/usr/bin/env python3
"""Study 5 exports for the figures: the reading-by-reading list sequence of one alternating endpoint (lists renamed
A, B, C... by first appearance; no digests), the undo delays (hours between A->B and the following B->A), and the
return kinds. Writes flapping.json.

    .venv/bin/python export.py
"""
import json
from pathlib import Path

import psycopg

EXAMPLE = "beb1f4a18d07ec44"  # an endpoint whose extra tools appear and disappear (131 returns)
with psycopg.connect("dbname=histor_research") as c:
    seq = c.execute("""SELECT observed_at, toolset, tool_count FROM observations WHERE target_id = %s AND status = 'ok'
                       AND toolset IS NOT NULL ORDER BY observed_at, id""", (EXAMPLE,)).fetchall()
    undo = [float(h) for (h,) in c.execute("""
        SELECT extract(epoch FROM (b.observed_at::timestamptz - a.observed_at::timestamptz)) / 3600
        FROM s5_x a JOIN s5_x b ON b.target_id = a.target_id AND b.n = a.n + 1 WHERE b.to_toolset = a.from_toolset""")]
    kinds = c.execute("""
        SELECT CASE WHEN (c.summary::jsonb->'added') <> '[]'::jsonb OR (c.summary::jsonb->'removed') <> '[]'::jsonb
                    THEN 'tools added or removed'
                    ELSE 'same tools, ' || coalesce((SELECT string_agg(DISTINCT f, '+' ORDER BY f)
                         FROM jsonb_array_elements(c.summary::jsonb->'modified') m, jsonb_object_keys(m->'fields') f), 'no field') END,
               count(*), count(DISTINCT x.target_id)
        FROM s5_x x JOIN changes c ON c.id = x.id WHERE x.returns GROUP BY 1 ORDER BY 2 DESC""").fetchall()
letters = {}
example = []
for at, ts, n in seq:
    letters.setdefault(ts, chr(ord("A") + len(letters)))
    example.append([at, letters[ts], n])
out = {"snapshot": "2026-12-14T14:02Z", "example_readings": example, "undo_hours": sorted(undo),
       "return_kinds": [[k, n, e] for k, n, e in kinds]}
Path(__file__).with_name("flapping.json").write_text(json.dumps(out))
print(len(example), "readings", len(set(r[1] for r in example)), "lists;", len(undo), "undo pairs")
