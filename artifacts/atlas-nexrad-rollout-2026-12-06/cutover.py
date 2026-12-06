#!/usr/bin/env python3
"""Switch the verified ATLAS image only after sealing its legacy writer's last file."""

import argparse
import fcntl
import hashlib
import json
import os
import sqlite3
import sys
import time
from contextlib import closing
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import quote, urlencode
from urllib.request import urlopen

from pin_compose import pin_compose, restore_compose
from verify_archive import seal_legacy, verify_import

sys.path.insert(0, "/root/atlas-a11y-20261205")
import rollout_container as docker

KIT = Path(__file__).resolve().parent
NAME = "atlas-atlas-1"
OLD_ID = "dcb2c41620a1458632e68fbde18770894c358b08af00d163694f65cb1db2ee27"
OLD_IMAGE = "sha256:e36ad7d10c4ec0eb29ee2f4a71f8f78c972aa24298bc504a31306f8e6145926a"
NEW_IMAGE = "atlas-nexrad-20261206:atlas-atlas-1"
COMPOSE_SHA = "c70a43e506f43e34f28b8abc2753d3b62be9ea9aa03f6f034d43e1ad9f5565ef"
COMPOSE = Path("/root/claudecode/aicom/atlas/docker-compose.yml")
LOOPBACK = "http://127.0.0.1:9330"
PUBLIC = "https://atlas.modelmarket.dev"
HEALTH = LOOPBACK + "/health"
STATUS_URL = "/api/v1/radar/status-history?"
SETTINGS = {
    "ATLAS_STATUS_ARCHIVE_DB_PATH": "/data/status-archive.sqlite3",
    "ATLAS_STATUS_ARCHIVE_DAYS": "730",
    "ATLAS_STATUS_ARCHIVE_MAX_ROWS": "0",
}


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def get_json(url, timeout=15):
    with urlopen(url, timeout=timeout) as response:
        return json.load(response)


def save_json(path, data):
    with path.open("x", encoding="utf-8") as output:
        json.dump(data, output, indent=2)
        output.write("\n")


def status_page(origin, station, start, end, *, limit=1, cursor=None):
    query = {"station_id": station, "start": start, "end": end, "limit": limit}
    if cursor:
        query["cursor"] = cursor
    return get_json(origin + STATUS_URL + urlencode(query))


def utc_label(stamp):
    return stamp.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def data_mount(container):
    return next(m for m in container["Mounts"] if m["Destination"] == "/data")


def verify_runtime(old, new, image_id):
    require(new["Image"] == image_id, "Running image differs from the verified candidate")
    require(new["Config"]["User"] == old["Config"]["User"], "Runtime UID changed")
    require(data_mount(old) == data_mount(new), "Archive volume changed")
    require(set(old["NetworkSettings"]["Networks"]) == set(new["NetworkSettings"]["Networks"]), "Networks changed")
    for key in ("PortBindings", "CapDrop", "SecurityOpt", "RestartPolicy"):
        require(old["HostConfig"][key] == new["HostConfig"][key], f"Runtime policy changed: {key}")
    env = dict(item.split("=", 1) for item in new["Config"]["Env"])
    require(all(env.get(name) == value for name, value in SETTINGS.items()), "Running archive settings differ")
    require(env.get("ATLAS_STATUS_ARCHIVE_PATH") == "/data/status-archive.jsonl", "Legacy path changed")


def wait_for_http_history(sample, timeout=175):
    start = sample["ts"]
    end = utc_label(datetime.fromisoformat(start.replace("Z", "+00:00")) + timedelta(hours=2))
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            first = status_page(LOOPBACK, "KTLX", start, end)
        except (OSError, ValueError):
            time.sleep(2)
            continue
        if first.get("samples"):
            require(first["samples"] == [sample], "Historical row differs via HTTP")
            require(first.get("next_cursor"), "No cursor returned for historical range")
            return start, end
        time.sleep(2)
    raise RuntimeError("Archive search did not become ready")


def verify_public_history(start, end, expected_old, new_sample):
    first = status_page(PUBLIC, "KTLX", start, end)
    require(first["samples"] == [expected_old], "Historical row differs via public route")
    require(first.get("next_cursor"), "Public search returned no cursor")
    second = status_page(PUBLIC, "KTLX", start, end, cursor=first["next_cursor"])
    require(len(second["samples"]) == 1 and second["samples"][0]["ts"] > start, "Public cursor did not advance")
    new = status_page(PUBLIC, new_sample["station_id"], new_sample["ts"], new_sample["ts"])
    require(new["samples"] == [new_sample], "New observation differs via public route")
    return {"station": "KTLX", "first": first["samples"][0]["ts"], "next": second["samples"][0]["ts"],
            "new_station": new_sample["station_id"], "new_sample": new_sample["ts"]}


def wait_for_samples(db_path, imported_rows):
    deadline = time.monotonic() + 675  # One full 600-second tick after startup, with fetch headroom.
    while time.monotonic() < deadline:
        with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True, timeout=4)) as db:
            if db.execute("SELECT 1 FROM status_samples WHERE id > ? LIMIT 1", (imported_rows,)).fetchone():
                return
        time.sleep(8)
    raise RuntimeError("Normal sampler wrote no fresh station observations")


def run(dry):
    old = docker.api("GET", f"/containers/{NAME}/json")
    require(old["Id"] == OLD_ID and old["Image"] == OLD_IMAGE and old["State"]["Running"], "Running ATLAS changed since preflight")
    require(not docker.borrowers(old), "Unexpected container shares the ATLAS network namespace")
    mount = data_mount(old)
    require(mount.get("Name") == "atlas_atlas_data" and mount["RW"], "Unexpected ATLAS data volume")
    for entry in docker.api("GET", "/containers/json"):
        if entry["Id"] != OLD_ID:
            require(all(other.get("Name") != mount["Name"] or not other.get("RW") for other in entry["Mounts"]),
                    "Another active container can write the ATLAS volume")
    volume = Path(mount["Source"])
    legacy = volume / "status-archive.jsonl"
    db_path = volume / "status-archive.sqlite3"
    require(not db_path.exists(), "Archive target already exists, preserve it and inspect before retrying")
    free = os.statvfs(volume)
    require(free.f_bavail * free.f_frsize > 4_000_000_000, "Insufficient archive migration space")
    require(hashlib.sha256(COMPOSE.read_bytes()).hexdigest() == COMPOSE_SHA, "Compose pin changed since preflight")
    docker.health(HEALTH, 5)
    old_key = get_json(LOOPBACK + "/.well-known/ai-market.json")["signer_public_key"]
    require(old_key and get_json(PUBLIC + "/.well-known/ai-market.json")["signer_public_key"] == old_key,
            "The public site differs from the active provider before deployment")
    image_id = docker.api("GET", f"/images/{NEW_IMAGE}/json")["Id"]
    config = docker.create_body(old)
    docker.rebase(config, docker.api("GET", f"/images/{OLD_IMAGE}/json"), NEW_IMAGE)
    docker.apply_settings(config, [f"{name}={value}" for name, value in SETTINGS.items()])
    if dry:
        meta = seal_legacy(legacy)
        print(json.dumps({"dry_run": True, "image_id": image_id, "old_cutoff_hint": meta["last_sample_at"],
                          "rows_visible_before_cutover": meta["row_count"], "data_volume": mount["Name"],
                          "free_bytes": free.f_bavail * free.f_frsize, "public_identity_matches": True}))
        return

    stamp = str(time.time_ns())
    unit = {"info": old, "name": NAME, "candidate": f"{NAME}-candidate-{stamp}",
            "previous": f"{NAME}-security-prev-{stamp}", "body": config}
    # The only copy of inspect output containing service credentials stays mode 0600 on the host.
    save_json(KIT / f"inspect-before-{stamp}.json", old)
    did_pin = False
    try:
        created = docker.api("POST", "/containers/create?name=" + quote(unit["candidate"]), config)
        unit["created"] = created["Id"]
        docker.api("POST", f"/containers/{OLD_ID}/stop?t=30")
        unit["stopped"] = True
        stopped_at = utc_label(datetime.now(timezone.utc))
        require(not docker.api("GET", f"/containers/{OLD_ID}/json")["State"]["Running"], "Old writer is still running")
        sealed = seal_legacy(legacy)
        save_json(KIT / "cutoff.json", sealed)
        print(json.dumps({"stage": "legacy-sealed", "stopped_at": stopped_at,
                          "rows": sealed["row_count"], "first": sealed["first_sample_at"],
                          "last": sealed["last_sample_at"], "raw_sha256": sealed["raw_sha256"]}), flush=True)
        docker.api("POST", f"/containers/{OLD_ID}/rename?name={unit['previous']}")
        unit["renamed"] = True
        docker.api("POST", f"/containers/{unit['created']}/rename?name={NAME}")
        unit["named"] = True
        docker.api("POST", f"/containers/{unit['created']}/start")
        docker.health(HEALTH, 90)
        ready_start, ready_end = wait_for_http_history(sealed["oldest_ktlx_sample"])
        print(json.dumps({"stage": "historical-http-ready", "sample": ready_start}), flush=True)
        wait_for_samples(db_path, sealed["row_count"])
        checked = verify_import(db_path, sealed)
        require(checked.get("new_station_sample"), "Sampler did not record an actual radar station")
        require(checked["first_new_at"] >= stopped_at and checked["first_new_at"] > sealed["last_sample_at"],
                "New observations do not follow the stopped writer")
        unchanged = hashlib.sha256()
        with legacy.open("rb") as old_stream:
            for block in iter(lambda: old_stream.read(1024 * 1024), b""):
                unchanged.update(block)
        require(unchanged.hexdigest() == sealed["raw_sha256"], "Legacy JSONL changed after cutover")
        verify_runtime(old, docker.api("GET", f"/containers/{NAME}/json"), image_id)
        require(get_json(PUBLIC + "/.well-known/ai-market.json")["signer_public_key"] == old_key,
                "ATLAS public signing identity changed")
        public = verify_public_history(ready_start, ready_end, sealed["oldest_ktlx_sample"], checked["new_station_sample"])
        compose = pin_compose(KIT, NEW_IMAGE, COMPOSE_SHA)
        did_pin = True
        receipt = {"image": NEW_IMAGE, "image_id": image_id, "archive_env": SETTINGS,
                   "stopped_old_at": stopped_at, "legacy": sealed, "archive": checked,
                   "public_http": public, "signer_unchanged": True, "retained_volume": mount["Name"],
                   "rollback_container": unit["previous"], "compose": compose}
        save_json(KIT / "verified.json", receipt)
    except BaseException:
        if did_pin:
            try:
                restore_compose(KIT)
            except Exception as error:
                print(f"Compose restoration needs intervention: {error}", file=sys.stderr, flush=True)
        errors = docker.rollback([unit], [HEALTH], stamp)
        print(json.dumps({"rolled_back": not errors, "rollback_errors": errors}), file=sys.stderr, flush=True)
        raise

    # Keep a stopped rollback container with its original image and mounts, detached from Compose.
    detached = docker.detach_from_compose(docker.Run(False), [unit])
    receipt["rollback_keeper"] = detached
    print(json.dumps(receipt), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    if args.dry_run:
        run(True)
    else:
        with (KIT / "cutover.lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            run(False)
