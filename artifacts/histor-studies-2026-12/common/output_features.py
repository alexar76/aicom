#!/usr/bin/env python3
"""Per-tool-set count of tools that send an outputSchema (MTL keeps outputSchema inside the tool-set entries when a
server sends it). Written as `output_features(digest, n_output)` for every toolset blob whose text mentions
"outputSchema"; every other tool set has none.

    .venv/bin/python output_features.py
"""
import json
import sys

import psycopg

DSN = "dbname=histor_research"
with psycopg.connect(DSN, autocommit=True) as conn:
    conn.execute("DROP TABLE IF EXISTS output_features")
    conn.execute("CREATE TABLE output_features (digest TEXT PRIMARY KEY, n_output INT)")
    n = 0
    with psycopg.connect(DSN) as r, r.cursor(name="o") as cur, conn.cursor() as w, w.copy("COPY output_features FROM STDIN") as copy:
        cur.itersize = 500
        cur.execute("""SELECT digest, body FROM blobs WHERE kind = 'toolset' AND body LIKE '%"outputSchema"%'""")
        for digest, body in cur:
            tools = json.loads(body)
            copy.write_row((digest, sum(1 for t in tools if isinstance(t, dict) and isinstance(t.get("outputSchema"), dict))))
            n += 1
    print(n, "tool sets mention outputSchema", file=sys.stderr)
