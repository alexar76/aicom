#!/usr/bin/env python3
"""Per-tool-set features for the December studies, written back into the research copy as `blob_features`.

For every `toolset` blob: tool count, tokens as a client sends the list (name, description, input schema as compact
JSON; o200k_base, tiktoken 0.12, the same count as docs/tool-list-cost.md), bytes, the sorted tool names and a
digest of that name set (two lists with the same names but other descriptions or schemas share `nameset`).

    .venv/bin/python blob_features.py            # reads/writes database histor_research
"""
import hashlib
import json
import multiprocessing as mp
import sys

import psycopg
import tiktoken

DSN = "dbname=histor_research"
_enc = None


def _tokens(obj) -> int:
    return len(_enc.encode(json.dumps(obj, ensure_ascii=False, separators=(",", ":")), disallowed_special=()))


def _init():
    global _enc
    _enc = tiktoken.get_encoding("o200k_base")


def features(row):
    digest, body = row
    try:
        tools = json.loads(body)
    except ValueError:
        return digest, None, None, len(body), None, None
    if not isinstance(tools, list):
        return digest, None, None, len(body), None, None
    sent = [{"name": t.get("name"), "description": t.get("description") or "",
             "input_schema": t.get("inputSchema") or {"type": "object"}} for t in tools if isinstance(t, dict)]
    names = sorted({str(t.get("name")) for t in tools if isinstance(t, dict)})
    nameset = "sha256-" + hashlib.sha256("\n".join(names).encode()).hexdigest()
    return digest, len(tools), _tokens(sent), len(body.encode()), json.dumps(names, ensure_ascii=False), nameset


def rows():
    with psycopg.connect(DSN) as conn, conn.cursor(name="blobs") as cur:
        cur.itersize = 500
        cur.execute("SELECT digest, body FROM blobs WHERE kind = 'toolset'")
        yield from cur


def main():
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS blob_features")
        conn.execute("CREATE TABLE blob_features (digest TEXT PRIMARY KEY, n_tools INT, tokens BIGINT, bytes BIGINT, "
                     "names JSONB, nameset TEXT)")
        n = 0
        with mp.Pool(8, initializer=_init) as pool, conn.cursor() as cur:
            with cur.copy("COPY blob_features FROM STDIN") as copy:
                for rec in pool.imap_unordered(features, rows(), chunksize=64):
                    copy.write_row(rec)
                    n += 1
                    if n % 50000 == 0:
                        print(n, file=sys.stderr, flush=True)
        conn.execute("CREATE INDEX blob_features_nameset ON blob_features(nameset)")
        print(n, "tool sets", file=sys.stderr)


if __name__ == "__main__":
    main()
