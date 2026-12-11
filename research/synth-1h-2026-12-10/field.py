"""Freeze actual scored prompts, answered miners' scores, and the validator's reference."""

import json
import subprocess
import sys
import time
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from urllib.parse import urlencode

ASSETS = ("BTC", "ETH", "SOL", "XRP")
DAYS = (5, 15, 25)


def get(endpoint, **params):
    time.sleep(0.7)
    url = "https://api.synthdata.co/validation/" + endpoint + "?" + urlencode(params)
    return json.loads(
        subprocess.check_output(["curl", "--fail", "--silent", "--show-error", "--retry", "3", "--max-time", "90", url])
    )


def stamp(t):
    return t.strftime("%Y-%m-%dT%H:%M:%SZ")


def collect(cache):
    cache.mkdir(parents=True, exist_ok=True)
    for day in DAYS:
        date = datetime(2026, 11, day, tzinfo=UTC)
        for asset in ASSETS:
            output = cache / f"{date.date()}-{asset}.json"
            if output.exists():
                continue
            args = {"asset": asset, "time_length": 3600, "time_increment": 60}
            lower = date + timedelta(hours=1)
            upper = lower + timedelta(days=1)
            raw = get("scores/historical", **args, **{"from": stamp(lower), "to": stamp(upper)})
            groups = defaultdict(dict)
            for row in raw:
                moment = datetime.fromisoformat(row["scored_time"].replace("Z", "+00:00"))
                if row["asset"] != asset or row["time_length"] != 3600 or not lower <= moment < upper:
                    continue
                if row["crps"] is not None and row["crps"] >= 0:
                    groups[moment][row["miner_uid"]] = row["crps"]
            result = []
            for hour in range(0, 24, 4):
                first = lower + timedelta(hours=hour)
                stamps = sorted(t for t in groups if first <= t < first + timedelta(hours=4))
                if not stamps:
                    continue
                end = stamps[0]
                start = stamp(end - timedelta(hours=1))
                path = get("realized-path", start_time=start, **args)
                assert path["start_time"] == start and path["asset"] == asset
                assert len(path["real_prices"]) == 61 and all(p and p > 0 for p in path["real_prices"])
                result.append({"start": start, "prices": path["real_prices"], "scores": sorted(groups[end].values())})
            output.write_text(json.dumps(result, separators=(",", ":")))
            print(output.name, len(result), flush=True)


if __name__ == "__main__":
    collect(Path(sys.argv[1]))
