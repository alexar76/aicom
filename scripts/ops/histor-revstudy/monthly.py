"""The data steps of the monthly protocol-revision run; monthly.sh calls them inside the reader's image.

    python monthly.py confirm-targets WORK       # WORK/out/readings.jsonl -> WORK/confirm.tsv
    python monthly.py finish ROOT DAY            # ROOT/runs/DAY/raw -> run/, summary.json, servers.tsv, a line

confirm-targets lists the servers whose successful readings do not all agree, for the second pass a few minutes
later (the first study read 232 such servers again). finish packs what revision_study.py wrote (xz), runs analyze.py
on it unchanged, compares the servers that depend on the revision with the run before, appends one line to
ROOT/monthly.jsonl and removes raw/, which by then holds nothing that run/ does not.
"""

from __future__ import annotations

import contextlib
import gzip
import importlib.util
import io
import json
import lzma
import os
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
KEYS = ("A", "B", "C", "D", "S", "A2")
FULL = ("same", "by-revision", "every-read")


def both(reading: dict) -> tuple:
    return reading.get("digest"), reading.get("extras")


def confirm_targets(work: Path) -> int:
    rows = []
    with (work / "out" / "readings.jsonl").open() as stream:
        for line in stream:
            r = json.loads(line)
            ok = [both(x) for x in r["readings"].values() if x.get("status") == "ok"]
            if len(set(ok)) > 1:
                rows.append(f"{r['id']}\t{r['endpoint']}\n")
    (work / "confirm.tsv").write_text("".join(rows))
    print(f"confirm-targets: {len(rows)} servers whose readings do not all agree", flush=True)
    return 0


def pack(source: Path, target: Path) -> int:
    """source (plain or .gz JSON Lines) -> target (.xz), streamed; returns the number of lines."""
    lines = 0
    opener = gzip.open if source.suffix == ".gz" else open
    with opener(source, "rb") as src, lzma.open(target, "wb", preset=6) as dst:
        for line in src:
            dst.write(line)
            lines += 1
    with lzma.open(target, "rb") as check:
        if sum(1 for _ in check) != lines:
            raise SystemExit(f"{target}: the packed file does not read back whole")
    return lines


def load_analyze(folder: Path):
    spec = importlib.util.spec_from_file_location("revstudy_analyze", folder / "analyze.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules["revstudy_analyze"] = module
    spec.loader.exec_module(module)
    return module


def classes(analyze, readings_xz: Path) -> tuple[dict, dict]:
    kind, shape = {}, {}
    with lzma.open(readings_xz, "rt") as stream:
        for line in stream:
            r = json.loads(line)
            kind[r["id"]] = analyze.classify(r["readings"])
            if kind[r["id"]] == "by-revision":
                shape[r["id"]] = analyze.pattern(r["readings"])
    return kind, shape


def finish(root: Path, day: str) -> int:
    run = root / "runs" / day
    raw = run / "raw"
    targets = [x for x in (raw / "targets.tsv").read_text().splitlines() if x.strip()]
    (run / "run" / "confirm").mkdir(parents=True, exist_ok=True)
    n = pack(raw / "out" / "readings.jsonl", run / "run" / "readings.jsonl.xz")
    if n != len(targets):
        raise SystemExit(f"{n} servers read of {len(targets)} targets: the run is not complete")
    pack(raw / "out" / "differing.jsonl.gz", run / "run" / "differing.jsonl.xz")
    shutil.copyfile(raw / "targets.tsv", run / "run" / "targets.tsv")
    pack(raw / "out-confirm" / "readings.jsonl", run / "run" / "confirm" / "readings.jsonl.xz")
    pack(raw / "out-confirm" / "differing.jsonl.gz", run / "run" / "confirm" / "differing.jsonl.xz")
    shutil.copyfile(raw / "confirm.tsv", run / "run" / "confirm" / "targets.tsv")
    for name in ("analyze.py", "revision_study.py"):   # the code that made this run stays beside its data
        shutil.copyfile(HERE / name, run / name)
    analyze = load_analyze(run)
    with contextlib.redirect_stdout(io.StringIO()):     # it prints the whole summary; the file is enough
        analyze.main()                                  # writes summary.json and servers.tsv beside run/
    s = json.loads((run / "summary.json").read_text())
    b = s["by_revision"]

    line = {
        "day": day, "window_utc": s["window_utc"], "image": (raw / "image.txt").read_text().strip(),
        "servers": s["servers"], "hosts": s["hosts"], "first_reading_ok": s["read"]["servers"],
        "all_six_ok": s["all_six_read"]["servers"], "by_revision": b["servers"], "by_revision_hosts": b["hosts"],
        "by_revision_pct": b["share_of_all_six_read_pct"], "every_read": s["classes"].get("every-read", 0),
        "digest_differs": b["digest_differs"],
        "pct_by_asked_revision": {k.split(" asked ")[1]: v["pct"]
                                  for k, v in b["share_among_servers_that_gave_the_asked_revision"].items()},
        "stateless_read": s["stateless"]["read"], "stateless_answer": s["stateless"]["answer_stateless"],
        "second_pass_same_pattern": s["second_pass"]["same_pattern_again"],
    }
    earlier = sorted(d.name for d in (root / "runs").iterdir()
                     if d.name < day and (d / "run" / "readings.jsonl.xz").exists())
    if earlier:
        kind, shape = classes(analyze, run / "run" / "readings.jsonl.xz")
        kind0, shape0 = classes(analyze, root / "runs" / earlier[-1] / "run" / "readings.jsonl.xz")
        dep, dep0 = set(shape), set(shape0)
        line["previous"] = {
            "day": earlier[-1], "by_revision_then": len(dep0), "of_them_by_revision_now": len(dep & dep0),
            "with_the_same_pattern": sum(1 for i in dep & dep0 if shape[i] == shape0[i]),
            "of_them_now": {k: sum(1 for i in dep0 if kind.get(i, "not a target now") == k)
                            for k in sorted({kind.get(i, "not a target now") for i in dep0})},
            "new_now": len(dep - dep0),
            "new_now_were": {k: sum(1 for i in dep - dep0 if kind0.get(i, "not a target then") == k)
                             for k in sorted({kind0.get(i, "not a target then") for i in dep - dep0})},
            "read_six_times_in_both": sum(1 for i, k in kind.items() if k in FULL and kind0.get(i) in FULL),
        }
    log = root / "monthly.jsonl"
    done = {json.loads(x)["day"] for x in log.read_text().splitlines() if x.strip()} if log.exists() else set()
    if day not in done:
        with log.open("a") as stream:
            stream.write(json.dumps(line) + "\n")
            stream.flush()
            os.fsync(stream.fileno())
    shutil.rmtree(raw)                                  # everything in it is in run/ now, read back above
    print(json.dumps(line), flush=True)
    return 0


def main(argv: list[str]) -> int:
    if len(argv) == 2 and argv[0] == "confirm-targets":
        return confirm_targets(Path(argv[1]))
    if len(argv) == 3 and argv[0] == "finish":
        return finish(Path(argv[1]), argv[2])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
