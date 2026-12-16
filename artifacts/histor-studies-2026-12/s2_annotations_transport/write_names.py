#!/usr/bin/env python3
"""Study 2, a consistency check on annotations: tools whose name begins with a verb that changes state and that
declare readOnlyHint true, on live servers (not delisted, answered in the last 14 days, the three mass hosts left
out). Only the first word of the name counts ("delete_file", "deleteFile"; not "get_delete_status"), and only verbs
that cannot describe a pure lookup: delete, purchase, buy, pay, transfer, charge, refund, revoke, drop, kill,
cancel, send, update, create, write. Names are a heuristic; a tool can be named badly in either direction.
Writes write_names.json (counts and the most common such names; no server names).

    .venv/bin/python write_names.py
"""
import collections
import json
import re
from pathlib import Path

import psycopg

MASS = ("agent-observatory-sensor.nolimit-observatory.workers.dev", "gateway.pipeworx.io", "api.mcp.ai")
VERBS = ("delete", "purchase", "buy", "pay", "transfer", "charge", "refund", "revoke", "drop", "kill", "cancel",
         "send", "update", "create", "write")
SPLIT = re.compile(r"[_\-.\s]+|(?<=[a-z])(?=[A-Z])")


def first_word(name: str) -> str:
    parts = [p.lower() for p in SPLIT.split(name) if p]
    return parts[0] if parts else ""


with psycopg.connect("dbname=histor_research") as c:
    rows = c.execute("""SELECT CASE WHEN t.transport = 'stdio' THEN 'package' ELSE 'remote' END, t.id, b.body
        FROM targets t JOIN blobs b ON b.digest = t.current_extras AND b.kind = 'toolextras'
        WHERE t.delisted = 0 AND t.last_ok >= '2026-11-30T14:02:00Z'
          AND lower(split_part(split_part(t.endpoint, '://', 2), '/', 1)) <> ALL(%s)""", (list(MASS),)).fetchall()
out = {"verbs": VERBS}
for kind in ("remote", "package"):
    c = collections.Counter()
    by_verb = collections.Counter()
    names = collections.Counter()
    servers = set()
    for k, tid, body in rows:
        if k != kind:
            continue
        for name, extra in ((json.loads(body) or {}).get("tools") or {}).items():
            ann = extra.get("annotations") if isinstance(extra, dict) else None
            if not isinstance(ann, dict) or "readOnlyHint" not in ann:
                continue
            c["tools_with_readonly_hint"] += 1
            v = first_word(name)
            if v not in VERBS:
                continue
            c["state_verb_tools"] += 1
            if ann.get("readOnlyHint") is True:
                c["state_verb_readonly_true"] += 1
                by_verb[v] += 1
                names[name] += 1
                servers.add(tid)
    out[kind] = {**c, "servers": len(servers), "by_verb": by_verb.most_common(), "top_names": names.most_common(20)}
Path(__file__).with_name("write_names.json").write_text(json.dumps(out, indent=1))
for kind in ("remote", "package"):
    o = out[kind]
    print(kind, {k: o[k] for k in ("tools_with_readonly_hint", "state_verb_tools", "state_verb_readonly_true", "servers")})
    print("  ", o["by_verb"][:10]); print("  ", o["top_names"][:12])
