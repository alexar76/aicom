#!/usr/bin/env python3
"""Publish the ATLAS NEXRAD timeline without migrating the active SQLite archive."""

import argparse
import fcntl
import hashlib
import json
import os
import sqlite3
import sys
import time
from contextlib import closing
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

sys.path.insert(0, "/root/atlas-a11y-20261205")
import rollout_container as docker
sys.path.insert(0, "/root/atlas-nexrad-20261206")
from pin_compose import pin_compose, restore_compose

KIT = Path(__file__).resolve().parent
NAME = "atlas-atlas-1"
ACTIVE_ID = "627b2d45fd3d976039487450b7b683c75a05d6110626aeda46867c2bed66a319"
BASE_IMAGE = "sha256:b124d263d6a3b74ac956cbba0e15f17a114db27287c3ab3c46f8e20c376437b7"
NEW_IMAGE = "atlas-nexrad-history-20261206:atlas-atlas-1"
COMPOSE = Path("/root/claudecode/aicom/atlas/docker-compose.yml")
COMPOSE_SHA = "1f78d7a8d0030e8547e73ca90e7fa675518234ad841eb735ffadbc595b33eeba"
LOOPBACK = "http://127.0.0.1:9330"
PUBLIC = "https://atlas.modelmarket.dev"
HEALTH = LOOPBACK + "/health"
SIGNER_PATH = "/.well-known/ai-market.json"
PERIOD = urlencode({"station_id": "KTLX", "start": "2026-10-01T08:57:00Z", "end": "2026-10-01T10:14:00Z"})
HISTORY_PATH = "/api/v1/radar/status-history?" + PERIOD
TIMELINE_PATH = "/api/v1/radar/status-timeline?" + PERIOD
GAP_START = "2026-10-01T09:32:56Z"
GAP_END = "2026-10-01T09:53:56Z"
ASSET = "/assets/radar-history.js?v=20261206a"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


def fetch(url, timeout=20):
    with urlopen(url, timeout=timeout) as response:
        return response.read()


def get_json(url):
    return json.loads(fetch(url))


def save_json(path, data):
    with path.open("x", encoding="utf-8") as output:
        json.dump(data, output, indent=2)
        output.write("\n")


def archive_mount(container):
    mount = next(m for m in container["Mounts"] if m["Destination"] == "/data")
    require(mount.get("Name") == "atlas_atlas_data" and mount["RW"], "Unexpected ATLAS volume")
    return mount


def archive_stats(mount):
    db_path = Path(mount["Source"]) / "status-archive.sqlite3"
    with closing(sqlite3.connect(db_path.as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
        db.execute("BEGIN")
        samples = db.execute("SELECT sample_count FROM status_layers WHERE layer = 'radar'").fetchone()[0]
        start = db.execute("SELECT MIN(ts) FROM status_samples WHERE layer = 'radar'").fetchone()[0]
        version = db.execute("PRAGMA user_version").fetchone()[0]
    return {"inode": db_path.stat().st_ino, "samples": samples, "earliest_us": start, "schema_version": version}


def archive_env(container):
    names = ("ATLAS_STATUS_ARCHIVE_DB_PATH", "ATLAS_STATUS_ARCHIVE_DAYS", "ATLAS_STATUS_ARCHIVE_MAX_ROWS",
             "ATLAS_STATUS_ARCHIVE_PATH", "ATLAS_STATUS_ARCHIVE_INTERVAL_S", "ATLAS_STATUS_ARCHIVE")
    settings = dict(item.split("=", 1) for item in container["Config"]["Env"])
    expected = ("/data/status-archive.sqlite3", "730", "0", "/data/status-archive.jsonl", "600", "1")
    result = {key: settings.get(key) for key in names}
    require(tuple(result.values()) == expected, "Expected the existing two-year archive and 10-minute sampler")
    return result


def verify_timeline(origin):
    timeline = get_json(origin + TIMELINE_PATH)
    require(timeline["station_id"] == "KTLX" and timeline["sample_count"] == 6, "KTLX timeline count differs")
    require(timeline["mode"] == "segments", "Expected exact timeline segments")
    require([entry["state"] for entry in timeline["segments"]] == ["operational", "gap", "operational"],
            "KTLX states around the documented gap differ")
    gap = timeline["segments"][1]
    require(gap["start"] == GAP_START and gap["end"] == GAP_END and timeline["totals_ms"]["gap"] == 1_260_000,
            "Expected the archived 21-minute KTLX gap")
    return timeline


def run(dry):
    old = docker.api("GET", f"/containers/{NAME}/json")
    require(old["Id"] == ACTIVE_ID and old["Image"] == BASE_IMAGE and old["State"]["Running"],
            "Running image changed since preflight")
    require(not docker.borrowers(old), "Another container shares the network namespace")
    require(hashlib.sha256(COMPOSE.read_bytes()).hexdigest() == COMPOSE_SHA, "Compose changed since preflight")
    volume = archive_mount(old)
    old_archive = archive_stats(volume)
    require(old_archive["schema_version"] == 1 and old_archive["samples"] >= 1_502_370,
            "Existing archive is incomplete")
    settings = archive_env(old)
    docker.health(HEALTH, 5)
    identity = get_json(LOOPBACK + SIGNER_PATH)["signer_public_key"]
    require(identity and get_json(PUBLIC + SIGNER_PATH)["signer_public_key"] == identity,
            "Public provider identity differs before cutover")
    old_rows = get_json(PUBLIC + HISTORY_PATH)
    require(old_rows["sample_count"] == 6, "Public KTLX history changed before cutover")
    image_id = docker.api("GET", f"/images/{NEW_IMAGE}/json")["Id"]
    config = docker.create_body(old)
    docker.rebase(config, docker.api("GET", f"/images/{BASE_IMAGE}/json"), NEW_IMAGE)
    if dry:
        print(json.dumps({"dry_run": True, "image_id": image_id, "archive": old_archive,
                          "archive_env": settings, "public_history_samples": old_rows["sample_count"]}), flush=True)
        return

    stamp = str(time.time_ns())
    unit = {"info": old, "name": NAME, "candidate": f"{NAME}-candidate-{stamp}",
            "previous": f"{NAME}-security-prev-{stamp}", "body": config}
    save_json(KIT / f"inspect-before-{stamp}.json", old)
    pinned = False
    try:
        docker.forward(docker.Run(False), [unit], [HEALTH])
        new = docker.api("GET", f"/containers/{NAME}/json")
        require(new["Image"] == image_id and new["Config"]["User"] == old["Config"]["User"], "Runtime changed")
        require(archive_mount(new) == volume and archive_env(new) == settings, "Archive or its settings changed")
        require(set(old["NetworkSettings"]["Networks"]) == set(new["NetworkSettings"]["Networks"]), "Networks changed")
        for key in ("PortBindings", "CapDrop", "SecurityOpt", "RestartPolicy"):
            require(old["HostConfig"][key] == new["HostConfig"][key], f"Runtime policy changed: {key}")
        local_timeline = verify_timeline(LOOPBACK)
        require(verify_timeline(PUBLIC) == local_timeline, "Public and loopback timelines differ")
        require(get_json(PUBLIC + HISTORY_PATH) == old_rows, "Public raw KTLX history changed")
        require(get_json(PUBLIC + SIGNER_PATH)["signer_public_key"] == identity, "Public signing identity changed")
        page = fetch(PUBLIC + "/?layers=radar&lang=ru&atlas-release=nexrad-history-20261206")
        require(b'id="radar-history"' in page and ASSET.encode() in page, "Public map HTML does not load the timeline")
        expected_asset = next(line.rsplit(' ', 1)[1] for line in (KIT / "image-files.sha256").read_text().splitlines()
                              if line.startswith("/app/atlas/_static/assets/radar-history.js "))
        require(hashlib.sha256(fetch(PUBLIC + ASSET)).hexdigest() == expected_asset, "Public timeline JavaScript differs")
        after = archive_stats(volume)
        require(after["inode"] == old_archive["inode"] and after["schema_version"] == old_archive["schema_version"],
                "Archive database was replaced")
        require(after["samples"] >= old_archive["samples"] and after["earliest_us"] == old_archive["earliest_us"],
                "Archive lost its historical extent")
        docker.settled(NAME, timeout=75)
        compose = pin_compose(KIT, NEW_IMAGE, COMPOSE_SHA)
        pinned = True
        receipt = {"image": NEW_IMAGE, "image_id": image_id, "archive_before": old_archive, "archive_after": after,
                   "archive_env": settings, "timeline": local_timeline, "public_asset_sha256": expected_asset,
                   "signer_unchanged": True, "compose": compose, "rollback_container": unit["previous"]}
        save_json(KIT / "verified.json", receipt)
    except BaseException:
        if pinned:
            try:
                restore_compose(KIT)
            except Exception as error:
                print(f"Compose restoration needs intervention: {error}", file=sys.stderr, flush=True)
        errors = docker.rollback([unit], [HEALTH], stamp)
        print(json.dumps({"rolled_back": not errors, "rollback_errors": errors}), file=sys.stderr, flush=True)
        raise

    receipt["rollback_keeper"] = docker.detach_from_compose(docker.Run(False), [unit])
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
