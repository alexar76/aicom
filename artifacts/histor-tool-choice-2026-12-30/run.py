#!/usr/bin/env python3
"""Replay the frozen HISTOR routing cases through the Version Lab model client."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import random
import sys
import time
from types import SimpleNamespace
from urllib.error import HTTPError, URLError

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts" / "ops" / "version-lab"))

import drift


SEEDS = (21, 41)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("provider", choices=("deepseek", "qwen"))
    parser.add_argument("out", type=Path)
    parser.add_argument("--tools", type=Path, default=HERE / "tools.json")
    parser.add_argument("--seed", type=int, choices=SEEDS, action="append")
    parser.add_argument("--case", action="append", help="run only this case ID")
    args = parser.parse_args()
    if args.provider == "deepseek":
        if not os.environ.get("MODEL_API_KEY"):
            parser.error("set MODEL_API_KEY for the DeepSeek API")
        model = SimpleNamespace(ollama=None, openai="https://api.deepseek.com/v1",
                                model="deepseek-flash", extra={"thinking": {"type": "disabled"}},
                                context=32768, max_tokens=384, timeout=60)
        workers = 3
    else:
        if os.environ.get("MODEL_API_KEY"):
            parser.error("unset MODEL_API_KEY for the local Ollama run")
        model = SimpleNamespace(ollama="http://127.0.0.1:11435", openai=None,
                                model="qwen3.5-9b:latest", extra={"think": False},
                                context=32768, max_tokens=384, timeout=100)
        workers = 1

    cases = json.loads((HERE / "cases.json").read_text(encoding="utf-8"))
    selected = set(args.case or (case["id"] for case in cases))
    if selected - {case["id"] for case in cases}:
        parser.error("unknown case ID")
    cases = [case for case in cases if case["id"] in selected]
    tools = json.loads(args.tools.read_text(encoding="utf-8"))
    seeds = tuple(dict.fromkeys(args.seed)) if args.seed else SEEDS
    completed = set()
    if args.out.exists():
        recorded = [json.loads(line) for line in args.out.read_text(encoding="utf-8").splitlines()]
        completed = {(row["id"], row["seed"]) for row in recorded
                     if row["id"] in selected and row["seed"] in seeds and "error" not in row}
    jobs = [(case, seed) for seed in seeds for case in cases if (case["id"], seed) not in completed]
    random.Random(20261230).shuffle(jobs)
    print(f"{model.model}: {len(jobs)} planned calls, {len(completed)} already recorded", flush=True)

    def try_case(job):
        case, seed = job
        row = {"id": case["id"], "seed": seed, "model": model.model}
        for attempt in range(3):
            try:
                return {**row, **drift.ask(model, tools, case["request"], seed)}
            except HTTPError as error:
                message = f"HTTP {error.code}"
                if error.code not in (429, 500, 502, 503, 504):
                    return {**row, "error": message}
            except (TimeoutError, URLError) as error:
                message = type(error).__name__
            if attempt < 2:
                time.sleep(2 * (attempt + 1))
        return {**row, "error": message}

    failures = 0
    with args.out.open("a", encoding="utf-8") as file, ThreadPoolExecutor(workers) as pool:
        for index, row in enumerate(pool.map(try_case, jobs), 1):
            file.write(json.dumps(row, ensure_ascii=False) + "\n")
            file.flush()
            failures += "error" in row
            if index % 8 == 0 or index == len(jobs):
                print(f"{model.model}: {index}/{len(jobs)} complete, {failures} errors", flush=True)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
