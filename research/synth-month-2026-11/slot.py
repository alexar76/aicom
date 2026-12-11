"""Audit the replacement threshold faced by a single hourly-only November entry."""

import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import requests
from bx_rounds import HERE
from registration import BLOCK, prefix


def audit(cache):
    s = requests.Session()

    def rpc(method, params):
        r = s.post(
            "https://archive.chain.opentensor.ai",
            json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
            timeout=30,
        )
        r.raise_for_status()
        return r.json()["result"]

    base = prefix("SubtensorModule", "BlockAtRegistration") + "3200"

    def storage(key, h):
        return bytes.fromhex(rpc("state_getStorage", [key, h])[2:])

    def block(n):
        return rpc("chain_getBlockHash", [int(n)])

    def uid_heights(h):
        keys = [base + uid.to_bytes(2, "little").hex() for uid in range(256)]
        pairs = rpc("state_queryStorageAt", [keys, h])[0]["changes"]
        assert len(pairs) == 256
        return {
            int.from_bytes(bytes.fromhex(k[len(base) :]), "little"): int.from_bytes(bytes.fromhex(v[2:]), "little")
            for k, v in pairs
        }

    protection = int.from_bytes(storage(prefix("SubtensorModule", "ImmunityPeriod") + "3200", block(BLOCK)), "little")
    deadline = BLOCK + protection
    # Observe less than an immunity period after expiry so each replacement is still present.
    inspection = deadline + 2 * 7200
    assert inspection - deadline < protection
    registrations = uid_heights(block(inspection))
    first, uid = min((v, k) for k, v in registrations.items() if v >= deadline)
    before = block(first - 1)
    incumbent = uid_heights(before)
    assert incumbent[uid] + protection <= first
    stamp = int.from_bytes(storage(prefix("Timestamp", "Now"), block(first)), "little") / 1000
    t = pd.Timestamp(datetime.fromtimestamp(stamp, UTC))

    # SCALE compact prefix of Vec with 256 elements is 0x0104.
    def vector(storage_name, ty):
        raw = storage(prefix("SubtensorModule", storage_name) + "3200", before)
        assert raw[:2] == bytes.fromhex("0104")
        return np.frombuffer(raw[2:], dtype=ty)

    emit = vector("Emission", "<u8")
    incent = vector("Incentive", "<u2")
    old = [k for k, n in incumbent.items() if n + protection <= first]
    r = pd.read_csv(HERE / "reward_rounds.csv.gz", parse_dates=["updated_at", "start"])
    r = r[(r.start == pd.Timestamp("2026-11-01T00:00Z")) & (r.updated_at < t)]
    cal = r[r.model.eq("calendar")]
    result = {
        "first_block": first,
        "block_hash": block(first),
        "previous_hash": before,
        "time": str(t),
        "uid": uid,
        "immunity_blocks": protection,
        "immunity_end_block": deadline,
        "previous_registration": incumbent[uid],
        "mature_slots": len(old),
        "emission_rao": int(emit[uid]),
        "all_emission_rao": int(emit.sum()),
        "incumbent_emission_share": float(emit[uid] / emit.sum()),
        "incumbent_incentive_share": float(incent[uid] / incent.sum()),
        "mature_minimum_emission_rao": int(emit[old].min()),
        "model_last_weight": float(cal.weight.iloc[-1]),
        "model_last_day_peak_weight": float(cal[cal.updated_at >= t - pd.Timedelta("1D")].weight.max()),
        "model_adjusted_usd": r.groupby("model").adjusted_usd.sum().to_dict(),
        "model_raw_usd": r.groupby("model").raw_usd.sum().to_dict(),
    }
    # Validate the mapping for low weights using all seven published contests (including VHFT).
    # All hotkeys in the network, including immune registrations, are retained for this check.
    columns = ["updated_at", "prompt_name", "miner_uid", "reward_weight"]
    file = cache / "cut-peer-rewards.json"
    if not file.exists():
        r = s.get(
            "https://api.synthdata.co/rewards/scores",
            params={"from": "2026-11-10T12:00:00Z", "to": "2026-11-11T15:46:00Z"},
            timeout=75,
        )
        r.raise_for_status()
        file.write_bytes(r.content)
    all_scores = pd.read_json(file)[columns]
    all_scores["updated_at"] = pd.to_datetime(all_scores.updated_at, utc=True)
    near = all_scores[all_scores.updated_at.between(t - pd.Timedelta("12h"), t, inclusive="left")]
    # Use one mean per uid per contest, missing contest = no contribution.
    aggregate = near.groupby(["prompt_name", "miner_uid"]).reward_weight.mean().groupby("miner_uid").sum()
    candidate = cal[cal.updated_at.between(t - pd.Timedelta("12h"), t)].weight.mean()
    neighbors = abs(np.log(aggregate[aggregate > 0] / candidate)).nsmallest(10).index.to_numpy()
    result["validation_peers"] = [
        {
            "uid": int(i),
            "mean_all_contest_weight": float(aggregate[i]),
            "incentive_share": float(incent[i] / incent.sum()),
        }
        for i in neighbors
    ]
    result["model_12h_weight"] = candidate
    print(result)
    (cache / "slot.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    audit(p.parse_args().cache)
