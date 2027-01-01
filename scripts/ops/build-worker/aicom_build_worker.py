#!/usr/bin/env python3
"""AICOM build worker: runs the factory's generated code, one throw-away gVisor container per command.

The factory (uid 10001, in its container) reaches this root service through one Unix socket and can
ask for exactly one thing: "run this command in a sandbox that sees this product's directory". The
image, runtime, limits, mounts and network are fixed here. A request cannot name a host path, a
volume, a capability or an image, so a factory that has been taken over gains a sandbox, not the host.

What a job gets
  * its own gVisor kernel, uid 10001, no capabilities, read-only system, limits on memory, CPU and
    processes, and the first place in line when the host runs out of memory;
  * one directory: the product's, at the path it has in the factory. Changes reach the disk only for
    installs, builds and migrations (``keep_writes``); tests and servers work on a throw-away view;
  * no network but an HTTPS proxy in this process with a short list of hosts. The host itself, other
    jobs, the factory and private addresses are not reachable.

After a job that could write, links that lead out of the product directory and special files are
removed: the factory reads that directory later, with its own rights.

Protocol: one JSON line per connection, answers as JSON lines. See README.md.
"""
from __future__ import annotations

import base64
import contextlib
import ipaddress
import json
import logging
import os
import re
import select
import signal
import socket
import stat
import struct
import subprocess
import sys
import threading
import time
from collections import deque
from pathlib import Path, PurePosixPath

SO_PEERCRED = getattr(socket, "SO_PEERCRED", 17)  # Linux only; the tests also run on a Mac
log = logging.getLogger("aicom-build-worker")
VERSION = 1
LABEL = "aicom.isolated-job"
NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}")
STARTED = b"\x00aicom-job-started\n"
RELAY_PORT = 39000
MAX_REQUEST = 8 * 1024 * 1024
MAX_OUTPUT = 4 * 1024 * 1024
GIB = 1024 ** 3

DEFAULTS = {
    "socket": "/var/lib/aicom-build-worker/sock/worker.sock",
    "pins": "/run/aicom-build-worker/mnt",
    "data_host": "/root/claudecode/aicom/data",
    "data_container": "/app/data",
    "image": "aicom-build-job:current",
    "runtime_keep": "runsc-job",
    "runtime_discard": "runsc-job-discard",
    "network": "aicom-jobs",
    "bridge": "br-aicomjobs",
    "subnet": "10.213.7.0/24",
    "gateway": "10.213.7.1",
    "proxy_port": 3128,
    "allowed_uids": [10001],
    # Exact host names; a leading dot allows the subdomains. Port 443 only.
    "hosts_install": ["registry.npmjs.org", "pypi.org", "files.pythonhosted.org"],
    "hosts_run": ["modelmarket.dev", "atlas.modelmarket.dev", "mainnet.base.org",
                  "fonts.googleapis.com", "fonts.gstatic.com"],
    "disk_floor_bytes": 4 * GIB,
    "disk_growth_bytes": int(2.5 * GIB),
    "egress_bytes": int(1.5 * GIB),
    # memory: the container's limit. need: how much the host must have free before the job starts.
    "classes": {
        "build": {"slots": 1, "memory_mb": 1536, "need_mb": 900, "cpus": "2", "max_seconds": 1800},
        "check": {"slots": 2, "memory_mb": 768, "need_mb": 400, "cpus": "1", "max_seconds": 1800},
        "serve": {"slots": 4, "memory_mb": 512, "need_mb": 350, "cpus": "1", "max_seconds": 21600},
    },
    "memory_wait_seconds": 300,
}


class Refused(Exception):
    """The request is not one this service runs."""


class Gone(Exception):
    """The factory closed the connection or asked to stop."""


def load_config(path: str | None) -> dict:
    config = json.loads(json.dumps(DEFAULTS))
    if path:
        given = json.loads(Path(path).read_text())
        unknown = set(given) - set(config)
        if unknown:
            raise SystemExit(f"unknown settings: {sorted(unknown)}")
        for name, limits in given.pop("classes", {}).items():
            config["classes"][name].update(limits)
        config.update(given)
    return config


def docker(*args: str, check: bool = True, timeout: float = 60) -> str:
    done = subprocess.run(["docker", *args], capture_output=True, text=True, timeout=timeout, check=False)
    if check and done.returncode:
        raise RuntimeError(f"docker {args[0]}: {done.stderr.strip()[-400:]}")
    return done.stdout.strip()


# ── The request ───────────────────────────────────────────────────────────────────────────────

def parse_job(spec: dict, config: dict) -> dict:
    """Check a request and reduce it to the few values that vary between jobs."""
    argv, env = spec.get("argv"), spec.get("env") or {}
    if not isinstance(argv, list) or not 0 < len(argv) <= 1024 or not all(isinstance(a, str) for a in argv):
        raise Refused("argv must be a list of strings")
    if not argv[0] or any("\0" in a for a in argv):
        raise Refused("argv holds an empty program or a NUL")
    if not isinstance(env, dict) or len(env) > 512 or not all(
            isinstance(k, str) and isinstance(v, str) and k and "=" not in k and "\0" not in k + v
            for k, v in env.items()):
        raise Refused("env must be a map of strings")
    root = PurePosixPath(str(spec.get("root") or ""))
    base = PurePosixPath(config["data_container"])
    if root.parent not in (base / "code", base / "isolated_work") or not NAME.fullmatch(root.name):
        raise Refused(f"{root} is not a product directory")
    cwd = PurePosixPath(str(spec.get("cwd") or ""))
    if ".." in cwd.parts or not (cwd == root or root in cwd.parents):
        raise Refused(f"working directory {cwd} is outside {root}")
    network = spec.get("network")
    if network not in ("install", "run"):
        raise Refused("network must be install or run")
    port = spec.get("port")
    if port is not None and (type(port) is not int or not 1024 <= port <= 65535 or port == RELAY_PORT):
        raise Refused("port is out of range")
    keep = spec.get("keep_writes") is True
    if keep and port:
        raise Refused("a server may not change the product directory")
    kind = "build" if keep else "serve" if port else "check"
    try:
        seconds = float(spec.get("timeout") or 0)
    except (TypeError, ValueError):
        raise Refused("timeout must be a number") from None
    if not 0 < seconds < float("inf"):
        raise Refused("timeout must be positive")
    return {"argv": argv, "env": env, "root": root, "cwd": cwd, "network": network, "port": port, "keep": keep,
            "kind": kind, "timeout": min(seconds, config["classes"][kind]["max_seconds"])}


# ── The product directory ─────────────────────────────────────────────────────────────────────

def pin_directory(root: PurePosixPath, job_id: str, config: dict) -> Path:
    """Bind-mount the product directory to a path only root can change, and return that path.

    The factory owns its data folder and could swap a directory for a link between a check and
    Docker's mount. Opening every step without following links and mounting the opened directory
    itself leaves nothing to swap.
    """
    fd = os.open(config["data_host"], os.O_RDONLY | os.O_DIRECTORY)
    try:
        for part in (root.parent.name, root.name):
            step = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = step
        target = Path(config["pins"]) / job_id
        target.mkdir(mode=0o700)
        try:
            subprocess.run(["mount", "--bind", f"/proc/{os.getpid()}/fd/{fd}", str(target)],
                           check=True, capture_output=True, timeout=20)
            subprocess.run(["mount", "-o", "remount,bind,nosuid,nodev", str(target)],
                           check=True, capture_output=True, timeout=20)
        except subprocess.CalledProcessError as exc:
            unpin(target)
            raise RuntimeError(f"cannot mount the product directory: {exc.stderr.decode()[-200:]}") from exc
        return target
    except OSError as exc:
        raise Refused(f"cannot open {root}: {exc.strerror}") from exc
    finally:
        os.close(fd)


def unpin(target: Path) -> None:
    if os.path.ismount(target):
        subprocess.run(["umount", str(target)], capture_output=True, timeout=30, check=False)
    if os.path.ismount(target):
        subprocess.run(["umount", "-l", str(target)], capture_output=True, timeout=30, check=False)
    if not os.path.ismount(target):  # never rmtree here: an unmounted pin is an empty directory
        with contextlib.suppress(OSError):
            target.rmdir()


def link_stays_inside(target: str, depth: int, root: str) -> bool:
    """May a link found ``depth`` directories below the product root keep this target?

    ``..`` is accepted only at the front, where it climbs real directories. Later in the path it
    could follow another link out. Every link is judged by this rule, so a path through several
    links stays inside as well.
    """
    parts = PurePosixPath(target).parts
    if target.startswith("/"):
        if ".." in parts:
            return False
        path = PurePosixPath(target)
        return any(path == top or top in path.parents
                   for top in map(PurePosixPath, (root, "/usr", "/app/venv")))
    climb = 0
    while climb < len(parts) and parts[climb] == "..":
        climb += 1
    return ".." not in parts[climb:] and climb <= depth


def sweep(top: Path, root: str, limit: int = 600_000) -> list[str]:
    """Remove links that leave the product and files that are not files. Returns what was removed."""
    removed: list[str] = []
    seen = 0

    def visit(fd: int, rel: str, depth: int) -> None:
        nonlocal seen
        with os.scandir(fd) as entries:
            names = [(e.name, e.stat(follow_symlinks=False).st_mode) for e in entries]
        for name, mode in names:
            seen += 1
            if seen > limit:
                raise RuntimeError(f"more than {limit} files in the product directory")
            path = f"{rel}{name}"
            if stat.S_ISLNK(mode):
                if link_stays_inside(os.readlink(name, dir_fd=fd), depth, root):
                    continue
            elif stat.S_ISREG(mode):
                continue
            elif stat.S_ISDIR(mode):
                if depth >= 200:
                    raise RuntimeError("the product directory is nested too deeply")
                child = os.open(name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
                try:
                    visit(child, f"{path}/", depth + 1)
                finally:
                    os.close(child)
                continue
            os.unlink(name, dir_fd=fd)
            removed.append(path)

    fd = os.open(top, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    sys.setrecursionlimit(5000)
    try:
        visit(fd, "", 0)
    finally:
        os.close(fd)
    return removed


# ── The jobs ──────────────────────────────────────────────────────────────────────────────────

class Tail:
    """Keeps the first part and the end of a stream, so a flood cannot fill memory."""

    def __init__(self, limit: int = MAX_OUTPUT):
        self.head, self.tail, self.half, self.cut = bytearray(), deque(), limit // 2, 0
        self.tail_size = 0

    def add(self, chunk: bytes) -> None:
        room = self.half - len(self.head)
        if room > 0:
            self.head += chunk[:room]
            chunk = chunk[room:]
        if chunk:
            self.tail.append(chunk)
            self.tail_size += len(chunk)
            while self.tail_size - len(self.tail[0]) > self.half:
                gone = len(self.tail.popleft())
                self.tail_size -= gone
                self.cut += gone

    def value(self) -> bytes:
        note = f"\n[isolated worker] {self.cut} bytes of output left out\n".encode() if self.cut else b""
        return bytes(self.head) + note + b"".join(self.tail)


def mem_available_mb() -> int:
    for line in Path("/proc/meminfo").read_text().splitlines():
        if line.startswith("MemAvailable:"):
            return int(line.split()[1]) // 1024
    return 0


class Slots:
    """A counter with a line in front of it: whoever asked first starts first."""

    def __init__(self, count: int):
        self.free, self.line, self.changed = count, deque(), threading.Condition()

    def join(self, who: object) -> None:
        with self.changed:
            self.line.append(who)

    def take(self, who: object, timeout: float) -> bool:
        with self.changed:
            if not self.changed.wait_for(lambda: self.free > 0 and self.line[0] is who, timeout):
                return False
            self.line.popleft()
            self.free -= 1
            self.changed.notify_all()
            return True

    def leave(self, who: object) -> None:
        with self.changed:
            self.line.remove(who)
            self.changed.notify_all()

    def give_back(self) -> None:
        with self.changed:
            self.free += 1
            self.changed.notify_all()


class Worker:
    def __init__(self, config: dict):
        self.config = config
        self.slots = {name: Slots(c["slots"]) for name, c in config["classes"].items()}
        self.jobs: dict[str, Job] = {}
        self.lock = threading.Lock()
        self.start_lock = threading.Lock()
        self.counter = 0

    def next_id(self) -> str:
        with self.lock:
            self.counter += 1
            return f"{int(time.time())}-{self.counter}"

    def by_address(self, address: str) -> Job | None:
        with self.lock:
            return next((j for j in self.jobs.values() if j.address == address), None)

    # one connection ---------------------------------------------------------------------------
    def serve(self, conn: socket.socket) -> None:
        with conn:
            _, uid, _ = struct.unpack("3i", conn.getsockopt(socket.SOL_SOCKET, SO_PEERCRED, 12))
            if uid != 0 and uid not in self.config["allowed_uids"]:
                log.warning("refused a connection from uid %s", uid)
                return
            conn.settimeout(15)
            try:
                request = json.loads(read_line(conn))
                op = request.get("op")
                if op == "ping":
                    send(conn, {"ok": True, "version": VERSION, "jobs": len(self.jobs),
                                "image": self.config["image"]})
                elif op == "connect":
                    self.connect(conn, str(request.get("id") or ""))
                elif op == "run":
                    conn.settimeout(None)
                    self.run(conn, request)
                else:
                    raise Refused("unknown operation")
            except Refused as exc:
                log.warning("refused: %s", exc)
                with contextlib.suppress(OSError):
                    send(conn, {"event": "error", "error": f"refused: {exc}"})
            except (OSError, ValueError, AttributeError) as exc:
                log.info("connection ended: %s", exc)

    def connect(self, conn: socket.socket, job_id: str) -> None:
        job = self.jobs.get(job_id)
        if job is None or not job.address or not job.spec["port"]:
            raise Refused("no such server")
        with socket.create_connection((job.address, RELAY_PORT), 10) as upstream:
            pipe(conn, upstream, 300)

    def run(self, conn: socket.socket, request: dict) -> None:
        job = Job(self, parse_job(request, self.config), conn)
        try:
            result = job.run()
        except Gone:
            log.info("job %s: stopped by the factory", job.id)
            return
        except Refused:
            raise
        except Exception as exc:  # the factory must hear "the worker failed", never a silent close
            log.exception("job %s failed in the worker", job.id)
            result = {"event": "error", "error": str(exc)[:600]}
        with contextlib.suppress(OSError):
            send(conn, result)


class Job:
    def __init__(self, worker: Worker, spec: dict, conn: socket.socket):
        self.worker, self.spec, self.conn = worker, spec, conn
        self.config = worker.config
        self.limits = self.config["classes"][spec["kind"]]
        self.id = worker.next_id()
        self.name = f"aicom-job-{self.id}"
        self.address = ""
        self.egress = 0
        self.blocked: set[str] = set()
        self.stopping = 0.0
        self.pin: Path | None = None
        self.asked = time.monotonic()

    # the factory's side of the connection ------------------------------------------------------
    def heard_stop(self) -> bool:
        """True once the factory asks to stop; raises Gone when it has closed the connection."""
        ready, _, _ = select.select([self.conn], [], [], 0)
        if not ready:
            return False
        data = self.conn.recv(4096)
        if not data:
            raise Gone
        return b'"stop"' in data

    def wait_for(self, ready, seconds: float, problem: str) -> None:
        deadline = time.monotonic() + seconds
        while not ready():
            if self.heard_stop():
                raise Gone
            if time.monotonic() > deadline:
                raise RuntimeError(problem)

    def run(self) -> dict:
        slot = self.worker.slots[self.spec["kind"]]
        slot.join(self)
        try:
            self.wait_for(lambda: slot.take(self, 0.5), 24 * 3600, "no free slot")
        except BaseException:
            slot.leave(self)
            raise
        try:
            return self.in_slot()
        finally:
            slot.give_back()

    def in_slot(self) -> dict:
        need = self.limits["need_mb"]

        def memory() -> bool:
            if mem_available_mb() >= need:
                return True
            time.sleep(1)
            return False

        with self.worker.start_lock:  # jobs starting together must not count the same free memory
            self.wait_for(memory, self.config["memory_wait_seconds"],
                          f"the host has less than {need} MB of free memory")
            close_host(self.config)
            self.pin = pin_directory(self.spec["root"], self.id, self.config)
            try:
                self.worker.jobs[self.id] = self
                process, streams, begun = self.start()
            except BaseException:
                self.clean_up()
                raise
        removed: list[str] = []
        started = time.monotonic()
        try:
            try:
                timed_out, note = self.watch(process, begun)
                code, oom = self.outcome(process)
            finally:
                self.remove_container(process)
                if self.spec["keep"]:
                    removed = sweep(self.pin, str(self.spec["root"]))
        finally:
            self.clean_up()
        for thread in streams["threads"]:
            thread.join(10)
        out, err = streams["stdout"].value(), streams["stderr"].value()
        if not begun.is_set():
            raise RuntimeError(f"the sandbox did not start: {err.decode('utf-8', 'replace').strip()[-400:]}")
        notes = [note] if note else []
        if oom:
            notes.append(f"stopped: over the memory limit of {self.limits['memory_mb']} MB")
        if self.blocked and code:
            notes.append("hosts not on the allow-list were refused: " + ", ".join(sorted(self.blocked)[:10]))
        if removed:
            notes.append("removed links or special files that lead out of the product: " + ", ".join(removed[:10]))
            log.warning("job %s (%s): removed %s", self.id, self.spec["root"].name, removed[:20])
        err += "".join(f"\n[isolated worker] {n}\n" for n in notes).encode()
        log.info("job %s %s %s %s: exit %s%s in %.0f s, waited %.0f s", self.id, self.spec["kind"], self.spec["root"].name,
                 os.path.basename(self.spec["argv"][0]), code, " (timeout)" if timed_out else "",
                 time.monotonic() - started, started - self.asked)
        return {"event": "exit", "code": code, "timed_out": timed_out,
                "stdout": base64.b64encode(out).decode(), "stderr": base64.b64encode(err).decode()}

    # the container -----------------------------------------------------------------------------
    def docker_command(self) -> list[str]:
        c, limits, root = self.config, self.limits, str(self.spec["root"])
        memory = f"{limits['memory_mb']}m"
        return ["docker", "run", "-i", "--name", self.name, "--label", LABEL, "--pull", "never",
                "--runtime", c["runtime_keep"] if self.spec["keep"] else c["runtime_discard"],
                "--network", c["network"], "--hostname", "job", "--log-driver", "none",
                "--user", "10001:10001", "--cap-drop", "ALL", "--security-opt", "no-new-privileges",
                "--read-only", "--tmpfs", "/tmp:rw,nosuid,nodev,size=128m,mode=1777",
                "--mount", "type=volume,dst=/scratch",
                "--mount", f"type=bind,src={self.pin},dst={root}",
                "--memory", memory, "--memory-swap", memory, "--cpus", limits["cpus"], "--pids-limit", "512",
                "--ulimit", "nofile=8192:8192", "--ulimit", "core=0", "--oom-score-adj", "900",
                "--workdir", "/scratch", c["image"]]

    def start(self):
        proxy = f"http://{self.config['gateway']}:{self.config['proxy_port']}"
        forced = dict.fromkeys(("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy",
                                "npm_config_https_proxy", "npm_config_proxy"), proxy)
        forced |= dict.fromkeys(("NO_PROXY", "no_proxy", "npm_config_noproxy"), "localhost,127.0.0.1,::1")
        forced |= {"NODE_USE_ENV_PROXY": "1",
                   "NODE_OPTIONS": f"--max-old-space-size={int(self.limits['memory_mb'] * 0.7)}"}
        process = subprocess.Popen(self.docker_command(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True)
        begun = threading.Event()
        streams = {"stdout": Tail(), "stderr": Tail(), "threads": []}

        def drain(name: str) -> None:
            pipe_, tail, first = getattr(process, name), streams[name], b""
            marker = name == "stderr"
            while chunk := pipe_.read1(65536):
                if marker:  # the starter's first line says that the sandbox is up
                    first += chunk
                    if STARTED in first:
                        before, _, chunk = first.partition(STARTED)
                        marker = False
                        begun.set()
                        tail.add(before)
                    elif len(first) < 65536:
                        continue
                    else:
                        chunk, marker = first, False
                tail.add(chunk)
            if marker:
                tail.add(first)

        for name in ("stdout", "stderr"):
            thread = threading.Thread(target=drain, args=(name,), daemon=True)
            thread.start()
            streams["threads"].append(thread)
        with contextlib.suppress(OSError), process.stdin as stdin:
            stdin.write(json.dumps({"argv": self.spec["argv"], "cwd": str(self.spec["cwd"]), "env": self.spec["env"],
                                    "forced_env": forced, "port": self.spec["port"]}).encode())
        deadline = time.monotonic() + 90
        while not begun.wait(0.05) and process.poll() is None and time.monotonic() < deadline:
            # The address is needed before the job's first request reaches the proxy.
            self.address = self.address or self.find_address()
        self.address = self.address or self.find_address()
        if begun.is_set():
            send(self.conn, {"event": "started", "id": self.id})
        return process, streams, begun

    def find_address(self) -> str:
        template = f'{{{{(index .NetworkSettings.Networks "{self.config["network"]}").IPAddress}}}}'
        found = docker("inspect", "-f", template, self.name, check=False, timeout=20)
        return found if re.fullmatch(r"[0-9.]+", found) else ""

    def watch(self, process: subprocess.Popen, begun: threading.Event) -> tuple[bool, str]:
        """Wait for the end, the time limit, a stop from the factory, or a full disk."""
        disk = os.statvfs(self.config["data_host"])
        free_before = disk.f_bavail * disk.f_frsize
        deadline = time.monotonic() + self.spec["timeout"]
        listening = not self.spec["port"]
        timed_out, note, next_disk = False, "", 0.0
        while process.poll() is None:
            now = time.monotonic()
            if self.stopping and now > self.stopping:
                docker("kill", self.name, check=False)
                self.stopping = now + 10
            elif not self.stopping:
                if not begun.is_set():
                    self.stop(0)
                elif self.heard_stop():
                    self.stop(6)
                elif now > deadline:
                    timed_out = True
                    self.stop(0)
                elif now > next_disk:
                    next_disk = now + 1
                    disk = os.statvfs(self.config["data_host"])
                    free = disk.f_bavail * disk.f_frsize
                    if free < self.config["disk_floor_bytes"] or free_before - free > self.config["disk_growth_bytes"]:
                        note = "stopped: the job filled the disk"
                        self.stop(0)
            if not listening and self.address and not self.stopping:
                with contextlib.suppress(OSError):
                    socket.create_connection((self.address, RELAY_PORT), 0.3).close()
                    listening = True
                    send(self.conn, {"event": "listening"})
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(0.15)
        return timed_out, note

    def stop(self, grace: float) -> None:
        self.stopping = time.monotonic() + grace
        docker("kill", "--signal", "TERM" if grace else "KILL", self.name, check=False)

    def outcome(self, process: subprocess.Popen) -> tuple[int, bool]:
        state = docker("inspect", "-f", "{{.State.ExitCode}} {{.State.OOMKilled}}", self.name, check=False).split()
        if len(state) == 2:
            return int(state[0]), state[1] == "true"
        return int(process.returncode or 0), False

    def remove_container(self, process: subprocess.Popen) -> None:
        for _ in range(3):
            docker("rm", "-f", "-v", self.name, check=False, timeout=90)
            if not docker("ps", "-aq", "--filter", f"name=^{self.name}$", check=False):
                break
            time.sleep(1)
        else:
            raise RuntimeError(f"container {self.name} could not be removed")
        with contextlib.suppress(subprocess.TimeoutExpired):
            process.wait(10)

    def clean_up(self) -> None:
        self.worker.jobs.pop(self.id, None)
        if self.pin:
            unpin(self.pin)


# ── The way out ───────────────────────────────────────────────────────────────────────────────

def host_allowed(host: str, allowed: list[str]) -> bool:
    host = host.lower().rstrip(".")
    return any(host == entry or (entry.startswith(".") and host.endswith(entry)) for entry in allowed)


def public_address(host: str) -> str:
    """The first public IPv4 address of an allowed host; private answers are never connected to."""
    for *_, address in socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM):
        if ipaddress.ip_address(address[0]).is_global:
            return address[0]
    raise OSError(f"{host} has no public address")


class Proxy(threading.Thread):
    """HTTPS tunnels only. Which hosts are open depends on the job the caller's address belongs to."""

    def __init__(self, worker: Worker):
        super().__init__(daemon=True, name="proxy")
        self.worker = worker
        self.listener = socket.create_server((worker.config["gateway"], worker.config["proxy_port"]), backlog=64)

    def run(self) -> None:
        while True:
            client, peer = self.listener.accept()
            threading.Thread(target=self.serve, args=(client, peer[0]), daemon=True).start()

    def serve(self, client: socket.socket, peer: str) -> None:
        with client:
            try:
                client.settimeout(20)
                head = b""
                while b"\r\n\r\n" not in head:
                    chunk = client.recv(4096)
                    if not chunk or len(head) > 16384:
                        return
                    head += chunk
                job = self.caller(peer)
                method, target, *_ = head.split(b"\r\n", 1)[0].decode("latin-1").split(" ")
                host, _, port = target.rpartition(":")
                if job is None or method != "CONNECT" or port != "443" or not host_allowed(
                        host, self.worker.config[f"hosts_{job.spec['network']}"]):
                    if job is not None:
                        job.blocked.add((host if method == "CONNECT" else target)[:120])
                    client.sendall(b"HTTP/1.1 403 Forbidden\r\nContent-Length: 0\r\nConnection: close\r\n\r\n")
                    return
                if job.egress > self.worker.config["egress_bytes"]:
                    job.blocked.add("(download limit reached)")
                    return
                with socket.create_connection((public_address(host), 443), 15) as upstream:
                    client.sendall(b"HTTP/1.1 200 Connection established\r\n\r\n")

                    def count(size: int) -> None:
                        job.egress += size
                        if job.egress > self.worker.config["egress_bytes"]:
                            raise OSError("download limit")

                    pipe(client, upstream, 120, count)
            except (OSError, ValueError):
                return

    def caller(self, peer: str) -> Job | None:
        # A job may ask before the service has read the address of its new container.
        for _ in range(40):
            job = self.worker.by_address(peer)
            if job is not None:
                return job
            time.sleep(0.1)
        return None


# ── Small things ──────────────────────────────────────────────────────────────────────────────

def read_line(conn: socket.socket) -> bytes:
    """One line, byte-exact: nothing after it is consumed, a tunnel's first bytes may follow."""
    data = bytearray()
    while True:
        peeked = conn.recv(65536, socket.MSG_PEEK)
        if not peeked:
            raise ValueError("connection closed before a full request")
        cut = peeked.find(b"\n")
        data += conn.recv(len(peeked) if cut < 0 else cut + 1)
        if cut >= 0:
            return bytes(data)
        if len(data) > MAX_REQUEST:
            raise ValueError("request too long")


def send(conn: socket.socket, message: dict) -> None:
    conn.sendall(json.dumps(message).encode() + b"\n")


def pipe(left: socket.socket, right: socket.socket, idle: float, count=lambda size: None) -> None:
    left.settimeout(idle)
    right.settimeout(idle)

    def copy(src: socket.socket, dst: socket.socket) -> None:
        try:
            while chunk := src.recv(65536):
                count(len(chunk))
                dst.sendall(chunk)
        except OSError:
            pass
        with contextlib.suppress(OSError):
            dst.shutdown(socket.SHUT_WR)

    back = threading.Thread(target=copy, args=(right, left), daemon=True)
    back.start()
    copy(left, right)
    back.join()


def prepare_host(config: dict) -> None:
    """Remove what an earlier run of this service left, then make the network and its firewall rules."""
    left = docker("ps", "-aq", "--filter", f"label={LABEL}").split()
    if left:
        docker("rm", "-f", "-v", *left)
        log.info("removed %d containers of the previous run", len(left))
    pins = Path(config["pins"])
    pins.mkdir(mode=0o700, parents=True, exist_ok=True)
    for pin in pins.iterdir():
        unpin(pin)
    if config["network"] not in docker("network", "ls", "--format", "{{.Name}}").split():
        docker("network", "create", "--internal", "--driver", "bridge", "--subnet", config["subnet"],
               "--gateway", config["gateway"], "-o", f"com.docker.network.bridge.name={config['bridge']}",
               "-o", "com.docker.network.bridge.enable_icc=false", config["network"])
    close_host(config)


def iptables(*args: str, check: bool = True) -> int:
    return subprocess.run(["iptables", "-w", *args], capture_output=True, check=check, timeout=20).returncode


def close_host(config: dict) -> None:
    """From the jobs' bridge only the proxy is reachable, whatever else the host's firewall allows.

    Called at the start and before every job: a firewall reload by someone else must not open the
    host to generated code.
    """
    bridge, chain = config["bridge"], "AICOM_JOBS"
    rules = [
        ["-p", "tcp", "-d", config["gateway"], "--dport", str(config["proxy_port"]), "-j", "ACCEPT"],
        ["-m", "conntrack", "--ctstate", "ESTABLISHED,RELATED", "-j", "ACCEPT"],
        ["-j", "DROP"],
    ]
    jump = ["-i", bridge, "-j", chain]
    intact = all(iptables("-C", *rule, check=False) == 0
                 for rule in [[chain, *r] for r in rules] + [[hook, *jump] for hook in ("INPUT", "FORWARD")])
    if intact:
        return
    iptables("-N", chain, check=False)
    iptables("-F", chain)
    for rule in rules:
        iptables("-A", chain, *rule)
    for hook in ("INPUT", "FORWARD"):
        while iptables("-D", hook, *jump, check=False) == 0:
            pass
        iptables("-I", hook, "1", *jump)
    log.info("firewall rules for %s written", bridge)

def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s", stream=sys.stderr)
    config = load_config(sys.argv[1] if len(sys.argv) > 1 else None)
    prepare_host(config)
    docker("image", "inspect", "-f", "{{.Id}}", config["image"])
    worker = Worker(config)
    Proxy(worker).start()
    path = Path(config["socket"])
    path.parent.mkdir(mode=0o711, parents=True, exist_ok=True)
    path.unlink(missing_ok=True)
    listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    listener.bind(str(path))
    os.chown(path, 0, config["allowed_uids"][0])
    path.chmod(0o660)
    listener.listen(64)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    log.info("ready: %s, image %s", path, config["image"])
    try:
        while True:
            conn, _ = listener.accept()
            threading.Thread(target=worker.serve, args=(conn,), daemon=True).start()
    finally:
        left = docker("ps", "-aq", "--filter", f"label={LABEL}", check=False).split()
        if left:
            docker("rm", "-f", "-v", *left, check=False)


if __name__ == "__main__":
    main()
