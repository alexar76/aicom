"""Read the SN50 entry quote at the first November block and value it at the spot open."""

import argparse
import json
from datetime import datetime
from pathlib import Path

import requests
import xxhash

BLOCK = 9407301
TIME = int(datetime.fromisoformat("2026-11-01T00:00:00+00:00").timestamp())


def prefix(module, item):
    def twox128(name):
        return b"".join(xxhash.xxh64(name, seed=seed).intdigest().to_bytes(8, "little") for seed in range(2))

    return "0x" + (twox128(module) + twox128(item)).hex()


def collect(cache):
    with requests.Session() as session:

        def rpc(method, params):
            r = session.post(
                "https://archive.chain.opentensor.ai",
                json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
                timeout=20,
            )
            r.raise_for_status()
            return r.json()["result"]

        h = rpc("chain_getBlockHash", [BLOCK])

        def read(key):
            raw = rpc("state_getStorage", [key, h])
            return int.from_bytes(bytes.fromhex(raw[2:]), "little") if raw else None

        assert read(prefix("Timestamp", "Now")) == TIME * 1000
        subnet = (50).to_bytes(2, "little")
        options = [subnet, xxhash.xxh64(subnet).intdigest().to_bytes(8, "little") + subnet]
        values = [read(prefix("SubtensorModule", "Burn") + suffix.hex()) for suffix in options]
        (fee,) = [v / 1e9 for v in values if v is not None]
        meta = bytes.fromhex(rpc("state_getMetadata", [h])[2:])
        assert b"CollateralLockShare" in meta
        collateral_values = [
            read(prefix("SubtensorModule", "CollateralLockShare") + suffix.hex()) for suffix in options
        ]
        collateral = next((v for v in collateral_values if v is not None), 0) / 65535
        r = session.get(
            "https://api.binance.com/api/v3/klines",
            params={"symbol": "TAOUSDT", "interval": "1m", "startTime": TIME * 1000, "limit": 1},
            timeout=15,
        )
        r.raise_for_status()
        (row,) = r.json()
        assert row[0] == TIME * 1000
        result = {
            "block": BLOCK,
            "hash": h,
            "unix": TIME,
            "tao": fee,
            "tao_usdt": float(row[1]),
            "usdt": fee * float(row[1]),
            "burn_storage_key": prefix("SubtensorModule", "Burn")
            + options[next(i for i, v in enumerate(values) if v is not None)].hex(),
            "collateral_lock_share": collateral,
            "permanently_burned_usdt": fee * float(row[1]) * (1 - collateral),
        }
        print(result)
        (cache / "fee.json").write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("cache", type=Path)
    collect(p.parse_args().cache)
