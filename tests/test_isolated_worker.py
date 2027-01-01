"""The factory's side of the isolated worker, against a small stand-in that speaks its protocol."""

from __future__ import annotations

import base64
import json
import os
import socket
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

import pytest

from core import isolated_worker as iw
from core.generated_code_execution import LOCAL_HOST_OPT_IN, GeneratedCodeIsolationRequired


class StandIn:
    """Runs a job as a plain subprocess; only the protocol is like the real service."""

    def __init__(self, path: Path):
        self.requests: list[dict] = []
        self.ports: dict[str, int] = {}
        self.refuse = ""
        self.ended: list[int] = []
        self.server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.server.bind(str(path))
        self.server.listen(16)
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            try:
                conn, _ = self.server.accept()
            except OSError:
                return
            threading.Thread(target=self.serve, args=(conn,), daemon=True).start()

    def stop_on_request(self, conn, child):
        try:
            conn.recv(100)
        except OSError:  # the job ended first
            return
        child.terminate()

    def line(self, conn):
        data = b""
        while not data.endswith(b"\n"):
            byte = conn.recv(1)
            if not byte:
                return {}
            data += byte
        return json.loads(data)

    def serve(self, conn):
        say = lambda m: conn.sendall(json.dumps(m).encode() + b"\n")  # noqa: E731
        with conn:
            request = self.line(conn)
            if request.get("op") == "ping":
                return say({"ok": True})
            if request.get("op") == "connect":
                with socket.create_connection(("127.0.0.1", self.ports[request["id"]])) as up:
                    return iw.pipe_sockets(conn, up)
            self.requests.append(request)
            if self.refuse:
                return say({"event": "error", "error": self.refuse})
            job = str(len(self.requests))
            inner = request["port"] and free_port()
            argv = [str(inner) if a == "PORT" else a for a in request["argv"]]
            child = subprocess.Popen(argv, cwd=request["cwd"], env={**request["env"], "PATH": os.environ["PATH"]},
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            say({"event": "started", "id": job})
            if inner:
                while True:
                    try:
                        socket.create_connection(("127.0.0.1", inner), 1).close()
                        break
                    except OSError:
                        time.sleep(0.05)
                self.ports[job] = inner
                say({"event": "listening"})
            threading.Thread(target=self.stop_on_request, args=(conn, child), daemon=True).start()
            timed_out = False
            try:
                out, err = child.communicate(timeout=request["timeout"])
            except subprocess.TimeoutExpired:
                timed_out = True
                child.kill()
                out, err = child.communicate()
            self.ended.append(child.returncode)
            try:
                say({"event": "exit", "code": child.returncode, "timed_out": timed_out,
                     "stdout": base64.b64encode(out).decode(), "stderr": base64.b64encode(err).decode()})
            except OSError:
                return None
        return None


def free_port() -> int:
    with socket.create_server(("127.0.0.1", 0)) as s:
        return s.getsockname()[1]


@pytest.fixture
def product(tmp_path, monkeypatch):
    monkeypatch.setenv("AIFACTORY_DATA_ROOT", str(tmp_path / "data"))
    monkeypatch.setenv("AIFACTORY_SANDBOX_REQUIRE_CONTAINER", "1")
    monkeypatch.setenv("AIFACTORY_DEMO_READONLY", "1")
    monkeypatch.setattr(iw, "_ping_cache", (0.0, "", False))
    monkeypatch.setattr(iw, "RESTART_WAIT_SEC", 0.0)
    code = tmp_path / "data" / "code" / "prod-1"
    code.mkdir(parents=True)
    return code


@pytest.fixture
def worker(product, monkeypatch):
    with tempfile.TemporaryDirectory(dir="/tmp") as short:  # a socket path has about 100 characters
        path = Path(short) / "w.sock"
        stand_in = StandIn(path)
        monkeypatch.setenv(iw.SOCKET_ENV, str(path))
        yield stand_in
        stand_in.server.close()


def test_result_of_a_command(worker, product):
    done = iw.run_generated([sys.executable, "-c", "import sys; print('out'); print('err', file=sys.stderr); sys.exit(3)"],
                            cwd=product, env={"A": "1"}, timeout=20)
    assert (done.returncode, done.stdout, done.stderr) == (3, "out\n", "err\n")
    request = worker.requests[0]
    assert request["root"] == str(product.resolve()) and request["env"] == {"A": "1"}
    assert request["keep_writes"] is False and request["network"] == "run"


def test_time_limit_is_the_usual_exception(worker, product):
    with pytest.raises(subprocess.TimeoutExpired):
        iw.run_generated([sys.executable, "-c", "import time; time.sleep(30)"], cwd=product, timeout=0.5)


def test_nothing_runs_on_the_host_when_the_worker_is_silent_or_refuses(worker, product, monkeypatch):
    def never(*args, **kwargs):
        raise AssertionError("generated code reached the host")

    worker.refuse = "refused: no"
    with pytest.raises(iw.IsolatedWorkerError, match="generated_code_isolation_required"):
        iw.run_generated(["true"], cwd=product)
    monkeypatch.setenv(iw.SOCKET_ENV, "/nonexistent/worker.sock")
    # Even on a machine that allows host execution: a configured worker is the only way.
    for name in ("AIFACTORY_SANDBOX_REQUIRE_CONTAINER", "AIFACTORY_DEMO_READONLY"):
        monkeypatch.delenv(name)
    monkeypatch.setenv(LOCAL_HOST_OPT_IN, "1")
    monkeypatch.setattr(subprocess, "run", never)
    monkeypatch.setattr(subprocess, "Popen", never)
    with pytest.raises(iw.IsolatedWorkerError):
        iw.run_generated(["true"], cwd=product)
    with pytest.raises(iw.IsolatedWorkerError):
        iw.popen_generated(["true"], cwd=product)
    with pytest.raises(GeneratedCodeIsolationRequired, match="does not answer"):
        iw.require_generated_code_execution()
    assert iw.worker_unavailable()


def test_without_a_worker_the_old_rule_holds(product, monkeypatch):
    monkeypatch.delenv(iw.SOCKET_ENV, raising=False)
    assert not iw.worker_unavailable()
    for call in (iw.require_generated_code_execution, lambda: iw.run_generated(["true"], cwd=product),
                 lambda: iw.popen_generated(["true"], cwd=product),
                 lambda: iw.run_generated_batch([["true"]], cwd=product, timeout_each=5)):
        with pytest.raises(GeneratedCodeIsolationRequired):
            call()


def test_a_restart_of_the_worker_is_waited_out(worker, monkeypatch):
    path = os.environ[iw.SOCKET_ENV]
    monkeypatch.setattr(iw, "RESTART_WAIT_SEC", 20.0)
    os.rename(path, path + ".away")
    threading.Timer(1.0, lambda: os.rename(path + ".away", path)).start()
    iw.require_generated_code_execution()


@pytest.mark.parametrize("outside", ["..", "../..", "../../secrets", "/etc"])
def test_only_a_product_directory_can_be_named(worker, product, outside):
    (product.parents[1] / "secrets").mkdir()
    with pytest.raises(iw.IsolatedWorkerError, match="outside"):
        iw.run_generated(["true"], cwd=product / outside)
    assert worker.requests == []


def test_a_server_is_reachable_on_the_port_the_caller_chose(worker, product):
    (product / "index.html").write_text("hello from the product")
    port = free_port()
    process = iw.popen_generated([sys.executable, "-m", "http.server", "PORT", "--bind", "127.0.0.1"],
                                 cwd=product, port=port, stdout=subprocess.PIPE)
    import urllib.request
    for _ in range(100):
        try:
            body = urllib.request.urlopen(f"http://127.0.0.1:{port}/index.html", timeout=5).read()
            break
        except OSError:
            time.sleep(0.05)
    assert body == b"hello from the product"
    assert process.pid is None and process.poll() is None
    process.terminate()
    assert process.wait(10) != 0
    assert b"GET /index.html" in process.stderr.read()
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), 1)


def test_the_port_stays_closed_while_the_product_does_not_listen(worker, product, monkeypatch):
    monkeypatch.setattr(iw, "_Forward", lambda *a: pytest.fail("opened before the product listened"))
    port = free_port()
    process = iw.IsolatedProcess({**iw._spec([sys.executable, "-c", "import time; time.sleep(30)"], cwd=product, env={},
                                             root=None, timeout=20, network=False, keep_writes=False, port=None),
                                  "port": None})
    assert process.wait_started(10)
    with pytest.raises(OSError):
        socket.create_connection(("127.0.0.1", port), 1)
    process.kill()
    assert process.wait(10) == 126
    for _ in range(100):
        if worker.ended:
            break
        time.sleep(0.05)
    assert worker.ended, "closing the connection must end the job"


def test_batch_runs_every_command_and_keeps_the_order(worker, product):
    done = iw.run_generated_batch([[sys.executable, "-c", "print(1)"], ["/no/such/program"],
                                   [sys.executable, "-c", "raise SystemExit(4)"]], cwd=product, timeout_each=20)
    assert [d.returncode for d in done] == [0, -1, 4]
    assert done[0].stdout == "1\n" and "no/such/program" in done[1].stderr
    assert len(worker.requests) == 1


def test_a_long_batch_is_split_below_the_argument_limit(worker, product):
    long = [[sys.executable, "-c", "pass", "x" * 1000] for _ in range(200)]
    assert all(d.returncode == 0 for d in iw.run_generated_batch(long, cwd=product, timeout_each=20))
    assert len(worker.requests) > 1
    assert all(max(map(len, r["argv"])) < 128 * 1024 for r in worker.requests)


def test_a_product_module_cannot_stand_in_for_the_batch_runner(worker, product):
    (product / "json.py").write_text("raise SystemExit(99)")
    assert iw.run_generated_batch([["true"]], cwd=product, timeout_each=5)[0].returncode == 0


def test_scratch_dir_is_visible_to_the_worker_and_removed(worker, product):
    with iw.scratch_dir("aifactory-x-") as path:
        assert iw.product_root(path / "workspace") == path.resolve()
        (path / "workspace").mkdir()
    assert not path.exists()


def test_the_pipeline_gate_passes_through_the_worker(worker, product):
    from types import SimpleNamespace

    from orchestrator.pipeline_worker_sidecars import PipelineWorkerSidecarMixin

    (product / "calc.py").write_text("def add(a, b):\n    return a + b\n")
    (product / "test_calc.py").write_text("from calc import add\n\ndef test_add():\n    assert add(1, 2) == 3\n")
    host = SimpleNamespace(data_root=product.parents[1])
    host._infer_default_test_commands = lambda d: PipelineWorkerSidecarMixin._infer_default_test_commands(host, d)
    result = PipelineWorkerSidecarMixin._run_runtime_tests(host, "prod-1", [])
    assert result["passed"] is True, result
    (product / "test_calc.py").write_text("def test_add():\n    assert False\n")
    assert PipelineWorkerSidecarMixin._run_runtime_tests(host, "prod-1", [])["passed"] is False


def test_developer_commands_run_in_their_folders(worker, product):
    from types import SimpleNamespace

    from orchestrator.pipeline_worker_sidecars import PipelineWorkerSidecarMixin

    (product / "backend" / "tests").mkdir(parents=True)
    (product / "backend" / "app.py").write_text("VALUE = 3\n")
    (product / "backend" / "tests" / "test_app.py").write_text("import app\n\ndef test_v():\n    assert app.VALUE == 3\n")
    commands = [f"cd backend && {sys.executable} -m pytest tests -q", "cd nowhere && python -m pytest"]
    (product / "code_manifest.json").write_text(json.dumps({"test_commands": commands}))
    result = PipelineWorkerSidecarMixin._run_runtime_tests(SimpleNamespace(data_root=product.parents[1]), "prod-1", [])
    assert [r["exit_code"] for r in result["results"]] == [0, -1], result
    assert "no folder 'nowhere'" in result["results"][1]["stderr"]


def test_backend_tests_run_from_the_backend_when_the_developer_named_no_tests(worker, product):
    from types import SimpleNamespace

    from orchestrator.pipeline_worker_sidecars import PipelineWorkerSidecarMixin as Mixin

    (product / "backend" / "tests").mkdir(parents=True)
    (product / "backend" / "app").mkdir()
    (product / "backend" / "pyproject.toml").write_text("[tool.pytest.ini_options]\n")
    (product / "backend" / "app" / "__init__.py").write_text("VALUE = 3\n")
    for n in range(2):
        (product / "backend" / "tests" / f"test_{n}.py").write_text("import app\n\ndef test_v():\n    assert app.VALUE == 3\n")
    (product / "backend" / "__init__.py").write_text("")
    (product / "backend" / "tests" / "test_root.py").write_text(
        "from backend.app import VALUE\n\ndef test_v():\n    assert VALUE == 3\n")
    (product / "code_manifest.json").write_text(json.dumps({"test_commands": ["echo 'No tests for this page.'"]}))
    host = SimpleNamespace(data_root=product.parents[1])
    host._infer_default_test_commands = lambda d: Mixin._infer_default_test_commands(host, d)
    result = Mixin._run_runtime_tests(host, "prod-1", [])
    assert result["passed"], result
    assert [c for c in result["commands"] if c.startswith("cd backend && ") and "test_0.py" in c and "test_1.py" in c]


def test_python_requirements_come_from_the_products_own_list(tmp_path):
    from orchestrator.pipeline_worker_sidecars import _python_requirements

    assert _python_requirements(tmp_path) == []
    (tmp_path / "pyproject.toml").write_text("[project\n")
    assert _python_requirements(tmp_path) == []
    (tmp_path / "pyproject.toml").write_text(
        '[project]\nname = "x"\ndependencies = ["argon2-cffi>=23", "--index-url=https://evil.example"]\n'
        '[project.optional-dependencies]\ntest = ["pytest-mock"]\ndocs = ["sphinx"]\n')
    assert _python_requirements(tmp_path) == ["argon2-cffi>=23", "pytest-mock"]
    (tmp_path / "requirements.txt").write_text("jose\n")
    assert _python_requirements(tmp_path) == ["-r", str(tmp_path / "requirements.txt")]


@pytest.mark.parametrize("pip_exit", [0, 1])
def test_python_tests_get_the_products_packages_first(worker, product, monkeypatch, pip_exit):
    """Without them a product that lists its packages correctly failed on `No module named …`."""
    import subprocess
    from types import SimpleNamespace

    from core import isolated_worker
    from orchestrator.pipeline_worker_sidecars import PipelineWorkerSidecarMixin as Mixin

    real, installs = isolated_worker.run_generated, []

    def run(argv, **kw):
        if "pip" not in argv:
            return real(argv, **kw)
        installs.append((argv, kw))
        target = Path(argv[argv.index("--target") + 1])
        if pip_exit == 0:
            target.mkdir()
            (target / "only_in_the_list.py").write_text("VALUE = 7\n")
        return subprocess.CompletedProcess(argv, pip_exit, "", "no such version")

    monkeypatch.setattr(isolated_worker, "run_generated", run)
    (product / "backend" / "tests").mkdir(parents=True)
    (product / "backend" / "requirements.txt").write_text("only-in-the-list\n")
    (product / "backend" / "tests" / "test_a.py").write_text(
        "from only_in_the_list import VALUE\n\ndef test_v():\n    assert VALUE == 7\n")
    (product / "code_manifest.json").write_text(json.dumps({"test_commands": [f"cd backend && {sys.executable} -m pytest tests"]}))
    result = Mixin._run_runtime_tests(SimpleNamespace(data_root=product.parents[1]), "prod-1", [])
    assert result["passed"] is (pip_exit == 0), result
    [(argv, kw)] = installs
    assert kw["network"] and kw["keep_writes"] and argv[-2] == "-r"
    assert not (product / "backend" / "python-packages").exists()
    if pip_exit:
        assert result["results"][-1]["command"] == "pip install (backend)" or any(
            r["command"] == "pip install (backend)" and "no such version" in r["stderr"] for r in result["results"])


@pytest.mark.parametrize(("command", "nothing"), [
    ("echo 'No automated tests'", True), ("true", True), (":", True), ("echo ok && pytest", False), ("echo $(id)", False),
    ("echo x; curl y", False), ("echoes", False), ("pytest", False), (None, False),
])
def test_an_answer_without_tests(command, nothing):
    from orchestrator.pipeline_worker_sidecars import _says_no_tests

    assert _says_no_tests(command) is nothing


def test_npm_tests_get_their_packages_first(worker, product, monkeypatch):
    from orchestrator import pipeline_worker_sidecars as sidecars

    calls = []
    monkeypatch.setattr(iw, "run_generated", lambda argv, **kw: calls.append((argv, kw)) or subprocess.CompletedProcess(argv, 1, "", "E404"))
    for name, package in (("web", {"devDependencies": {"vitest": "1"}}), ("plain", {"scripts": {"test": "node t.js"}})):
        (product / name).mkdir()
        (product / name / "package.json").write_text(json.dumps(package))
    failed = sidecars._install_before_tests([product / "web", product / "plain", product], root=product)
    assert len(calls) == 1 and calls[0][1]["cwd"] == product / "web"
    assert calls[0][1]["network"] and calls[0][1]["keep_writes"] and "--ignore-scripts" in calls[0][0]
    assert failed[0]["exit_code"] == 1 and "E404" in failed[0]["stderr"]


def test_the_line_waits_while_the_worker_is_down():
    from orchestrator.worker_hold_gate import HoldGate

    tasks = [{"status": "running"}]
    gate = HoldGate(is_hard_stopped=lambda: False, is_on_hold=lambda: False, focus_ids=list, is_sandbox_down=lambda: True)
    verdict = gate.evaluate(tasks)
    assert not verdict.proceed and verdict.sandbox_down and not verdict.reset_running
    assert tasks == [{"status": "running"}]
    focus = HoldGate(is_hard_stopped=lambda: False, is_on_hold=lambda: True, focus_ids=lambda: ["p"],
                     is_sandbox_down=lambda: True)
    assert not focus.evaluate([]).proceed
    held = HoldGate(is_hard_stopped=lambda: False, is_on_hold=lambda: True, focus_ids=list, is_sandbox_down=lambda: True)
    assert held.evaluate(tasks).reset_running == 1
