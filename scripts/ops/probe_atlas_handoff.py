"""One-second TLS checks through the local production nginx during a rollout."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path


def probe(snapshot=False):
    host = "atlas.modelmarket.dev"
    path = "/api/v1/snapshot" if snapshot else "/health"
    cmd = ["curl", "--max-time", "1", "--silent", "--noproxy", "*",
           "--resolve", f"{host}:443:127.0.0.1", "--http1.1", "-i", f"https://{host}{path}"]
    start = time.monotonic()
    sample = {"ts": time.time(), "path": path}
    try:
        raw = subprocess.check_output(cmd, timeout=2)
        headers, body = raw.split(b"\r\n\r\n", 1)
        sample["status"] = int(headers.split()[1])
        sample["standby"] = b"\r\nx-atlas-standby: " in headers.lower()
        data = json.loads(body)
        valid = sample["status"] == 200 and data["status"] == "ok" and data["stale"] is False
        if snapshot:
            sample["ok"] = valid and len(data["stations"]) == 1162 and len(data["layers"]) == 71
        else:
            sample["ok"] = valid and data["stations"] == 1162 and data["poll_count"] > 0
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.SubprocessError) as exc:
        sample.update(ok=False, error=type(exc).__name__)
    sample["ms"] = round((time.monotonic() - start) * 1000, 1)
    print(json.dumps(sample), flush=True)
    return sample


def run():
    # Run inside the single-use kit. No HTTP retries. Check a real
    # map periodically and immediately when traffic reaches each standby.
    deadline = time.monotonic() + 1050
    next_map = last_map = 0
    while time.monotonic() < deadline:
        if Path("switched.json").is_file():
            deadline = min(deadline, time.monotonic() + 10)
        state = probe()
        now = time.monotonic()
        if now >= next_map or (state.get("standby") and now - last_map >= 0.45):
            probe(True)
            last_map = now
            next_map = now + 4
        time.sleep(0.25)


if __name__ == "__main__":
    run()
