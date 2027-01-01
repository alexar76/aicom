"""The parts of the build worker that need neither root nor Docker. live_check.py covers the rest."""
import importlib.util
import json
import os
import socket
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("aicom_build_worker", HERE / "aicom_build_worker.py")
w = importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)

ROOT = "/app/data/code/prod-1"


def job(**change):
    request = {"argv": ["npm", "run", "build"], "cwd": ROOT + "/frontend", "root": ROOT, "env": {"CI": "1"},
               "timeout": 60, "network": "run", "keep_writes": True, "port": None}
    return {**request, **change}


def parse(**change):
    return w.parse_job(job(**change), w.load_config(None))


def test_a_build_keeps_its_writes_and_a_server_or_a_check_does_not():
    assert parse()["kind"] == "build"
    assert parse(keep_writes=False)["kind"] == "check"
    assert parse(keep_writes=False, port=8000)["kind"] == "serve"


@pytest.mark.parametrize("change", [
    {"root": "/"}, {"root": "/app/data"}, {"root": "/app/data/code"}, {"root": "/app/data/secrets"},
    {"root": "/app/data/code/../secrets"}, {"root": "/app/data/code/a/b"}, {"root": "/app/data/code/.."},
    {"root": "/app/data/code/.hidden"}, {"root": "/app/data/code/a,src=/root"}, {"root": "/root"}, {"root": None},
    {"cwd": "/app/data/code/prod-2"}, {"cwd": "/app/data/code/prod-12"}, {"cwd": ROOT + "/../prod-2"}, {"cwd": "/"},
    {"argv": []}, {"argv": "npm run build"}, {"argv": ["npm", 1]}, {"argv": ["a\0b"]}, {"argv": [""]},
    {"env": {"A=B": "1"}}, {"env": {"A": 1}}, {"env": ["A=1"]}, {"env": {"A": "x\0"}},
    {"network": "host"}, {"network": None}, {"timeout": 0}, {"timeout": "soon"}, {"timeout": float("nan")},
    {"port": 22, "keep_writes": False}, {"port": True, "keep_writes": False}, {"port": 39000, "keep_writes": False},
    {"port": 8000},
])
def test_requests_that_reach_past_the_product_are_refused(change):
    with pytest.raises(w.Refused):
        parse(**change)


def test_a_request_cannot_raise_its_own_time_limit():
    assert parse(timeout=10 ** 9)["timeout"] == 1800


def test_the_request_never_reaches_the_docker_command():
    class Stub:
        config = w.load_config(None)

        def next_id(self):
            return "7"

    spec_ = parse(argv=["--privileged", "-v", "/:/host"], env={"EVIL": "--network=host"})
    instance = w.Job(Stub(), spec_, None)
    instance.pin = Path("/run/pins/7")
    command = instance.docker_command()
    assert not {"--privileged", "-v", "/:/host", "EVIL", "--network=host"} & set(command)
    assert command[-1] == Stub.config["image"]
    for needed in ("--read-only", "no-new-privileges", "ALL", "10001:10001"):
        assert needed in command
    assert [a for a in command if a.startswith("type=bind")] == [f"type=bind,src=/run/pins/7,dst={ROOT}"]


@pytest.mark.parametrize(("target", "depth", "stays"), [
    ("../vite/bin/vite.js", 2, True), ("python3", 3, True), ("lib", 0, True), ("../..", 2, True),
    ("/app/venv/bin/python3", 3, True), ("/usr/bin/python3.12", 3, True), (ROOT + "/frontend/dist", 0, True),
    ("..", 0, False), ("../../x", 1, False), ("/etc/passwd", 0, False), ("/app/data/secrets/jwt.key", 4, False),
    ("/app/data/code/prod-12/x", 0, False), ("/usr/../app/data/secrets", 0, False), ("/", 0, False),
    # `..` after a name may follow another link, so it is refused even where it looks harmless.
    ("here/../secret", 0, False), ("../a/../b", 3, False),
])
def test_links(target, depth, stays):
    assert w.link_stays_inside(target, depth, ROOT) is stays


def test_sweep_removes_ways_out_and_keeps_the_product(tmp_path):
    secret = tmp_path / "secret"
    secret.write_text("x")
    top = tmp_path / "product"
    (top / "node_modules/.bin").mkdir(parents=True)
    (top / "node_modules/vite").mkdir()
    (top / "node_modules/vite/vite.js").write_text("ok")
    (top / "node_modules/.bin/vite").symlink_to("../vite/vite.js")
    (top / "dist").mkdir()
    (top / "dist/index.html").symlink_to(secret)
    (top / "dist/up").symlink_to("../../secret")
    (top / "away").symlink_to(tmp_path, target_is_directory=True)
    (top / "self").symlink_to(".")
    (top / "trick").symlink_to("self/../../secret")
    os.mkfifo(top / "dist/fifo")
    removed = w.sweep(top, ROOT)
    assert sorted(removed) == ["away", "dist/fifo", "dist/index.html", "dist/up", "trick"]
    assert secret.read_text() == "x"
    assert (top / "node_modules/.bin/vite").read_text() == "ok"
    assert w.sweep(top, ROOT) == []


def test_sweep_gives_up_loudly_on_too_many_files(tmp_path):
    for n in range(5):
        (tmp_path / str(n)).write_text("")
    with pytest.raises(RuntimeError, match="more than 3 files"):
        w.sweep(tmp_path, ROOT, limit=3)


def test_a_flood_of_output_keeps_its_start_and_end():
    tail = w.Tail(1000)
    tail.add(b"first line\n")
    for _ in range(100):
        tail.add(b"x" * 300)
    tail.add(b"last line")
    value = tail.value()
    assert value.startswith(b"first line") and value.endswith(b"last line")
    assert b"bytes of output left out" in value and len(value) < 1700
    short = w.Tail(1000)
    short.add(b"all of it")
    assert short.value() == b"all of it"


def test_the_allow_list_matches_whole_names():
    allowed = ["registry.npmjs.org", ".modelmarket.dev"]
    assert w.host_allowed("registry.npmjs.org", allowed) and w.host_allowed("REGISTRY.npmjs.org.", allowed)
    assert w.host_allowed("atlas.modelmarket.dev", allowed)
    for host in ("modelmarket.dev", "evil-modelmarket.dev", "registry.npmjs.org.evil.com", "xregistry.npmjs.org", ""):
        assert not w.host_allowed(host, allowed)


def test_an_allowed_name_that_answers_with_a_private_address_is_not_dialled(monkeypatch):
    def answers(*addresses):
        return lambda *a: [(2, 1, 6, "", (ip, 443)) for ip in addresses]

    monkeypatch.setattr(w.socket, "getaddrinfo", answers("127.0.0.1", "10.0.0.8", "169.254.169.254", "172.18.0.1"))
    with pytest.raises(OSError):
        w.public_address("pypi.org")
    monkeypatch.setattr(w.socket, "getaddrinfo", answers("10.0.0.8", "151.101.0.223"))
    assert w.public_address("pypi.org") == "151.101.0.223"


def test_bytes_after_the_request_line_stay_in_the_socket():
    left, right = socket.socketpair()
    with left, right:
        left.sendall(json.dumps({"op": "connect"}).encode() + b"\nGET / HTTP/1.1\r\n")
        assert json.loads(w.read_line(right)) == {"op": "connect"}
        assert right.recv(100) == b"GET / HTTP/1.1\r\n"


def test_unknown_settings_stop_the_service(tmp_path):
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"classes": {"build": {"memory_mb": 2048}}, "image": "x"}))
    config = w.load_config(str(path))
    assert config["classes"]["build"]["memory_mb"] == 2048 and config["classes"]["build"]["slots"] == 1
    path.write_text(json.dumps({"alowed_uids": [0]}))
    with pytest.raises(SystemExit):
        w.load_config(str(path))


def test_who_asked_first_starts_first_and_who_leaves_does_not_block():
    slots = w.Slots(1)
    for who in "abcd":
        slots.join(who)
    assert not slots.take("b", 0) and slots.take("a", 0)
    assert not slots.take("b", 0)
    slots.leave("b")
    slots.give_back()
    assert not slots.take("d", 0) and slots.take("c", 0)
    slots.give_back()
    assert slots.take("d", 0)
    slots.give_back()
    assert slots.free == 1 and not slots.line


def test_waiting_threads_are_served_in_order():
    import threading
    slots, order = w.Slots(1), []
    slots.join("first")
    assert slots.take("first", 1)

    def wait(who):
        while not slots.take(who, 0.01):
            pass
        order.append(who)
        slots.give_back()

    threads = []
    for who in range(8):
        slots.join(who)
        threads.append(threading.Thread(target=wait, args=(who,)))
    for thread in reversed(threads):
        thread.start()
    slots.give_back()
    for thread in threads:
        thread.join(10)
    assert order == list(range(8))
