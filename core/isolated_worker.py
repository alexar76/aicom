"""Run generated code in the isolated worker instead of on the factory's host.

The factory container holds provider keys, signing keys and every product's data. Code written
by a model, and the install hooks of whatever it depends on, must not run there. A separate host
service (``scripts/ops/build-worker``) starts one throw-away gVisor container per command. That
container sees one product directory at its usual path, no credentials, and no network except a
short allow-list. This module is the factory's side of it: :func:`run_generated` stands in for
``subprocess.run`` and :func:`popen_generated` for ``subprocess.Popen``.

Nothing here falls back to the host. When ``AIFACTORY_ISOLATED_WORKER_SOCKET`` is set, generated
code runs in the worker or not at all. When it is unset, the rule of
``core.generated_code_execution`` applies unchanged: refused, except on a private machine whose
owner opted in.

One connection carries one job. Closing it, or the death of the factory process, stops the job.
"""

from __future__ import annotations

import base64
import contextlib
import json
import logging
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import TYPE_CHECKING, Any

from core.generated_code_execution import (
    ISOLATION_REASON,
    GeneratedCodeIsolationRequired,
    require_host_execution_opt_in,
)

if TYPE_CHECKING:
    from collections.abc import Iterator, Mapping, Sequence

logger = logging.getLogger(__name__)

SOCKET_ENV = "AIFACTORY_ISOLATED_WORKER_SOCKET"
WORK_DIR_NAME = "isolated_work"
#: How long a job may wait for its turn. Builds run one at a time on a small host.
QUEUE_WAIT_SEC = 1800.0
#: A restart of the worker takes seconds. A product must not lose a repair round to it.
RESTART_WAIT_SEC = 60.0
_MAX_LINE = 24 * 1024 * 1024
_PING_TTL_SEC = 5.0
_ping_cache: tuple[float, str, bool] = (0.0, "", False)


class IsolatedWorkerError(OSError):
    """The worker refused the job or could not run it. Never a verdict about the product."""


def worker_socket() -> str:
    return os.environ.get(SOCKET_ENV, "").strip()


def worker_configured() -> bool:
    return bool(worker_socket())


def _connect(timeout: float = 5.0) -> socket.socket:
    sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    try:
        sock.settimeout(timeout)
        sock.connect(worker_socket())
    except OSError:
        sock.close()
        raise
    return sock


def _send(sock: socket.socket, message: Mapping[str, Any]) -> None:
    sock.sendall(json.dumps(message).encode("utf-8") + b"\n")


def ping(*, fresh: bool = False) -> bool:
    """Does the worker answer? The result is reused for a few seconds."""
    global _ping_cache
    path = worker_socket()
    if not path:
        return False
    at, cached_path, answer = _ping_cache
    if not fresh and cached_path == path and time.monotonic() - at < _PING_TTL_SEC:
        return answer
    answer = False
    try:
        with _connect(3.0) as sock:
            _send(sock, {"op": "ping"})
            with sock.makefile("rb") as stream:
                reply = json.loads(stream.readline(65536) or b"{}")
            answer = bool(reply.get("ok"))
    except (OSError, ValueError) as exc:
        logger.warning("isolated worker does not answer: %s", exc)
    _ping_cache = (time.monotonic(), path, answer)
    return answer


def worker_unavailable() -> bool:
    """Configured but silent: the line should wait instead of failing products for it."""
    return worker_configured() and not ping()


def require_generated_code_execution() -> None:
    """Pass when generated code has somewhere safe to run; raise otherwise."""
    if not worker_configured():
        require_host_execution_opt_in()
        return
    deadline = time.monotonic() + RESTART_WAIT_SEC
    while not ping():
        if time.monotonic() < deadline:
            time.sleep(2)
            ping(fresh=True)
            continue
        raise GeneratedCodeIsolationRequired(
            f"{ISOLATION_REASON}: the isolated worker is configured but does not answer. "
            "Generated code is not run on the host instead."
        )


def product_root(path: str | Path) -> Path:
    """The one directory a job may see: ``<data>/code/<product>`` or ``<data>/isolated_work/<job>``."""
    from core.paths import data_root

    resolved = Path(path).resolve()
    data = Path(data_root()).resolve()
    for parent in (data / "code", data / WORK_DIR_NAME):
        if resolved != parent and resolved.is_relative_to(parent):
            return parent / resolved.relative_to(parent).parts[0]
    raise IsolatedWorkerError(f"{resolved} is outside the product directories an isolated job may see")


@contextlib.contextmanager
def scratch_dir(prefix: str) -> Iterator[Path]:
    """A temporary directory the worker can mount (or a plain one when there is no worker)."""
    if not worker_configured():
        with tempfile.TemporaryDirectory(prefix=prefix) as name:
            yield Path(name)
        return
    from core.paths import data_root

    base = Path(data_root()) / WORK_DIR_NAME
    base.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = Path(tempfile.mkdtemp(prefix=prefix, dir=base))
    try:
        yield path
    finally:
        shutil.rmtree(path, ignore_errors=True)


def _spec(argv: Sequence[str], *, cwd: str | Path, env: Mapping[str, str] | None, root: str | Path | None,
          timeout: float, network: bool, keep_writes: bool, port: int | None) -> dict[str, Any]:
    return {
        "op": "run",
        "argv": [str(part) for part in argv],
        "cwd": str(Path(cwd).resolve()),
        "env": {str(k): str(v) for k, v in (env or {}).items()},
        "root": str(product_root(root if root is not None else cwd)),
        "timeout": float(timeout),
        "network": "install" if network else "run",
        "keep_writes": bool(keep_writes),
        "port": int(port) if port else None,
    }


class _Output:
    """The read side of a job's stdout or stderr, complete once the job has ended."""

    def __init__(self, process: IsolatedProcess, name: str):
        self._process, self._name = process, name

    def read(self) -> Any:
        self._process.wait(timeout=30)
        return self._process.output(self._name)

    def close(self) -> None:
        return None


class IsolatedProcess:
    """The part of ``subprocess.Popen`` the factory uses, for a job in the worker.

    ``pid`` is ``None`` on purpose: there is no host process, and a made-up number given to
    ``os.killpg`` would signal somebody else.
    """

    pid = None
    stdin = None

    def __init__(self, spec: Mapping[str, Any], *, text: bool = False):
        self._text = text
        self.args = spec["argv"]
        self.returncode: int | None = None
        self.timed_out = False
        self._error = ""
        self._streams = {"stdout": b"", "stderr": b""}
        self._started = threading.Event()
        self._done = threading.Event()
        self._job = ""
        self._forward: _Forward | None = None
        self._port = spec.get("port")
        try:
            self._sock = _connect()
            _send(self._sock, spec)
        except OSError as exc:
            raise IsolatedWorkerError(f"{ISOLATION_REASON}: isolated worker unreachable ({exc})") from exc
        self._sock.settimeout(None)
        self.stdout, self.stderr = _Output(self, "stdout"), _Output(self, "stderr")
        threading.Thread(target=self._read_events, name="isolated-job", daemon=True).start()

    def _read_events(self) -> None:
        try:
            with self._sock.makefile("rb") as stream:
                while line := stream.readline(_MAX_LINE):
                    event = json.loads(line)
                    kind = event.get("event")
                    if kind == "started":
                        self._job = str(event.get("id") or "")
                        self._started.set()
                    elif kind == "listening" and self._port:
                        self._forward = _Forward(self._port, self._job)
                    elif kind == "error":
                        self._error = str(event.get("error") or "unknown error")
                        break
                    elif kind == "exit":
                        for name in self._streams:
                            self._streams[name] = base64.b64decode(event.get(name) or "")
                        self.timed_out = bool(event.get("timed_out"))
                        self.returncode = int(event.get("code") or 0)
                        break
        except (OSError, ValueError) as exc:
            self._error = self._error or f"connection to the isolated worker failed: {exc}"
        finally:
            if self.returncode is None:
                self._error = self._error or "the isolated worker closed the connection"
                self._streams["stderr"] = f"[isolated worker] {self._error}\n".encode()
                self.returncode = 126
            if self._forward:
                self._forward.close()
            with contextlib.suppress(OSError):
                self._sock.close()
            self._done.set()  # before _started: whoever wakes up must already see the error
            self._started.set()

    @property
    def worker_error(self) -> str:
        return self._error if self._done.is_set() else ""

    def output(self, name: str) -> Any:
        raw = self._streams[name]
        return raw.decode("utf-8", "replace") if self._text else raw

    def wait_started(self, timeout: float) -> bool:
        return self._started.wait(timeout)

    def poll(self) -> int | None:
        return self.returncode if self._done.is_set() else None

    def wait(self, timeout: float | None = None) -> int:
        if not self._done.wait(timeout):
            raise subprocess.TimeoutExpired(self.args, timeout or 0)
        return int(self.returncode or 0)

    def communicate(self, timeout: float | None = None) -> tuple[Any, Any]:
        self.wait(timeout)
        return self.output("stdout"), self.output("stderr")

    def terminate(self) -> None:
        if not self._done.is_set():
            with contextlib.suppress(OSError):
                _send(self._sock, {"op": "stop"})

    def kill(self) -> None:
        with contextlib.suppress(OSError):
            self._sock.shutdown(socket.SHUT_RDWR)


class _Forward:
    """``127.0.0.1:<port>`` in the factory, carried to the same port inside the job.

    It starts only after the worker reports that the product listens, so "the port is open"
    keeps its meaning for the checks that wait for it.
    """

    def __init__(self, port: int, job: str):
        self._job = job
        self._listener = socket.create_server(("127.0.0.1", port), backlog=64)
        threading.Thread(target=self._accept, name=f"isolated-port-{port}", daemon=True).start()

    def _accept(self) -> None:
        while True:
            try:
                client, _ = self._listener.accept()
            except OSError:
                return
            threading.Thread(target=self._serve, args=(client,), daemon=True).start()

    def _serve(self, client: socket.socket) -> None:
        with client:
            try:
                upstream = _connect()
            except OSError:
                return
            with upstream:
                try:
                    _send(upstream, {"op": "connect", "id": self._job})
                    pipe_sockets(client, upstream)
                except OSError:
                    return

    def close(self) -> None:
        # shutdown() first: close() alone does not wake a thread blocked in accept().
        with contextlib.suppress(OSError):
            self._listener.shutdown(socket.SHUT_RDWR)
        with contextlib.suppress(OSError):
            self._listener.close()


def pipe_sockets(left: socket.socket, right: socket.socket, idle_timeout: float = 300.0) -> None:
    """Copy both ways until both sides have finished."""
    left.settimeout(idle_timeout)
    right.settimeout(idle_timeout)

    def copy(src: socket.socket, dst: socket.socket) -> None:
        try:
            while chunk := src.recv(65536):
                dst.sendall(chunk)
        except OSError:
            pass
        with contextlib.suppress(OSError):
            dst.shutdown(socket.SHUT_WR)

    back = threading.Thread(target=copy, args=(right, left), daemon=True)
    back.start()
    copy(left, right)
    back.join()


def run_generated(argv: Sequence[str], *, cwd: str | Path, env: Mapping[str, str] | None = None,
                  timeout: float = 120.0, root: str | Path | None = None, network: bool = False,
                  keep_writes: bool = False, text: bool = True, check: bool = False,
                  ) -> subprocess.CompletedProcess:
    """``subprocess.run(..., capture_output=True)`` for generated code.

    ``keep_writes`` lets the command change the product directory (an install, a build, a
    migration). Otherwise it works on a throw-away view and its changes disappear with it.
    ``network`` opens the package registries; without it only the short run-time list is open.
    """
    if not worker_configured():
        require_host_execution_opt_in()
        return subprocess.run(list(argv), cwd=str(cwd), env=dict(env) if env is not None else None,
                              capture_output=True, text=text, timeout=timeout, check=check)
    process = IsolatedProcess(_spec(argv, cwd=cwd, env=env, root=root, timeout=timeout, network=network,
                                    keep_writes=keep_writes, port=None), text=text)
    try:
        if not process.wait_started(QUEUE_WAIT_SEC):
            raise IsolatedWorkerError(f"{ISOLATION_REASON}: no free slot in the isolated worker")
        # The worker enforces the limit itself; the margin covers starting and stopping.
        out, err = process.communicate(timeout=timeout + 90)
    except BaseException:
        process.kill()
        raise
    if process.worker_error:
        raise IsolatedWorkerError(f"{ISOLATION_REASON}: {process.worker_error}")
    if process.timed_out:
        raise subprocess.TimeoutExpired(list(argv), timeout, output=out, stderr=err)
    code = int(process.returncode or 0)
    if check and code:
        raise subprocess.CalledProcessError(code, list(argv), out, err)
    return subprocess.CompletedProcess(list(argv), code, out, err)


_BATCH_MARK = "@@aicom-batch@@"
_BATCH_RUNNER = """
import json, subprocess, sys
commands, limit, folders = json.loads(sys.argv[1])
results = []
for argv, folder in zip(commands, folders):
    try:
        done = subprocess.run(argv, cwd=folder, capture_output=True, text=True, errors="replace", timeout=limit)
        results.append([done.returncode, done.stdout[:6000], done.stderr[:6000]])
    except Exception as exc:
        results.append([-1, "", str(exc)[:2000]])
sys.stdout.write("\\n" + sys.argv[2] + json.dumps(results))
"""


def run_generated_batch(commands: Sequence[Sequence[str]], *, cwd: str | Path, timeout_each: float,
                        env: Mapping[str, str] | None = None, root: str | Path | None = None,
                        network: bool = False, keep_writes: bool = False,
                        folders: Sequence[str | Path | None] | None = None,
                        ) -> list[subprocess.CompletedProcess]:
    """Run commands one after another in one sandbox; a failure does not stop the next one.

    Starting a sandbox costs a second or two, which adds up over one syntax check per file. The
    commands also see each other's changes, as they did in a shared working directory. A command
    that could not start or ran out of time has return code -1 and the reason in ``stderr``.
    ``folders`` gives a command its own working directory; None means ``cwd``.
    """
    argvs = [[str(part) for part in argv] for argv in commands]
    places = [str(folder or cwd) for folder in (folders or [None] * len(argvs))]
    if not argvs:
        return []
    if not worker_configured():
        require_host_execution_opt_in()
        done = []
        for argv, place in zip(argvs, places, strict=True):
            try:
                done.append(subprocess.run(argv, cwd=place, env=dict(env) if env is not None else None,
                                           capture_output=True, text=True, timeout=timeout_each, check=False))
            except (subprocess.TimeoutExpired, OSError) as exc:
                done.append(subprocess.CompletedProcess(argv, -1, "", str(exc)))
        return done
    payload = json.dumps([argvs, timeout_each, places])
    if len(payload) > 90_000 and len(argvs) > 1:  # Linux takes at most 128 KiB in one argument
        half = len(argvs) // 2
        rest = {"cwd": cwd, "env": env, "root": root, "network": network, "keep_writes": keep_writes,
                "timeout_each": timeout_each}
        return (run_generated_batch(argvs[:half], folders=places[:half], **rest)
                + run_generated_batch(argvs[half:], folders=places[half:], **rest))
    outer = run_generated([sys.executable, "-I", "-c", _BATCH_RUNNER, payload, _BATCH_MARK],
                          cwd=cwd, env=env, root=root, network=network, keep_writes=keep_writes,
                          timeout=min(1800.0, timeout_each * len(argvs) + 10))
    _, found, tail = outer.stdout.rpartition(_BATCH_MARK)
    try:
        results = json.loads(tail) if found else None
    except ValueError:
        results = None
    if not isinstance(results, list) or len(results) != len(argvs):
        reason = (outer.stderr or outer.stdout or "the sandbox ended early").strip()[-2000:]
        return [subprocess.CompletedProcess(argv, outer.returncode or -1, "", reason) for argv in argvs]
    return [subprocess.CompletedProcess(argv, int(code), str(out), str(err))
            for argv, (code, out, err) in zip(argvs, results, strict=True)]


def popen_generated(argv: Sequence[str], *, cwd: str | Path, env: Mapping[str, str] | None = None,
                    root: str | Path | None = None, port: int | None = None, timeout: float = 6 * 3600,
                    text: bool = False, **host_options: Any) -> Any:
    """``subprocess.Popen`` for generated code that keeps running, such as a preview server.

    ``host_options`` are the ``Popen`` arguments for the private-machine path; the worker
    always collects the output and never connects stdin.
    """
    if not worker_configured():
        require_host_execution_opt_in()
        return subprocess.Popen(list(argv), cwd=str(cwd), env=dict(env) if env is not None else None,
                                text=text, **host_options)
    process = IsolatedProcess(_spec(argv, cwd=cwd, env=env, root=root, timeout=timeout, network=False,
                                    keep_writes=False, port=port), text=text)
    if not process.wait_started(QUEUE_WAIT_SEC):
        process.kill()
        raise IsolatedWorkerError(f"{ISOLATION_REASON}: no free slot in the isolated worker")
    if process.worker_error:
        raise IsolatedWorkerError(f"{ISOLATION_REASON}: {process.worker_error}")
    return process
