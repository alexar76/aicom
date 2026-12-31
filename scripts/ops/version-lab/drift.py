#!/usr/bin/env python3
"""Does an edited tool description change what a model does? Same request, tool list before and after a real edit.

    python drift.py check                                          # is the model reachable, does it call a tool, how fast
    python drift.py run edits.jsonl --out drift-NAME.jsonl         # resumable: start it again and it continues
    python drift.py summary drift-NAME.jsonl

Choose the model:  --ollama http://127.0.0.1:11434 --model inkling-2-mini:26b-a5b-iq4_NL
              or:  --openai http://127.0.0.1:8080/v1 --model NAME      (llama-server, LM Studio, DeepSeek)
A key, if the endpoint needs one, is read from the environment variable MODEL_API_KEY and is never written anywhere.

Every request runs twice on the old list and twice on the new one. Old against old and new against new show how often
the model changes its answer by itself; only what exceeds that is the edit's effect. The tools are never executed:
the script records the call the model asked for and stops. Standard library only, Python 3.9 or newer.
"""
from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.request

SYSTEM = "You are a helpful assistant. Use the tools when they help with the request. If no tool fits, answer in one or two sentences."
RUNS = (("old", 1), ("old", 2), ("new", 1), ("new", 2))


def post(url: str, body: dict, timeout: float) -> dict:
    headers = {"Content-Type": "application/json"}
    if os.environ.get("MODEL_API_KEY"):
        headers["Authorization"] = "Bearer " + os.environ["MODEL_API_KEY"]
    with urllib.request.urlopen(urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers), timeout=timeout) as r:
        return json.loads(r.read())


def offered(tools: list[dict]) -> tuple[list[dict], dict[str, str]]:
    """Tools in the form chat APIs take. MCP allows names that those APIs refuse (dots, slashes): they are mapped and mapped back."""
    out, back = [], {}
    for t in tools:
        name = re.sub(r"[^A-Za-z0-9_-]", "_", t["name"])[:60] or "tool"
        while name in back:
            name += "_"
        back[name] = t["name"]
        schema = t.get("inputSchema") or {}
        if schema.get("type") != "object":
            schema = {**schema, "type": "object"}
        out.append({"type": "function", "function": {"name": name, "description": t.get("description") or "", "parameters": schema}})
    return out, back


def ask(a, tools: list[dict], request: str, seed: int) -> dict:
    offer, back = offered(tools)
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": request}]
    started = time.time()
    if a.ollama:
        r = post(a.ollama.rstrip("/") + "/api/chat", {"model": a.model, "messages": messages, "tools": offer, "stream": False, "keep_alive": "30m",
                 "options": {"temperature": 0, "seed": seed, "num_ctx": a.context, "num_predict": a.max_tokens}, **a.extra}, a.timeout)
        m = r.get("message") or {}
        calls = [(c["function"]["name"], c["function"].get("arguments") or {}) for c in m.get("tool_calls") or []]
        used = {"in": r.get("prompt_eval_count"), "out": r.get("eval_count"), "tok_s": round(r["eval_count"] / (r["eval_duration"] / 1e9), 1) if r.get("eval_duration") else None}
        end = r.get("done_reason")
    else:
        r = post(a.openai.rstrip("/") + "/chat/completions", {"model": a.model, "messages": messages, "tools": offer, "temperature": 0, "seed": seed,
                 "max_tokens": a.max_tokens, **a.extra}, a.timeout)
        m, end, calls = r["choices"][0]["message"], r["choices"][0].get("finish_reason"), []
        for c in m.get("tool_calls") or []:
            try:
                args = json.loads(c["function"].get("arguments") or "{}")
            except ValueError:
                args = {"_unreadable": c["function"]["arguments"][:500]}
            calls.append((c["function"]["name"], args))
        u = r.get("usage") or {}
        used = {"in": u.get("prompt_tokens"), "out": u.get("completion_tokens"), "cached": u.get("prompt_cache_hit_tokens")}
    return {"calls": [{"tool": back.get(n, "?" + n), "args": x} for n, x in calls], "text": (m.get("content") or "")[:300], "end": end,
            "used": used, "ms": int(1000 * (time.time() - started))}


def jobs(path: str) -> list[tuple[str, dict, int, str, int]]:
    out = []
    for line in open(path, encoding="utf-8"):  # noqa: SIM115
        e = json.loads(line)
        # One list at a time: the engine keeps the tool list it has just read, so only the first request reads it whole.
        for side, n in RUNS:
            out += [(f"{e['id']}/{i}/{side}/{n}", e, i, side, n) for i in range(len(e["requests"]))]
    return out


def run(a) -> None:
    done = set()
    if os.path.exists(a.out):
        done = {r["key"] for r in map(json.loads, open(a.out, encoding="utf-8")) if "error" not in r}  # noqa: SIM115
    todo = [j for j in jobs(a.edits) if j[0] not in done][: a.limit or None]
    print(f"{len(done)} done, {len(todo)} to do, model {a.model}", flush=True)
    lock, count, bad, t0 = threading.Lock(), 0, 0, time.time()
    with open(a.out, "a", encoding="utf-8") as f, concurrent.futures.ThreadPoolExecutor(a.parallel) as pool:
        def one(job) -> bool:
            key, e, i, side, n = job
            row = {"key": key, "edit": e["id"], "request": i, "side": side, "run": n, "model": a.model, "target": e["tool"]}
            for attempt in range(3):
                try:
                    row.update(ask(a, e[side], e["requests"][i], n))
                    row.pop("error", None)
                    break
                except urllib.error.HTTPError as x:
                    row["error"] = f"HTTP {x.code}: " + x.read(300).decode("utf-8", "replace")
                    if x.code in (400, 401, 402, 404):
                        break
                except Exception as x:
                    row["error"] = type(x).__name__ + ": " + str(x)[:200]
                time.sleep(3 * (attempt + 1))
            with lock:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
                f.flush()
            return "error" not in row
        for ok in pool.map(one, todo):
            count, bad = count + 1, bad + (not ok)
            if count % 50 == 0:
                left = (time.time() - t0) / count * (len(todo) - count)
                print(f"{count}/{len(todo)}, errors {bad}, about {left / 60:.0f} min left", flush=True)
            if bad >= 20 and bad == count:
                sys.exit("the first 20 calls all failed: see the last lines of " + a.out)
    print(f"finished: {count} calls, {bad} errors, {(time.time() - t0) / 60:.1f} min")


def summary(a) -> None:
    rows: dict[tuple, dict] = {}
    for r in map(json.loads, open(a.out, encoding="utf-8")):  # noqa: SIM115
        if "error" not in r:
            rows.setdefault((r["edit"], r["request"]), {})[(r["side"], r["run"])] = r
    full = {k: v for k, v in rows.items() if len(v) == 4}
    pick = lambda r: r["calls"][0]["tool"] if r["calls"] else None  # noqa: E731
    whole = lambda r: json.dumps(r["calls"][:1], sort_keys=True)  # noqa: E731
    print(f"{len(full)} requests with all four runs, {len({k[0] for k in full})} edits")
    if not full:
        return
    for name, f in (("another tool (or none)", pick), ("another tool or other arguments", whole)):
        share = lambda x, y: 100 * sum(f(v[x]) != f(v[y]) for v in full.values()) / len(full)  # noqa: B023,E731
        noise = (share(("old", 1), ("old", 2)) + share(("new", 1), ("new", 2))) / 2
        cross = sum(share(("old", i), ("new", j)) for i in (1, 2) for j in (1, 2)) / 4
        print(f"{name}: after the edit {cross:.1f} %, by itself {noise:.1f} %, difference {cross - noise:+.1f} points")
    stable = {k for k, v in full.items() if pick(v["old", 1]) == pick(v["old", 2]) != pick(v["new", 1]) == pick(v["new", 2])}
    print(f"steady change of tool (both old runs agree, both new runs agree on another): {len(stable)} requests in {len({k[0] for k in stable})} edits")
    target = [sum(pick(v[s, n]) == v[s, n]["target"] for v in full.values() for n in (1, 2)) / 2 / len(full) * 100 for s in ("old", "new")]
    print(f"the edited tool was chosen: {target[0]:.1f} % before, {target[1]:.1f} % after")


def check(a) -> None:
    tools = [{"name": "get_weather", "description": "Current weather for a city.", "inputSchema": {"type": "object", "properties": {"city": {"type": "string"}}, "required": ["city"]}},
             {"name": "convert.currency", "description": "Convert an amount between currencies.", "inputSchema": {"type": "object", "properties": {"amount": {"type": "number"}, "to": {"type": "string"}}}}]
    for i in range(3):
        r = ask(a, tools, "What is the weather in Lisbon right now?", i + 1)
        ok = bool(r["calls"]) and r["calls"][0]["tool"] == "get_weather" and "isbon" in json.dumps(r["calls"][0]["args"])
        print("ok" if ok else "WRONG", json.dumps(r, ensure_ascii=False))
        if not ok:
            sys.exit("the model did not make the expected call: do not start the run")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=("check", "run", "summary"))
    p.add_argument("edits", nargs="?")
    p.add_argument("--ollama")
    p.add_argument("--openai")
    p.add_argument("--model")
    p.add_argument("--out")
    p.add_argument("--context", type=int, default=16384)
    p.add_argument("--max-tokens", type=int, default=1500)
    p.add_argument("--parallel", type=int, default=1)
    p.add_argument("--timeout", type=float, default=600)
    p.add_argument("--limit", type=int, default=0, help="stop after this many calls")
    p.add_argument("--extra", type=json.loads, default={}, help="more fields for the request, as JSON")
    a = p.parse_args()
    if a.command == "summary":
        a.out = a.out or a.edits
        return summary(a)
    if not a.model or bool(a.ollama) == bool(a.openai):
        p.error("give --model and one of --ollama or --openai")
    if a.command == "check":
        return check(a)
    if not a.edits or not a.out:
        p.error("run needs the edits file and --out")
    run(a)


if __name__ == "__main__":
    main()
