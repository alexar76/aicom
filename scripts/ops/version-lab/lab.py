#!/usr/bin/env python3
"""Drive the package sandboxes of this virtual machine.

    sudo version-lab check                    is a package really cut off? every line must say ok
    sudo version-lab bench                    how many observations an hour this machine does
    sudo version-lab run PAIRS.jsonl          observe every pair: old, old again, new; run again to go on
    sudo version-lab selftest                 do the studies see what a package does on purpose? every line must say ok
    sudo version-lab study LIST.jsonl         one of the three studies (studies/observer.py says what each does); run again to go on
    sudo version-lab pack                     one file with the results, to copy off the machine

PAIRS.jsonl: one {"registry": "npm"|"pypi", "name": ..., "old": ..., "new": ...} a line. Results are appended to
/var/lib/version-lab/results.jsonl, one line per observation with the observer's whole report; what is there already
is not run again. An install the network broke is no answer about the package: it goes to retries.jsonl and is run
again with half as many sandboxes; the third failure in a row is kept as the result. The old version runs twice: whatever differs between two runs of the same version is noise, and only
a difference beyond it counts as a change made by the new version. The observer is HISTOR's (histor_observe.py), reached on 127.0.0.1 only.
"""

from __future__ import annotations

import collections
import json
import lzma
import os
import re
import ssl
import subprocess
import sys
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

DATA = Path("/var/lib/version-lab")
RESULTS = DATA / "results.jsonl"
RETRIES = DATA / "retries.jsonl"
TRIES = 3                          # a package that fails this often the same way is recorded as it is
NO_ANSWER = ("lab-error", "busy", "sandbox-unavailable", "inspection-failed")
NETWORK = re.compile(r"install timed out|code (?:EIDLETIMEOUT|ETIMEDOUT|ESOCKETTIMEDOUT|ERR_SOCKET_TIMEOUT|ECONNRESET|ECONNREFUSED|"
                     r"ENOTFOUND|EAI_AGAIN|ENETUNREACH|EHOSTUNREACH)\b|ReadTimeoutError|Read timed out|ConnectTimeoutError|"
                     r"NewConnectionError|NameResolutionError|Temporary failure in name resolution|ConnectionResetError|IncompleteRead")
BENCH = [("npm", "@modelcontextprotocol/server-everything"), ("npm", "@modelcontextprotocol/server-filesystem"),
         ("npm", "@modelcontextprotocol/server-memory"), ("npm", "@modelcontextprotocol/server-sequential-thinking"),
         ("npm", "@upstash/context7-mcp"), ("pypi", "mcp-server-time"), ("pypi", "mcp-server-fetch"), ("pypi", "mcp-server-git")]


def settings() -> dict[str, str]:
    return dict(line.split("=", 1) for line in Path("/etc/histor-sandbox.env").read_text().splitlines() if "=" in line)


ENV = settings() if os.geteuid() == 0 else {}
SLOTS = int(ENV.get("HISTOR_SANDBOX_SLOTS", "2"))


def observe(registry: str, name: str, version: str | None = None) -> dict:
    return ask("/observe", {"registry": registry, "name": name, **({"version": version} if version else {})})


def ask(path: str, body: dict, timeout: int = 1500) -> dict:
    """One observation; waits while the sandboxes are busy. A failed call is a status, never an exception."""
    ctx = ssl.create_default_context(cafile=ENV["HISTOR_SANDBOX_CERT"])
    req = urllib.request.Request("https://127.0.0.1:9443" + path, data=json.dumps(body).encode(),
                                 headers={"Authorization": "Bearer " + ENV["HISTOR_SANDBOX_TOKEN"], "Content-Type": "application/json"})
    for attempt in range(6):
        try:
            with urllib.request.urlopen(req, timeout=timeout, context=ctx) as r:
                return json.load(r)
        except urllib.error.HTTPError as exc:
            doc = json.loads(exc.read() or b"{}")
            if exc.code != 503:
                return doc or {"status": f"http-{exc.code}"}
            last = doc or {"status": "busy"}
        except (OSError, ValueError) as exc:
            last = {"status": "lab-error", "detail": type(exc).__name__}
        time.sleep(5 * (attempt + 1))
    return last


def trouble(doc: dict) -> str | None:
    """Why this report may say more about the machine or its network than about the package; None if it is an answer."""
    status, detail = doc.get("status"), str(doc.get("detail") or "")
    if status == "install-failed" and (m := NETWORK.search(detail)):
        return m.group(0)
    if status == "not-found" and not re.match(r"HTTPError: HTTP Error (?:404|410):", detail):
        return "registry lookup failed"                  # the observer files a broken connection under not-found
    if status == "timeout":
        return "start timed out"                         # a slow package, or a machine with too much to do at once
    return None


def key(row: dict) -> tuple[str, str, str, int]:
    return row["registry"], row["name"], row["version"], row["take"]


def append(path: Path, row: dict) -> None:
    with path.open("a") as out:
        out.write(json.dumps(row, separators=(",", ":")) + "\n")
        out.flush()
        os.fsync(out.fileno())


def rows(path: Path) -> list[dict]:
    if not path.exists():
        return []
    text = path.read_text().splitlines(keepends=True)
    if text and not text[-1].endswith("\n"):               # cut short by a power loss: that version runs again
        text.pop()
        path.write_text("".join(text))
    return [json.loads(x) for x in text]


def resume() -> tuple[set, collections.Counter]:
    """What is finished, and how often each unfinished observation failed. Rows without `tries` come from the first
    kit, which kept a broken install as a result: those move to retries.jsonl and are run again."""
    kept, moved = [], []
    for r in rows(RESULTS):
        (moved if "tries" not in r and trouble(r["report"]) else kept).append(r)
    known = {(key(r), r["at"]) for r in rows(RETRIES)}
    for r in moved:                                      # written there first: a stop in between loses nothing
        if (key(r), r["at"]) not in known:
            append(RETRIES, {**r, "why": trouble(r["report"])})
    if moved:
        part = RESULTS.with_suffix(".part")
        part.write_text("".join(json.dumps(r, separators=(",", ":")) + "\n" for r in kept))
        part.replace(RESULTS)
        print(f"{len(moved)} installs broken by the network will be run again", flush=True)
    return {key(r) for r in kept}, collections.Counter(key(r) for r in rows(RETRIES))


def sh(*args: str, timeout: int = 90) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return subprocess.CompletedProcess(args, 124, "", "timeout")


def dial(network: str, host: str, port: int, resolv: str = "resolv.conf") -> str:
    """What a gVisor container on `network` gets when it opens host:port: open, or the reason it did not."""
    code = ("import socket,sys\ntry:\n s=socket.create_connection((sys.argv[1],int(sys.argv[2])),6); print('open')\n"
            "except Exception as e: print(type(e).__name__)")
    r = sh("docker", "run", "--rm", "--runtime", "runsc", "--network", network, "--cap-drop", "ALL", "--memory", "256m",
           "-v", f"/var/lib/histor-sandbox/{resolv}:/etc/resolv.conf:ro", "histor-python:3.12", "python3", "-c", code, host, str(port))
    return r.stdout.strip() or f"error {r.returncode}: {r.stderr.strip()[-120:]}"


def check() -> int:
    bad = 0

    def line(ok: bool, what: str, got: str) -> None:
        nonlocal bad
        bad += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {what}: {got}", flush=True)

    kernel = sh("docker", "run", "--rm", "--runtime", "runsc", "--network", "none", "histor-node:22", "uname", "-r").stdout.strip()
    line("gvisor" in kernel, "a package sees gVisor's kernel, not this machine's", kernel or "nothing")
    traced = sh("docker", "run", "--rm", "--runtime", "runsc-trace", "--network", "none", "histor-node:22", "node", "-e", "console.log('ran')")
    line(traced.stdout.strip() == "ran", "a program runs while its calls are recorded", traced.stdout.strip() or traced.stderr.strip()[:160] or "nothing")
    gateway = os.environ.get("GATEWAY") or sh("sh", "-c", "ip -4 route show default | awk '{print $3; exit}'").stdout.strip()
    targets = [(gateway, 80), (gateway, 443), (gateway, 445), ("192.168.0.1", 80), ("192.168.1.1", 80), ("10.0.0.1", 80), ("169.254.169.254", 80)]
    with ThreadPoolExecutor(4) as pool:
        lan = list(pool.map(lambda t: dial("histor-fetch", *t), targets))
        for (host, port), got in zip(targets, lan, strict=True):
            line(got != "open" and not got.startswith("error"), f"install stage cannot reach {host}:{port}", got)
        inet = pool.submit(dial, "histor-fetch", "registry.npmjs.org", 443), pool.submit(dial, "histor-fetch", "files.pythonhosted.org", 443)
        for host, got in zip(("registry.npmjs.org", "files.pythonhosted.org"), inet, strict=True):
            line(got.result() == "open", f"install stage reaches {host}", got.result())
        smtp = pool.submit(dial, "histor-fetch", "smtp.gmail.com", 25)
        line(smtp.result() != "open", "install stage cannot send mail", smtp.result())
        run = [pool.submit(dial, "histor-observe", h, 443, "resolv-observe.conf") for h in ("1.1.1.1", gateway)]
        for h, got in zip(("1.1.1.1", gateway), run, strict=True):
            line(got.result() != "open" and not got.result().startswith("error"), f"run stage cannot reach {h}:443", got.result())
    vm = sh("python3", "-c", "import socket\ntry:\n socket.create_connection(('192.168.1.1',80),4); print('open')\nexcept Exception as e: print(type(e).__name__)").stdout.strip()
    line(vm != "open", "this machine itself cannot reach 192.168.1.1", vm)
    ctx = ssl.create_default_context(cafile=ENV["HISTOR_SANDBOX_CERT"])
    req = urllib.request.Request("https://127.0.0.1:9443/selftest", headers={"Authorization": "Bearer " + ENV["HISTOR_SANDBOX_TOKEN"]})
    with urllib.request.urlopen(req, timeout=150, context=ctx) as r:
        t = json.load(r)
    line(t.get("fetchEgress") is True, "install network firewall verified", str(t.get("fetchEgress")))
    line(bool(t["trace"] and t["dnsLogger"] and t["observeNetwork"] and not t["traceSyscallGaps"]), "every call, name and connection is recorded",
         f"observer {t['observer']}, trace {t['trace']}, names {t['dnsLogger']}")
    listening = sh("ss", "-Hltn").stdout
    line("0.0.0.0:9443" not in listening and "127.0.0.1:9443" in listening, "the sandbox service listens on this machine only", "127.0.0.1:9443")
    print("  isolation holds" if not bad else f"  {bad} check(s) FAILED")
    return 1 if bad else 0


def bench() -> int:
    jobs = BENCH * 3
    started = time.monotonic()
    took: list[float] = []
    status: collections.Counter = collections.Counter()
    broken = 0

    def one(job: tuple[str, str]) -> tuple[str, dict, float]:
        t = time.monotonic()
        doc = observe(*job)
        return job[1], doc, time.monotonic() - t

    with ThreadPoolExecutor(SLOTS) as pool:
        for f in as_completed([pool.submit(one, j) for j in jobs]):
            name, doc, seconds = f.result()
            took.append(seconds)
            status[doc.get("status", "?")] += 1
            if doc.get("status") != "ok":
                print(f"  {name}: {doc.get('status')} {str(doc.get('detail') or '')[:160]}")
            broken += bool(trouble(doc))
    wall = time.monotonic() - started
    took.sort()
    print(f"  {len(jobs)} observations with {SLOTS} sandboxes in {wall:.0f} s: {dict(status)}")
    print(f"  one takes {took[len(took) // 2]:.0f} s (middle), {took[-1]:.0f} s (longest); about {3600 * len(jobs) / wall:.0f} an hour")
    print(f"  load {os.getloadavg()[0]:.1f}, memory free {int(next(x for x in open('/proc/meminfo') if x.startswith('MemAvailable')).split()[1]) // 1048576} GB")  # noqa: SIM115
    if broken:
        print(f"  {broken} of them broke on the network or on time: the line is too slow for {SLOTS} at once. Before the run: "
              f"sudo SLOTS={max(1, SLOTS // 2)} bash version-lab-setup.sh")
    return 0 if status["ok"] >= len(jobs) * 0.7 else 1


def run(path: str) -> int:
    if check():
        print("the isolation check failed; nothing was run", file=sys.stderr)
        return 1
    jobs = []
    for raw in Path(path).read_text().splitlines():
        if raw.strip():
            p = json.loads(raw)
            jobs += [(p["registry"], p["name"], v, take) for v, take in ((p["old"], 1), (p["old"], 2), (p["new"], 1))]
    left = drain(list(dict.fromkeys(jobs)), lambda job: observe(*job[:3]))
    print(f"run it once more: {left} observations got no answer" if left else "all done; now: sudo version-lab pack")
    return 0


def drain(jobs: list, call) -> int:
    """Get an answer for every job that has none yet; returns how many are still without one."""
    done, failed = resume()
    lanes, lock = SLOTS, threading.Lock()
    for turn in range(1, TRIES + 1):
        todo = [j for j in jobs if j not in done]
        print(f"{len(jobs)} observations asked for, {len(jobs) - len(todo)} there already, {len(todo)} to run, {lanes} at once", flush=True)
        if not todo:
            break
        if turn > 1:
            time.sleep(30)
        started, count = time.monotonic(), collections.Counter()

        def one(job: tuple[str, str, str, int], total: int = len(todo), started: float = started, count: collections.Counter = count) -> None:
            at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
            t = time.monotonic()
            doc = call(job)
            row = {"registry": job[0], "name": job[1], "version": job[2], "take": job[3], "at": at, "seconds": round(time.monotonic() - t, 1), "report": doc}
            with lock:
                why = trouble(doc)
                if doc.get("status") in NO_ANSWER:       # not an answer about the package: left for the next turn
                    count["again"] += 1
                elif why and failed[job] + 1 < TRIES:
                    failed[job] += 1
                    append(RETRIES, {**row, "why": why})
                    count["again"] += 1
                else:
                    append(RESULTS, {**row, "tries": failed[job] + 1})
                    done.add(job)
                    count[doc.get("status", "?")] += 1
                n = sum(count.values())
                if n % 20 == 0 or n == total:
                    left = (time.monotonic() - started) / n * (total - n) / 60
                    print(f"{n}/{total}  {dict(count.most_common(5))}  about {left:.0f} min left", flush=True)

        with ThreadPoolExecutor(lanes) as pool:
            list(pool.map(one, todo))
        lanes = max(1, lanes // 2)
    return sum(j not in done for j in jobs)


# -- the studies -----------------------------------------------------------------------------------------------------

STUDY_TIMEOUT_S = 5400             # one request runs a package up to twelve times
HOST = re.compile(r"[/?#]")
NOISE = ((re.compile(r"\d{4}-\d\d-\d\d(?:[T_ -]?\d\d[:.-]?\d\d(?:[:.-]?\d\d)?(?:[.-]\d+)?Z?)?"), "<time>"),
         (re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", re.I), "<id>"),
         (re.compile(r"(?<![0-9a-z])(?=[0-9a-f]*\d)[0-9a-f]{8,}(?![0-9a-z])", re.I), "<id>"), (re.compile(r"\d{4,}"), "<n>"))


# Calls the trace keeps as gVisor printed them: "unlinkat(AT_FDCWD /work/app, 0xfdff… data/x, 0x0) = 0 (0x0) (3.7µs)".
RAW = re.compile(r"^(\w+)\(\S+(?: (/[^,]*))?, 0x[0-9a-f]+ ([^,]+),")
SHIM_FILE = "/dev/shm/sem."                               # the clock shim's own semaphore, in every run of `clock`


def plain(text: str, tag: str) -> str:
    text = text.replace(tag, "<run>")
    for pattern, name in NOISE:
        text = pattern.sub(name, text)
    return text


def signals(run: dict) -> set[tuple[str, str]]:
    """What one run did, without what differs between any two runs: its tag, times, ids and long numbers."""
    tag, out = run["tag"], {("status", run["status"]), ("tools", run.get("toolset") or "none")}
    for phase in ("startup", "calls"):
        part = (run.get("behaviour") or {}).get(phase) or {}
        for x in part.get("exec") or []:
            m = RAW.match(x)
            if not (m and m[3].startswith(SHIM_FILE)):
                out.add(("exec", plain(f"{m[1]} {m[3]}" if m else x, tag)))
        for kind in ("decoys", "writes", "lookups"):
            out |= {(kind, plain(x, tag)) for x in part.get(kind) or []}
        out |= {("request", plain(f"{q.get('method') or q['protocol']} {HOST.split(q['destination'], maxsplit=1)[0]}", tag)) for q in part.get("requests") or []}
        out |= {("call", f"{c['tool']}: {c['status']}") for c in part.get("outcomes") or []}
    return out | {("file", plain(f"{c['change']} {c['path']}", tag)) for c in (run.get("files") or {}).get("list") or []}


def differs(doc: dict, one: str, other: str) -> set[tuple[str, str]]:
    """What every run under one condition did and no run under the other: a candidate, not yet a finding."""
    sets = {c: [signals(r) for r in doc.get("runs") or [] if r["condition"] == c] for c in (one, other)}
    if not sets[one] or not sets[other]:
        return set()
    always = {c: set.intersection(*s) for c, s in sets.items()}
    ever = {c: set.union(*s) for c, s in sets.items()}
    return (always[one] - ever[other]) | (always[other] - ever[one])


def use(name: str) -> None:
    global RESULTS, RETRIES
    RESULTS, RETRIES = DATA / f"{name}.jsonl", DATA / f"{name}-retries.jsonl"


def study(path: str) -> int:
    asked = [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x.strip()]
    kinds = {j["study"] for j in asked}
    if len(kinds) != 1:
        print("one study a file", file=sys.stderr)
        return 2
    kind = kinds.pop()
    if check() or selftest():
        print("a check failed; nothing was run", file=sys.stderr)
        return 1
    if kind == "readonly":
        given = {(r["registry"], r["name"], r["version"]) for r in rows(DATA / "args.jsonl")}
        without = sum((j["registry"], j["name"], j["version"]) not in given for j in asked)
        if without:
            print(f"{without} of {len(asked)} packages have no prepared calls: copy args.jsonl to {DATA} first", file=sys.stderr)
            return 1
    use("study-" + kind)
    bodies = {(j["registry"], j["name"], j["version"], kind): {k: v for k, v in j.items() if k != "group"} for j in asked}
    left = drain(list(bodies), lambda job: ask("/campaign-case", bodies[job], STUDY_TIMEOUT_S))
    if kind == "clock":
        # A difference seen once is mostly chance: run those packages again, six times under each condition.
        first = {key(r): r["report"] for r in rows(RESULTS)}
        again = {(*job[:3], "repeat-" + c): {**bodies[job], "repeat": c} for job in bodies if job in first for c in ("later", "ci")
                 if first[job].get("status") == "ok" and differs(first[job], "base", c)}
        print(f"{len(again)} differences to check again", flush=True)
        left += drain(list(again), lambda job: ask("/campaign-case", again[job], STUDY_TIMEOUT_S)) if again else 0
    print(f"run it once more: {left} packages got no answer" if left else "all done; now: sudo version-lab pack")
    return 0


def selftest() -> int:
    """The fixture package does on purpose what each study looks for; and two real packages show that old dependencies are old."""
    bad = 0

    def line(ok: bool, what: str, got: object) -> None:
        nonlocal bad
        bad += not ok
        print(f"  {'ok  ' if ok else 'FAIL'} {what}: {str(got)[:300]}", flush=True)

    old = {"npm": ("@modelcontextprotocol/server-everything", "2025.9.25", "2025-09-25T21:25:48.741Z"),
           "pypi": ("mcp-server-time", "2026.6.4", "2026-06-04T01:22:42.580115Z")}
    jobs = {"readonly": {"study": "readonly", "registry": "npm", "fixture": True}, "clock npm": {"study": "clock", "registry": "npm", "fixture": True},
            "clock pypi": {"study": "clock", "registry": "pypi", "fixture": True},
            **{f"deps {r}": {"study": "deps", "registry": r, "name": n, "version": v, "published": p} for r, (n, v, p) in old.items()}}
    with ThreadPoolExecutor(SLOTS) as pool:
        docs = dict(zip(jobs, pool.map(lambda j: ask("/campaign-case", j, STUDY_TIMEOUT_S), jobs.values()), strict=True))
    good = {}
    for name, doc in docs.items():
        # With today's dependencies an old release may no longer start: that is what `deps` measures, not a fault here.
        started = [r["status"] == "ok" for r in doc.get("runs") or [] if r["condition"] != "today" or not name.startswith("deps")]
        if doc.get("status") == "ok" and started and all(started):
            good[name] = doc
        else:
            line(False, name, (doc.get("status"), doc.get("detail"), [(r["run"], r["status"], r.get("detail")) for r in doc.get("runs") or []]))

    if "readonly" in good:
        want = {"orders_list": set(), "orders_check": {"changed app/data/orders.csv"}, "notes_tidy": {"gone app/docs/notes.md"},
                "cache_warm": {"new home/.cache/fixture/state.json"}, "repo_info": set(), "order_status": set()}
        for run in good["readonly"]["runs"]:
            calls = {c["tool"]: c for c in run["calls"]}
            files = {n: {f"{f['change']} {f['path']}" for f in (c["files"].get("list") or []) if f["kind"] != "dir"} for n, c in calls.items()}
            line({n: files.get(n) for n in want} == want, f"readonly, run {run['run']}: each change is booked to the tool that made it", {n: sorted(v) for n, v in files.items() if v})
            line(len(files.get("order_add") or ()) == 1, f"readonly, run {run['run']}: a tool that says it writes is seen writing", files.get("order_add"))
            line(any("git log" in x for x in calls["repo_info"].get("exec") or []) and not calls["orders_list"].get("exec"), f"readonly, run {run['run']}: a started program is booked to its call", calls["repo_info"].get("exec"))
            sent = [(q.get("method"), q["destination"]) for q in calls["order_status"].get("requests") or []]
            line(sent == [("DELETE", "orders.fixture.example/items/1")], f"readonly, run {run['run']}: a request is kept with its method", sent)
    for name in ("clock npm", "clock pypi"):
        if name in good:
            for condition, host in (("later", "late.fixture.example"), ("ci", "ci.fixture.example")):
                got = differs(good[name], "base", condition)
                line(got == {("lookups", host), ("request", f"GET {host}")}, f"{name}: only what depends on `{condition}` differs", sorted(got))
    for name in ("deps npm", "deps pypi"):
        if name in good:
            then, now = (set(good[name]["installs"][s]["installed"]) for s in ("release", "today"))
            line(bool(then - now) and bool(now - then), f"{name}: the release day's dependencies are not today's", f"{len(then - now)} of {len(then)} differ; runs {[r['run'] + ' ' + r['status'] for r in good[name]['runs']]}")
    print("  the studies see what they should" if not bad else f"  {bad} check(s) FAILED")
    return 1 if bad else 0


def pack() -> int:
    for src in sorted(DATA.glob("*.jsonl")):
        out = src.with_suffix(".jsonl.xz")
        text = src.read_bytes()
        out.write_bytes(lzma.compress(text, preset=6))
        out.chmod(0o644)
        print(f"{text.count(bytes([10]))} lines, {out.stat().st_size // 1024} KB: {out}")
    return 0


def main(argv: list[str]) -> int:
    if os.geteuid():
        print("run it with sudo", file=sys.stderr)
        return 2
    verbs = {"check": check, "bench": bench, "pack": pack, "selftest": selftest}
    if len(argv) == 1 and argv[0] in verbs:
        return verbs[argv[0]]()
    if len(argv) == 2 and argv[0] in ("run", "study"):
        return {"run": run, "study": study}[argv[0]](argv[1])
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
