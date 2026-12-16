"""One-second TLS checks through the local production nginx during a rollout."""
from __future__ import annotations

import json
import subprocess
import time
from pathlib import Path


def probe(invoke=False):
    host = "iot.modelmarket.dev"
    path = "/ai-market/v2/invoke" if invoke else "/health"
    cmd = ["curl", "--max-time", "1", "--silent", "--noproxy", "*",
           "--resolve", f"{host}:443:127.0.0.1", "--http1.1", "-i", f"https://{host}{path}"]
    if invoke:
        cmd.extend(["-H", "Content-Type: application/json", "--data", json.dumps({
            "capability_id": "gaia.place.resolve@v1",
            "input": {"query": "Berlin", "country": "DE", "limit": 1},
        })])
    start = time.monotonic()
    sample = {"ts": time.time(), "method": "POST" if invoke else "GET"}
    try:
        raw = subprocess.check_output(cmd, timeout=2)
        headers, body = raw.split(b"\r\n\r\n", 1)
        sample["status"] = int(headers.split()[1])
        sample["standby"] = b"\r\nx-gaia-standby: " in headers.lower()
        data = json.loads(body)
        if invoke:
            sample["ok"] = (data["ok"] and data["price_usd"] == 0
                            and data["output"]["chosen"]["geonameid"] == 2950159)
        else:
            sample["ok"] = data["status"] == "ok" and data["devices"] == 1155
    except (OSError, ValueError, KeyError, IndexError, TypeError, subprocess.SubprocessError) as exc:
        sample.update(ok=False, error=type(exc).__name__)
    sample["ms"] = round((time.monotonic() - start) * 1000, 1)
    print(json.dumps(sample), flush=True)
    return sample


def run():
    # Run inside the single-use kit. No HTTP retries. Check an actual free
    # invoke periodically and immediately when traffic reaches each standby.
    deadline = time.monotonic() + 1050
    next_post = last_post = 0
    while time.monotonic() < deadline:
        if Path("switched.json").is_file():
            deadline = min(deadline, time.monotonic() + 10)
        state = probe()
        now = time.monotonic()
        if now >= next_post or (state.get("standby") and now - last_post >= 0.45):
            probe(True)
            last_post = now
            next_post = now + 10
        time.sleep(0.25)


if __name__ == "__main__":
    run()
