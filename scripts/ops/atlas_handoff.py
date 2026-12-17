"""Warm two staged ATLAS listeners and return nginx to its original port.

Run from the root-only release kit after verifying the images, environment,
rollback copy, SQL backups and Compose configuration. No container deletion.
"""
from __future__ import annotations

import json
import re
import secrets
import subprocess
import time
import urllib.request
from pathlib import Path

from gaia_handoff import (
    _rollout_lock, legacy_lock, locked, require, run, running, wait,
)


class Traffic:
    """Select an already configured nginx upstream without closing keepalives."""

    flag = Path("/run/nginx-pq/atlas-handoff.bridge")

    @classmethod
    def verify_mount(cls):
        # The production nginx service runs in Docker. Its /run is distinct
        # from the host /run, even though its network namespace is shared.
        pid = run("docker", "inspect", "--type", "container", "--format",
                  "{{.State.Pid}}", "nginx-pq")
        require(pid.isdecimal() and int(pid) > 0, "nginx-pq is not running")
        runtime = cls.flag.parent
        st = runtime.stat()
        require(runtime.resolve() == runtime and st.st_uid == 0 and not st.st_mode & 0o022,
                "unsafe nginx runtime directory")
        require(runtime.samefile(Path("/proc") / pid / "root/run"), "wrong nginx runtime mount")

    def __init__(self, site, expected):
        self.site = site
        self.expected = expected
        self.token = secrets.token_bytes(16)
        for part in (b"upstream atlas_app { server 127.0.0.1:9330;",
                     b"upstream atlas_bridge { server 127.0.0.1:19330;",
                     b"set $atlas_backend atlas_app;",
                     b"if (-f /run/atlas-handoff.bridge) { set $atlas_backend atlas_bridge; }"):
            require(expected.count(part) == 1, "unexpected ATLAS site")
        require(expected.count(b"proxy_pass http://$atlas_backend;") == 3,
                "incomplete ATLAS routing")
        require(self.current() == 9330, "unfinished ATLAS transfer")

    def current(self):
        require(self.site.read_bytes() == self.expected, "ATLAS site changed")
        require(not self.flag.is_symlink(), "unexpected selector symlink")
        if not self.flag.exists():
            return 9330
        require(self.flag.is_file() and self.flag.read_bytes() == self.token,
                "foreign ATLAS selector")
        return 19330

    def switch(self, src, dst):
        require({src, dst} == {9330, 19330} and self.current() == src, "unexpected source")
        if dst == 19330:
            with self.flag.open("xb") as f:
                f.write(self.token)
        else:
            # Remove only the ephemeral flag created by this invocation.
            self.flag.unlink()
        require(self.current() == dst, "selector did not change")


def inspect(ident, directory, port):
    require(re.fullmatch("[0-9a-f]{64}", ident), "full container ID required")
    c = json.loads(run("docker", "inspect", "--type", "container", ident))[0]
    require(c["Id"] == ident and c["RestartCount"] == 0, "container changed or restarted")
    require(c["HostConfig"]["PortBindings"] == {
        "9330/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(port)}]
    }, "unexpected ATLAS port mapping")
    mounts = c["Mounts"]
    require(len(mounts) == 1 and mounts[0]["Source"] == str(directory)
            and mounts[0]["Destination"] == "/data" and mounts[0]["RW"], "wrong ATLAS volume")
    require("ATLAS_SIGNING_KEY_PATH=/data/atlas_signing_key" in c["Config"]["Env"]
            and "atlas.main:app" in " ".join(c["Config"]["Cmd"]), "wrong ATLAS entrypoint")
    return c["State"]


def get(port, path):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=4) as response:
        return json.load(response), response.headers.get("X-Atlas-Standby")


def healthy(row, stations):
    return (row.get("service") == "atlas" and row.get("status") == "ok" and row.get("ok") is True
            and row.get("stale") is False and row.get("stations") == stations and row.get("poll_count", 0) > 0)


def available(port, stations):
    try:
        row, marker = get(port, "/health")
        return marker is None and healthy(row, stations)
    except (OSError, ValueError):
        return False


def inventory(snap):
    stations = snap["stations"]
    ids = {x["id"] for x in stations}
    require(len(ids) == len(stations), "duplicate station")
    return ids, set(snap["layers"])


def warmed(port, expected):
    try:
        row, marker = get(port, "/ready")
        if not healthy(row, len(expected[0])):
            return None
        snap, confirmation = get(port, "/api/v1/snapshot")
    except (OSError, ValueError):
        return None
    require(re.fullmatch("[0-9a-f]{24}", marker or "") and confirmation == marker,
            "standby lost its marker")
    require(inventory(snap) == expected, "ATLAS inventory changed")
    if snap.get("stale") is not False or snap.get("status") != "ok":
        return None
    pins = {x["id"]: x for x in snap["stations"]}
    for device in ("gnss-ga-01", "usdm-01"):
        pin = pins[device]
        if not (pin.get("online") and pin.get("has_reading") and pin.get("hotspot_count", 0) > 0):
            return None
    if pins["gnss-ga-01"].get("inventory_total") != pins["gnss-ga-01"]["hotspot_count"]:
        return None
    return marker


def routed(marker):
    try:
        headers = run("curl", "--silent", "--fail", "--noproxy", "*", "--max-time", "2",
                      "--resolve", "atlas.modelmarket.dev:443:127.0.0.1",
                      "-D", "-", "-o", "/dev/null", "https://atlas.modelmarket.dev/ready")
    except subprocess.CalledProcessError:
        return False
    return any(line.lower() == f"x-atlas-standby: {marker}" for line in headers.splitlines())


def stop(ident):
    # The released image uses a shell as PID 1. Signal its single uvicorn
    # after Docker begins stopping, so the restart policy stays disabled.
    code = """import os, signal, sys, time
from pathlib import Path
assert Path('/proc/1/comm').read_text().strip() == 'sh'
matches = [q for q in Path('/proc').glob('[0-9]*') if (q/'comm').is_file()
           and (q/'comm').read_text().strip() == 'uvicorn'
           and b'atlas.main:app' in (q/'cmdline').read_bytes().split(b'\\0')]
assert len(matches) == 1
q = matches[0]
if 'wait' in sys.argv:
    time.sleep(0.5)
    if (q/'comm').is_file() and (q/'comm').read_text().strip() == 'uvicorn':
        os.kill(int(q.name), signal.SIGTERM)
"""
    run("docker", "exec", ident, "python3", "-IB", "-c", code)
    run("docker", "exec", "-d", ident, "python3", "-IB", "-c", code, "wait")
    run("docker", "stop", "-t", "55", ident, timeout=80)


def transfer(old, new, directory, traffic, src, dst, stations, legacy=False):
    require(traffic.current() == src, "site changed before transfer")
    require(inspect(old, directory, src)["Running"] and available(src, stations), "no healthy incumbent")
    require(inspect(new, directory, dst)["Status"] in ("created", "exited"), "candidate not stopped")
    base = inventory(get(src, "/api/v1/snapshot")[0])
    require(len(base[0]) == stations, "unexpected station count")
    if legacy and not locked(directory):
        legacy_lock(old, directory)
    require(locked(directory), "incumbent does not own the volume")
    start = time.monotonic()
    run("docker", "start", new, timeout=60)
    deadline = start + 300
    while True:
        require(inspect(new, directory, dst)["Running"], "standby exited")
        free = int(re.search(r"MemAvailable:\s+(\d+)", Path("/proc/meminfo").read_text())[1])
        require(free > 220_000, "low available memory during overlap")
        marker = warmed(dst, base)
        if marker:
            break
        require(time.monotonic() < deadline, "standby never became ready")
        time.sleep(1)
    require(inspect(old, directory, src)["Running"] and locked(directory), "lost incumbent")
    require(traffic.current() == src, "site changed during warmup")
    warmed_at = time.monotonic()
    traffic.switch(src, dst)
    wait(lambda: routed(marker), 6, "nginx did not select the prepared listener")
    require(warmed(dst, base) == marker and locked(directory), "standby changed")
    draining = time.monotonic()
    stop(old)
    state = inspect(old, directory, src)
    require(state["Status"] == "exited" and state["ExitCode"] in (0, 143)
            and not state["OOMKilled"], "unclean exit")
    wait(lambda: locked(directory) and available(dst, stations), 15, "writer not ready")
    require(inspect(new, directory, dst)["Running"], "replacement exited")
    return dict(from_port=src, to_port=dst, old_exit=state["ExitCode"],
                warm_s=round(warmed_at-start, 3), route_s=round(draining-warmed_at, 3),
                drain_and_activate_s=round(time.monotonic()-draining, 3))


def promote(old, bridge, new, directory, site, expected, stations, *, legacy=False,
            event=print, restart=False):
    require(bridge not in (old, new) and (old == new) == restart, "unexpected instance IDs")
    if not restart:
        require(inspect(new, directory, 9330)["Status"] == "created", "primary not staged")
    require(not restart or inspect(bridge, directory, 19330)["Status"] == "exited",
            "restart requires the stopped bridge")
    with _rollout_lock(site.parent):
        Traffic.verify_mount()
        traffic = Traffic(site, expected)
        results = []
        for source, target, src, dst in (
            (old, bridge, 9330, 19330),
            (bridge, new, 19330, 9330),
        ):
            try:
                result = transfer(source, target, directory, traffic, src, dst,
                                  stations, legacy=legacy and source == old)
            except BaseException:
                # Restore this hop's source. During a failed second warmup
                # the healthy bridge remains in service on the temporary port.
                if running(source) and traffic.current() == dst:
                    traffic.switch(dst, src)
                if running(target):
                    stop(target)
                require(not running(target), "failed candidate still running")
                if not running(source):
                    run("docker", "start", source, timeout=60)
                wait(lambda port=src: available(port, stations), 300, "rollback readiness failed")
                if traffic.current() == dst:
                    traffic.switch(dst, src)
                raise
            results.append(result)
            event(result)
        require(traffic.current() == 9330, "original upstream not restored")
        return results
