"""One GAIA traffic transfer between two verified local Docker containers.

The caller supplies immutable IDs, the incumbent's local volume directory, and
the exact nginx site bytes read during preflight. There is no request replay.
The release driver owns image/config checks, snapshots, names and rollback.
"""
from __future__ import annotations

import fcntl
import json
import os
import re
import subprocess
import tempfile
import time
import urllib.request
from contextlib import contextmanager


def run(*cmd, timeout=30):
    return subprocess.check_output(cmd, timeout=timeout, text=True, stderr=subprocess.DEVNULL).strip()


def require(value, message):
    if not value:
        raise RuntimeError(message)


def wait(check, seconds, message):
    deadline = time.monotonic() + seconds
    while not check():
        require(time.monotonic() < deadline, message)
        time.sleep(0.08)


def route(data, src, dst):
    require({src, dst} == {9320, 19320}, "unexpected GAIA port")
    pattern = rb"(?m)^(\s*upstream\s+gaia_backend\s*\{\s*server\s+127\.0\.0\.1:)" + str(src).encode() + rb"(?=;)"
    updated, count = re.subn(pattern, lambda m: m[1] + str(dst).encode(), data)
    require(count == 1, "expected exactly one GAIA upstream")
    return updated


def install(path, expected, replacement):
    require(path.resolve() == path and path.is_file(), "site must be a regular file")
    stat = path.stat()
    require(stat.st_nlink == 1 and path.read_bytes() == expected, "site changed during rollout")
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".gaia-", delete=False) as out:
        os.fchown(out.fileno(), stat.st_uid, stat.st_gid)
        os.fchmod(out.fileno(), stat.st_mode & 0o777)
        out.write(replacement)
        out.flush()
        os.fsync(out.fileno())
    require(path.read_bytes() == expected, "site edited concurrently")
    os.replace(out.name, path)


def reload_site(site, before, after):
    install(site, before, after)
    try:
        run("nginx", "-t")
        run("systemctl", "reload", "nginx")
    except BaseException:
        install(site, after, before)
        run("nginx", "-t")
        run("systemctl", "reload", "nginx")
        raise


def locked(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return False
    except BlockingIOError:
        return True
    finally:
        os.close(fd)


def inspect(ident, directory, port, incumbent=None):
    require(re.fullmatch("[0-9a-f]{64}", ident), "full container ID required")
    c = json.loads(run("docker", "inspect", "--type", "container", ident))[0]
    # Only the original process may have a previously audited restart.
    # Pin its start time too, including the final inspection after stop.
    stable = (c["RestartCount"] == 0 if incumbent is None else
              incumbent == (ident, c["RestartCount"], c["State"]["StartedAt"]))
    require(c["Id"] == ident and stable, "container changed or restarted")
    require(c["HostConfig"]["PortBindings"] == {
        "9320/tcp": [{"HostIp": "127.0.0.1", "HostPort": str(port)}]
    }, "unexpected GAIA port mapping")
    mounts = c["Mounts"]
    require(len(mounts) == 1 and mounts[0]["Source"] == str(directory)
            and mounts[0]["Destination"] == "/data" and mounts[0]["RW"], "wrong GAIA volume")
    require("ORACLE_DATA_DIR=/data" in c["Config"]["Env"]
            and c["Config"]["Cmd"] == ["python", "-m", "gaia.main"], "wrong entrypoint")
    return c["State"]


def legacy_lock(ident, directory):
    # First migration only. The lock belongs to a process in the old PID
    # namespace, so a failed SSH connection cannot grant the standby access.
    require(not locked(directory), "unexpected existing lock")
    code = ("import os,fcntl,signal; fd=os.open('/data',os.O_RDONLY|os.O_DIRECTORY);"
            "fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);signal.pause()")
    run("docker", "exec", "-d", ident, "python", "-IB", "-c", code)
    wait(lambda: locked(directory), 5, "legacy process did not acquire the volume")


def probe(port):
    with urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=1) as response:
        return json.load(response), response.headers.get("X-Gaia-Standby")


def health(port):
    return probe(port)[0]


def same_fleet(row, baseline):
    """A release may change the version in /health. Every other member must equal the incumbent's."""
    return isinstance(row, dict) and {**row, "version": None} == {**baseline, "version": None}


def serving(port, baseline):
    try:
        return probe(port) == (baseline, None)
    except (OSError, ValueError):
        return False


def routed(marker):
    # The per-process marker distinguishes a successful reload from another
    # 200 on an old worker. Never trust a client-supplied request header.
    try:
        headers = run("curl", "--silent", "--fail", "--noproxy", "*", "--max-time", "1",
                      "--resolve", "iot.modelmarket.dev:443:127.0.0.1",
                      "-D", "-", "-o", "/dev/null", "https://iot.modelmarket.dev/health")
    except subprocess.CalledProcessError:
        return False
    return any(line.lower() == f"x-gaia-standby: {marker}" for line in headers.splitlines())


def transfer(old, new, directory, site, expected, src, dst, devices, *, legacy=False, incumbent=None):
    """Warm the staged instance, route traffic, drain and transfer ownership."""
    updated = route(expected, src, dst)
    require(site.read_bytes() == expected, "nginx drift")
    require(inspect(old, directory, src, incumbent)["Running"], "no incumbent")
    require(inspect(new, directory, dst)["Status"] == "created", "candidate already used")
    baseline = health(src)
    require(baseline["devices"] == devices and baseline["status"] == "ok", "unexpected fleet")
    if legacy:
        legacy_lock(old, directory)
    require(locked(directory), "incumbent does not own the volume")
    start = time.monotonic()
    fresh = {}
    run("docker", "start", new, timeout=60)

    def listening():
        require(inspect(new, directory, dst)["Running"], "standby exited")
        try:
            row, marker = probe(dst)
        except (OSError, ValueError):
            return False
        require(same_fleet(row, baseline) and re.fullmatch("[0-9a-f]{24}", marker or ""),
                "standby health or marker mismatch")
        fresh.update(row)
        return True

    deadline = start + 420
    while not listening():
        require(time.monotonic() < deadline, "standby did not finish fleet validation")
        time.sleep(2)
    require(inspect(old, directory, src, incumbent)["Running"] and locked(directory), "lost incumbent")
    require(serving(src, baseline), "incumbent preflight failed")
    row, marker = probe(dst)
    require(row == fresh and re.fullmatch("[0-9a-f]{24}", marker or ""), "standby lost")
    require(site.read_bytes() == expected, "nginx site changed during warmup")
    warmed = time.monotonic()
    reload_site(site, expected, updated)
    try:
        wait(lambda: routed(marker), 4, "new nginx workers did not reach standby")
        require(inspect(new, directory, dst)["Running"] and locked(directory)
                and probe(dst) == (fresh, marker), "standby lost")
    except BaseException:
        reload_site(site, updated, expected)
        raise
    draining = time.monotonic()
    run("docker", "stop", "-t", "75", old, timeout=95)
    exited = inspect(old, directory, src, incumbent)
    require(exited["Status"] == "exited" and exited["ExitCode"] in (0, 143)
            and not exited["OOMKilled"], "unclean exit")
    wait(lambda: serving(dst, fresh) and locked(directory), 15, "new owner not healthy")
    require(inspect(new, directory, dst)["Running"], "replacement exited")
    end = time.monotonic()
    return {
        "warm_s": round(warmed - start, 3), "reload_s": round(draining - warmed, 3),
        "drain_and_activate_s": round(end - draining, 3), "standby_health": 200,
        "old_exit": exited["ExitCode"], "from_port": src, "to_port": dst,
        "from_version": baseline.get("version"), "to_version": fresh.get("version"),
    }


def promote(old, bridge, new, directory, site, expected, devices, *, legacy=False, event=print,
            incumbent=None):
    """Serve the verified image on a temporary port, then restore port 9320.

    Both destinations are staged and verified by the release kit. The bridge
    has no Compose labels or restart policy. Never remove a container here.
    """
    temporary = route(expected, 9320, 19320)
    require(route(temporary, 19320, 9320) == expected, "irreversible upstream edit")
    require(len({old, bridge, new}) == 3, "three distinct instances required")
    require(inspect(new, directory, 9320)["Status"] == "created", "primary not staged")
    with _rollout_lock(site.parent):
        results = []
        for source, target, original, src, dst in (
            (old, bridge, expected, 9320, 19320),
            (bridge, new, temporary, 19320, 9320),
        ):
            try:
                result = transfer(source, target, directory, site, original, src, dst,
                                  devices, legacy=legacy and source == old,
                                  incumbent=incumbent if source == old else None)
                results.append(result)
                event(result)
            except BaseException:
                # The previous listener remains the rollback target for this
                # hop. Do not start it alongside an active replacement.
                if site.read_bytes() == route(original, src, dst):
                    reload_site(site, route(original, src, dst), original)
                if running(target):
                    run("docker", "stop", "-t", "75", target, timeout=95)
                require(not running(target), "replacement did not stop")
                if not running(source):
                    run("docker", "start", source, timeout=60)
                wait(lambda port=src: available(port, devices), 420, "rollback readiness failed")
                raise
        require(site.read_bytes() == expected, "original upstream not restored")
        return results


def running(container):
    return run("docker", "inspect", "--type", "container", "--format",
               "{{.State.Running}}", container) == "true"


def available(port, devices):
    try:
        row, marker = probe(port)
        return marker is None and row["status"] == "ok" and row["devices"] == devices
    except (OSError, ValueError, KeyError):
        return False


@contextmanager
def _rollout_lock(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        os.close(fd)
