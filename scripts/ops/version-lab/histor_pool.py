#!/usr/bin/env python3
"""Run the Version Lab manifest on an existing HISTOR observer pool.

On the controller host, pipe `prepare DIR` to `run` inside the HISTOR client
container, then pipe stdout to `collect DIR` back on the host. This uses the
client's existing certificate pins and never writes to the HISTOR data store.
`verify DIR` reads the manifest and checkpoint without importing HISTOR.
"""

from __future__ import annotations

import collections
import concurrent.futures
import datetime
import http.client
import json
import os
import queue
import ssl
import sys
import threading
import time
import urllib.request
from pathlib import Path


# One request per lane, with one slot left free on each of the 2/3/2-slot workers.
LANES = (1, 2, 3, 2)
PACKAGE_STATUSES = {
    "ok", "exited", "install-failed", "no-entry-point", "no-wheel", "not-found",
    "protocol", "timeout", "too-large", "too-many-pages", "too-many-tools",
}


def key(row):
    return row["registry"], row["name"], row["version"], row["take"]


def triplets(pairs):
    for pair in pairs:
        yield [
            {"registry": pair["registry"], "name": pair["name"], "version": version,
             "take": take}
            for version, take in ((pair["old"], 1), (pair["old"], 2), (pair["new"], 1))
        ]


def record_worker(row, expected, results, affinity):
    job_id = key(row)
    worker = row["worker"]
    if job_id not in expected or job_id in results or worker not in LANES:
        raise ValueError(f"duplicate or unexpected observation: {job_id}")
    if affinity.setdefault(job_id[:2], worker) != worker:
        raise ValueError(f"package observations used different workers: {job_id[:2]}")
    return job_id


def checkpoint(directory):
    pairs = [json.loads(line) for line in (directory / "pairs.jsonl").read_text().splitlines()]
    expected = {key(job) for jobs in triplets(pairs) for job in jobs}
    if len(expected) != 3 * len(pairs):
        raise ValueError("pair manifest repeats observation identities")
    results = {}
    affinity = {}
    path = directory / "results.jsonl"
    if path.exists():
        with path.open() as stream:
            for line in stream:
                row = json.loads(line)
                results[record_worker(row, expected, results, affinity)] = row
    return pairs, expected, results, affinity


def wait_for_idle(health_url, stopped):
    while not stopped.is_set():
        try:
            with urllib.request.urlopen(health_url, timeout=5) as response:
                health = json.load(response)
            if health.get("crawl_running") is False:
                return True
        except (OSError, ValueError, http.client.HTTPException):
            pass
        stopped.wait(30)
    return False


def receive(reader, job, preflight):
    body = {field: job[field] for field in ("registry", "name", "version")}
    try:
        status, doc = reader._post("/observe", body)
    except ssl.SSLError:
        raise
    except (OSError, ValueError, http.client.HTTPException) as exc:
        return None, type(exc).__name__
    if status in (400, 401, 403, 404):
        raise RuntimeError(f"worker {job['worker']} rejected an observer request (HTTP {status})")
    if status != 200 or not isinstance(doc, dict):
        return None, f"HTTP {status}"
    outcome = doc.get("status")
    if outcome not in PACKAGE_STATUSES:
        return None, "unknown observer result"
    if any(doc.get(field) != job[field] for field in ("registry", "name")):
        raise ValueError("observer returned the wrong package")
    if doc.get("observer") != preflight["observer"] or doc.get("runtime") != "runsc":
        raise ValueError("observer or isolation runtime changed")
    if outcome == "not-found":
        # The observer also reports registry connection errors as not-found.
        if not str(doc.get("detail", "")).startswith(("HTTPError: HTTP Error 404:", "HTTPError: HTTP Error 410:")):
            return None, "registry lookup failed"
    elif doc.get("version") != job["version"]:
        raise ValueError("observer returned a different package version")
    image = doc.get("image")
    allowed = {preflight["images"][job["registry"]]}
    allowed.update(digest for tag, digest in preflight["runtimeImages"].items()
                   if tag.startswith(f"{job['registry']}:"))
    if image is not None and image not in allowed:
        raise ValueError("observer image changed after preflight")
    return doc, None


def run():
    from histor.config import load_settings
    from histor.packages import sandbox_readers

    data = json.load(sys.stdin)
    done = {tuple(job_id): worker for job_id, worker in data["done"]}
    affinity = {job_id[:2]: worker for job_id, worker in done.items()}
    settings = load_settings()
    readers = sandbox_readers(settings)
    health_url = f"http://127.0.0.1:{settings.port}/health"
    preflights = {}
    for n, needed in collections.Counter(LANES).items():
        reader, slots = readers[n - 1]
        preflight = reader.selftest()
        positive = ("runsc", "gvisor", "trace", "dnsLogger", "observeNetwork", "fetchEgress")
        if (slots <= needed or not all(preflight.get(field) is True for field in positive)
                or preflight.get("traceSyscallGaps") != []
                or preflight.get("observer") != settings.sandbox_observer
                or not all(preflight.get("images", {}).get(r) for r in ("npm", "pypi"))
                or not preflight.get("runtimeImages")):
            raise RuntimeError(f"worker {n} failed isolation or capacity preflight")
        preflights[n] = preflight
        print(json.dumps({"worker": n, "study_slots": needed, **preflight}), file=sys.stderr)

    shared = queue.SimpleQueue()
    pinned = {worker: queue.SimpleQueue() for worker in LANES}
    for triplet in triplets(data["pairs"]):
        pending = [job for job in triplet if key(job) not in done]
        if pending:
            target = affinity.get(key(triplet[0])[:2])
            (pinned[target] if target is not None else shared).put(pending)

    output_lock = threading.Lock()
    stopped = threading.Event()

    def run_job(job, worker):
        reader = readers[worker - 1][0]
        for delay in (0, 15, 45):
            if stopped.wait(delay) or not wait_for_idle(health_url, stopped):
                return False
            at = datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds")
            start = time.monotonic()
            report, issue = receive(reader, job, preflights[worker])
            if report is not None:
                row = {**job, "at": at, "seconds": round(time.monotonic() - start, 1), "report": report}
                with output_lock:
                    print(json.dumps(row, separators=(",", ":")), flush=True)
                return True
            print(f"worker {worker} will retry {job['name']} {job['version']}: {issue}", file=sys.stderr)
        return False

    def run_lane(worker):
        missed = 0
        while not stopped.is_set():
            try:
                jobs = pinned[worker].get_nowait()
            except queue.Empty:
                try:
                    jobs = shared.get_nowait()
                except queue.Empty:
                    break
            for job in jobs:
                missed += not run_job({**job, "worker": worker}, worker)
        return missed

    try:
        with concurrent.futures.ThreadPoolExecutor(len(LANES)) as pool:
            futures = [pool.submit(run_lane, worker) for worker in LANES]
            try:
                missed = sum(future.result() for future in concurrent.futures.as_completed(futures))
            except BaseException:
                stopped.set()
                raise
    finally:
        for reader, _ in readers:
            reader.close()
    print(f"Unfinished observations in this pass: {missed}", file=sys.stderr)
    return int(bool(missed))


def main(args):
    if args == ["run"]:
        return run()
    action, path = args
    directory = Path(path)
    pairs, expected, results, affinity = checkpoint(directory)
    if action == "prepare":
        json.dump({"pairs": pairs, "done": [(job_id, row["worker"]) for job_id, row in results.items()]}, sys.stdout)
    elif action == "collect":
        with (directory / "results.jsonl").open("a") as out:
            for line in sys.stdin:
                row = json.loads(line)
                if not line.endswith("\n"):
                    raise ValueError("incomplete observation")
                job_id = record_worker(row, expected, results, affinity)
                out.write(line)
                out.flush()
                os.fsync(out.fileno())
                results[job_id] = None
    elif action == "verify":
        complete_pairs = sum(all(key(job) in results for job in jobs) for jobs in triplets(pairs))
        print(json.dumps({"pairs": len(pairs), "complete_pairs": complete_pairs,
                          "observations": len(results), "expected": len(expected),
                          "by_worker": collections.Counter(row["worker"] for row in results.values()),
                          "by_status": collections.Counter(row["report"]["status"] for row in results.values())}))
        return int(len(results) != len(expected))
    else:
        raise ValueError(f"unknown action: {action}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
