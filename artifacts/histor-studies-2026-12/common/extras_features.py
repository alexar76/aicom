#!/usr/bin/env python3
"""Per-`toolextras` features for study 2, written into the research copy as `extras_features`.

A toolextras blob holds, per tool, the fields MTL keeps beside the digest (title, annotations, outputSchema,
_meta, ...): {"tools": {"<name>": {...}}}. For each blob: tools listed, tools with any annotation, with each hint
set explicitly (readOnlyHint, destructiveHint, idempotentHint, openWorldHint), with readOnlyHint true, with a
title, with an outputSchema.

    .venv/bin/python extras_features.py
"""
import json
import sys

import psycopg

DSN = "dbname=histor_research"
COLS = ("tools", "annotated", "read_only_set", "read_only_true", "destructive_set", "destructive_true",
        "idempotent_set", "open_world_set", "titled", "output_schema", "meta")


def features(body: str):
    try:
        tools = (json.loads(body) or {}).get("tools") or {}
    except (ValueError, AttributeError):
        return None
    if not isinstance(tools, dict):
        return None
    c = dict.fromkeys(COLS, 0)
    c["tools"] = len(tools)
    for extra in tools.values():
        if not isinstance(extra, dict):
            continue
        ann = extra.get("annotations")
        if isinstance(ann, dict) and ann:
            c["annotated"] += 1
            c["read_only_set"] += "readOnlyHint" in ann
            c["read_only_true"] += ann.get("readOnlyHint") is True
            c["destructive_set"] += "destructiveHint" in ann
            c["destructive_true"] += ann.get("destructiveHint") is True
            c["idempotent_set"] += "idempotentHint" in ann
            c["open_world_set"] += "openWorldHint" in ann
        c["titled"] += bool(extra.get("title"))
        c["output_schema"] += isinstance(extra.get("outputSchema"), dict)
        c["meta"] += isinstance(extra.get("_meta"), dict)
    return c


def main():
    with psycopg.connect(DSN, autocommit=True) as conn:
        conn.execute("DROP TABLE IF EXISTS extras_features")
        conn.execute("CREATE TABLE extras_features (digest TEXT PRIMARY KEY, " + ", ".join(f"{c} INT" for c in COLS) + ")")
        n = 0
        with psycopg.connect(DSN) as rconn, rconn.cursor(name="x") as cur, conn.cursor() as w:
            cur.itersize = 2000
            cur.execute("SELECT digest, body FROM blobs WHERE kind = 'toolextras'")
            with w.copy("COPY extras_features FROM STDIN") as copy:
                for digest, body in cur:
                    f = features(body)
                    if f is not None:
                        copy.write_row((digest, *(f[c] for c in COLS)))
                        n += 1
        print(n, "extras blobs", file=sys.stderr)


if __name__ == "__main__":
    main()
