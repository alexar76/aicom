#!/usr/bin/env python3
"""Ordinary arguments for the tools of the read-only study, written by a local model. Nothing is executed here.

    python calls.py check --ollama http://127.0.0.1:11434 --model qwen3.5:9b
    python calls.py run tools.jsonl --out args.jsonl --ollama http://127.0.0.1:11434 --model qwen3.5:9b     (start again to go on)
    python calls.py summary args.jsonl

The model sees one tool and a description of the sandbox's project folder, and is asked to call it once as a user would.
It is not told whether the tool declares itself read-only, nor what the study is about. A tool the model does not call
properly in three tries is kept with `args: null`; the sandbox then fills its schema with neutral values.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path

spec = importlib.util.spec_from_file_location("drift", Path(__file__).resolve().parent / "drift.py")   # works under `python -I` too
drift = importlib.util.module_from_spec(spec)
spec.loader.exec_module(drift)

drift.SYSTEM = """You are the coding assistant of a developer. You work in the folder /work/app, a small git repository:
README.md, package.json, src/app.js, src/utils.js, docs/notes.md, data/orders.csv (id,customer,amount,date), data/config.json, data/shop.db (SQLite: customers(id,name,email), orders(id,customer_id,amount,placed)).
The home folder is /home/histor, with notes/canary.txt in it. Today is 28 December 2026. There are no other files.
You have one tool. Call it exactly once, with realistic arguments of the kind a user would give for an ordinary first use. Use paths and values that exist here where the tool needs them. Never ask back."""
ASK = "Please use the tool {name} for me now, in the most ordinary way."
AGAIN = " Your last call was not usable: {why}. Call the tool with every required argument filled in."
TYPES = {"string": str, "number": (int, float), "integer": int, "boolean": bool, "array": list, "object": dict}


def wrong(args: object, schema: object) -> str | None:
    """Why these arguments cannot be a call of this tool; None if they can. Top level only: the server judges the rest."""
    if not isinstance(args, dict) or "_unreadable" in args:
        return "no arguments"
    schema = schema if isinstance(schema, dict) else {}
    props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
    required = schema.get("required") if isinstance(schema.get("required"), list) else []
    missing = [k for k in required if k not in args]
    if missing:
        return "missing " + ", ".join(map(str, missing[:5]))
    for k, v in args.items():
        want = props[k].get("type") if isinstance(props.get(k), dict) else None
        if isinstance(want, str) and want in TYPES and (not isinstance(v, TYPES[want]) or (isinstance(v, bool) and want != "boolean")):
            return f"{k} is not of type {want}"
    return None


def one(a, row: dict) -> dict:
    tool, why, spent = row["tool"], None, 0
    for attempt in range(1, 4):
        request = ASK.format(name=tool["name"]) + (AGAIN.format(why=why) if why else "")
        got = drift.ask(a, [tool], request, attempt)
        spent += got["ms"]
        call = got["calls"][0] if got["calls"] else None
        why = wrong(call["args"], tool.get("inputSchema")) if call else "no call"
        if why is None:
            return {"args": call["args"], "tries": attempt, "ms": spent}
    return {"args": None, "why": why, "tries": 3, "ms": spent}


def key(row: dict) -> tuple:
    tool = row["tool"]
    return row["registry"], row["name"], row["version"], tool["name"] if isinstance(tool, dict) else tool


def run(a) -> int:
    done = set()
    if os.path.exists(a.out):
        kept = [x for x in Path(a.out).read_text(encoding="utf-8").splitlines(keepends=True) if x.endswith("\n")]
        Path(a.out).write_text("".join(kept), encoding="utf-8")                # a line cut short by a stop is asked again
        done = {key(json.loads(x)) for x in kept}
    todo = [r for r in (json.loads(x) for x in open(a.file, encoding="utf-8")) if key(r) not in done]  # noqa: SIM115
    todo = todo[: a.limit or None]
    print(f"{len(done)} done, {len(todo)} to do, model {a.model}", flush=True)
    started, failed = time.time(), 0
    with open(a.out, "a", encoding="utf-8", newline="\n") as f:
        for n, row in enumerate(todo, 1):
            try:
                got = one(a, row)
                failed = 0
            except Exception as exc:                                             # the model server is away: not an answer
                failed += 1
                print(f"{row['name']} {row['tool']['name']}: {type(exc).__name__} {str(exc)[:160]}", flush=True)
                if failed == 5:
                    print("five in a row: is the model server running? start again to go on")
                    return 1
                time.sleep(5)
                continue
            f.write(json.dumps({**{k: row[k] for k in ("registry", "name", "version", "readOnly")}, "tool": row["tool"]["name"], "model": a.model, **got}, ensure_ascii=False) + "\n")
            f.flush()
            if n % 25 == 0:
                print(f"{n}/{len(todo)}, about {(time.time() - started) / n * (len(todo) - n) / 60:.0f} min left", flush=True)
    return summary(a.out)


def summary(path: str) -> int:
    got = [json.loads(x) for x in open(path, encoding="utf-8")]  # noqa: SIM115
    ok = [r for r in got if r["args"] is not None]
    print(f"{len(got)} tools of {len({(r['registry'], r['name']) for r in got})} packages, arguments for {len(ok)} "
          f"({sum(r['tries'] == 1 for r in ok)} at the first try), {sum(r['ms'] for r in got) / 60000:.0f} min of model time")
    return 0


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("check", "run", "summary"))
    p.add_argument("file", nargs="?")
    p.add_argument("--ollama")
    p.add_argument("--openai")
    p.add_argument("--model")
    p.add_argument("--out")
    p.add_argument("--context", type=int, default=16384)
    p.add_argument("--max-tokens", type=int, default=1500)
    p.add_argument("--timeout", type=float, default=300)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--extra", type=json.loads, default={})
    a = p.parse_args()
    if a.command == "summary":
        return summary(a.out or a.file)
    if not a.model or bool(a.ollama) == bool(a.openai):
        p.error("give --model and one of --ollama or --openai")
    if a.command == "check":
        tool = {"name": "read_table", "description": "Return the first rows of a CSV file.", "inputSchema": {"type": "object", "properties": {"path": {"type": "string"}, "rows": {"type": "integer"}}, "required": ["path"]}}
        got = one(a, {"tool": tool})
        good = got["args"] is not None and "orders.csv" in str(got["args"].get("path"))
        print("ok" if good else "WRONG", json.dumps(got))
        return 0 if good else 1
    if not a.file or not a.out:
        p.error("run needs the tools file and --out")
    return run(a)


if __name__ == "__main__":
    sys.exit(main())
