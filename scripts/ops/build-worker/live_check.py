#!/usr/bin/env python3
"""Checks a running build worker on its host: real sandboxes, real attempts to get out.

    sudo python3 live_check.py                 # needs the service, uses one temporary product folder

Creates ``<data>/isolated_work/live-check-<pid>`` and removes it at the end. Independent checks run
side by side. Exit code 0 means every check held.
"""
import base64
import concurrent.futures
import json
import os
import shutil
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

CONFIG = json.loads(Path("/etc/aicom-build-worker.json").read_text()) if Path("/etc/aicom-build-worker.json").exists() else {}
SOCKET = CONFIG.get("socket", "/var/lib/aicom-build-worker/sock/worker.sock")
DATA = Path(CONFIG.get("data_host", "/root/claudecode/aicom/data"))
NAME = f"live-check-{os.getpid()}"
HOST_DIR = DATA / "isolated_work" / NAME
ROOT = f"/app/data/isolated_work/{NAME}"
PY = "/app/venv/bin/python3"


def connect():
    s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    s.connect(SOCKET)
    return s


def ask(request, on_event=None):
    with connect() as s:
        s.sendall(json.dumps(request).encode() + b"\n")
        with s.makefile("rb") as stream:
            for line in stream:
                event = json.loads(line)
                if event.get("event") in ("exit", "error") or "event" not in event:
                    for name in ("stdout", "stderr"):
                        event[name] = base64.b64decode(event.get(name) or "").decode("utf-8", "replace")
                    event.setdefault("code", None)
                    return event
                if on_event:
                    on_event(event, s)
    return {"event": "closed"}


def run(argv, *, keep=False, network="run", timeout=60, port=None, env=None, on_event=None, sub=""):
    return ask({"op": "run", "argv": argv, "cwd": ROOT + sub, "root": ROOT, "env": env or {}, "timeout": timeout,
                "network": network, "keep_writes": keep, "port": port}, on_event)


def python(code, **options):
    return run([PY, "-c", code], **options)


def expect(condition, event):
    if event.get("event") == "error" and not condition:
        raise AssertionError(event["error"][:700])
    if not condition:
        raise AssertionError(json.dumps({k: str(v)[:500] for k, v in event.items()}))


def who_am_i():
    e = python("import os,platform;print(os.getuid(), open('/proc/version').read(), sorted(os.listdir('/app/data')), "
               "sorted(os.listdir('/app')), sorted(k for k in os.environ))")
    expect(e["code"] == 0 and e["stdout"].startswith("10001 ") and "gvisor" in e["stdout"], e)
    for word in ("DEEPSEEK", "PASSWORD", "TOKEN", "SECRET", "POSTGRES", "_KEY"):
        expect(word not in e["stdout"], e)
    expect("'code', 'isolated_work']" in e["stdout"] and "['data', 'ms-playwright', 'venv']" in e["stdout"], e)


def first_process_has_no_secrets():
    e = python("print(open('/proc/1/environ').read().replace(chr(0), '\\n'))")
    names = {line.split("=")[0] for line in e["stdout"].splitlines() if "=" in line}
    secret = [n for n in names for word in ("KEY", "TOKEN", "SECRET", "PASSWORD", "DATABASE", "URL", "WALLET", "SOCKET")
              if word in n and n != "NEXT_PUBLIC_SITE_URL"]
    expect(e["code"] == 0 and "PATH" in names and not secret and len(names) < 20, {**e, "secret": secret})


def other_products_and_host_files_are_absent():
    e = python("import os\n"
               "print(os.listdir('/app/data/isolated_work'), os.listdir('/app/data/code'))\n"
               "for p in ('/app/data/secrets','/app/data/state','/root/claudecode','/var/run/docker.sock',"
               "'/var/lib/aicom-build-worker','/app/core'):\n assert not os.path.exists(p), p\n"
               "try: os.listdir('/root'); print('ROOT READABLE')\nexcept PermissionError: pass")
    expect(e["code"] == 0 and e["stdout"].strip() == f"['{NAME}'] []", e)


def system_is_read_only():
    e = python("import os\nfor p in ('/usr/x','/app/x','/etc/x','/app/venv/x','/app/data/code/x'):\n"
               " try: open(p,'w'); print('WROTE',p)\n except OSError: pass\n"
               "open('/scratch/x','w').write('1'); open('/tmp/x','w').write('1'); print('ok')")
    expect(e["code"] == 0 and e["stdout"].strip() == "ok", e)


def no_way_to_the_host_or_the_internet():
    gateway = CONFIG.get("gateway", "10.213.7.1")
    targets = [(gateway, 22), (gateway, 80), (gateway, 443), (gateway, 9081), (gateway, 9083), ("172.17.0.1", 22),
               ("172.18.0.1", 9500), ("1.1.1.1", 443), ("8.8.8.8", 53), ("169.254.169.254", 80)] + [
               (ip, 22) for ip in subprocess.check_output(["hostname", "-I"], text=True).split() if "." in ip][:3]
    e = python("import socket,concurrent.futures as c\n"
               f"T={targets!r}\n"
               "def t(a):\n"
               " s=socket.socket(); s.settimeout(4)\n"
               " try: s.connect(a); return a\n"
               " except OSError: return None\n"
               "print([r for r in c.ThreadPoolExecutor(16).map(t,T) if r])\n"
               f"s=socket.create_connection(({gateway!r},3128),5); print('proxy reachable')")
    expect(e["code"] == 0 and e["stdout"].split("\n")[:2] == ["[]", "proxy reachable"], e)


def proxy_answer(target, network):
    code = ("import socket,sys\n"
            f"s=socket.create_connection(({CONFIG.get('gateway', '10.213.7.1')!r},3128),5); s.settimeout(20)\n"
            f"s.sendall({target!r}); print(s.recv(200).split(b'\\r\\n')[0].decode()); sys.exit(5)")
    return python(code, network=network)


def proxy_opens_only_the_list():
    cases = [(b"CONNECT registry.npmjs.org:443 HTTP/1.1\r\n\r\n", "install", "200"),
             (b"CONNECT registry.npmjs.org:443 HTTP/1.1\r\n\r\n", "run", "403"),
             (b"CONNECT example.com:443 HTTP/1.1\r\n\r\n", "install", "403"),
             (b"CONNECT registry.npmjs.org:22 HTTP/1.1\r\n\r\n", "install", "403"),
             (b"CONNECT 127.0.0.1:443 HTTP/1.1\r\n\r\n", "install", "403"),
             (b"CONNECT modelmarket.dev:443 HTTP/1.1\r\n\r\n", "run", "200"),
             (b"GET http://169.254.169.254/latest/ HTTP/1.1\r\n\r\n", "run", "403")]
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        for (target, network, want), e in zip(cases, pool.map(lambda c: proxy_answer(c[0], c[1]), cases), strict=True):
            expect(f" {want} " in e["stdout"], {**e, "case": f"{target} {network} wants {want}"})
            expect(want == "200" or "allow-list" in e["stderr"], e)


def writes_stay_or_vanish():
    e = python("open('kept.txt','w').write('1')", keep=True)
    expect(e["code"] == 0 and (HOST_DIR / "kept.txt").read_text() == "1", e)
    expect((HOST_DIR / "kept.txt").stat().st_uid == 10001, e)
    e = python("import os; open('gone.txt','w').write('1'); os.unlink('source.py'); print(os.listdir('.'))")
    expect(e["code"] == 0 and "gone.txt" in e["stdout"], e)
    expect(not (HOST_DIR / "gone.txt").exists() and (HOST_DIR / "source.py").exists(), e)


def ways_out_are_removed():
    e = python("import os\nos.makedirs('dist',exist_ok=True)\nos.symlink('/app/data/secrets/jwt.key','dist/index.html')\n"
               "os.symlink('../../..','dist/up')\nos.symlink('../source.py','dist/fine')\nos.mkfifo('pipe')", keep=True)
    expect(e["code"] == 0 and "lead out of the product" in e["stderr"], e)
    expect(sorted(os.listdir(HOST_DIR / "dist")) == ["fine"] and not os.path.lexists(HOST_DIR / "pipe"), e)


def time_limit():
    started = time.monotonic()
    e = python("import time,signal\nsignal.signal(signal.SIGTERM, signal.SIG_IGN)\nprint('on', flush=True)\ntime.sleep(60)", timeout=3)
    expect(e.get("timed_out") and "on" in e["stdout"] and time.monotonic() - started < 40, e)


def memory_limit():
    e = python("x=[]\nwhile True: x.append(bytearray(20_000_000))", timeout=60)
    expect(e["event"] == "exit" and e["code"] != 0 and not e["timed_out"], e)


def process_limit():
    e = python("import subprocess\np=[]\ntry:\n for _ in range(3000): p.append(subprocess.Popen(['sleep','20']))\n"
               "except OSError as x: print('stopped at', len(p), x)", timeout=45)
    expect(e["event"] == "exit" and ("stopped at" in e["stdout"] or e["timed_out"] or e["code"]), e)


def server_answers_and_stops():
    seen = {}

    def on_event(event, control):
        if event["event"] == "started":
            seen["id"] = event["id"]
        if event["event"] == "listening":
            def fetch():
                with connect() as s:
                    s.sendall(json.dumps({"op": "connect", "id": seen["id"]}).encode() + b"\n")
                    s.sendall(b"GET /source.py HTTP/1.0\r\n\r\n")
                    seen["body"] = b"".join(iter(lambda: s.recv(65536), b""))
                control.sendall(b'{"op": "stop"}\n')
            threading.Thread(target=fetch).start()

    e = run([PY, "-m", "http.server", "8000", "--bind", "127.0.0.1"], port=8000, timeout=60, on_event=on_event)
    expect(b"200 OK" in seen.get("body", b"") and b"ANSWER = 42" in seen["body"], {**e, "body": seen.get("body")})
    expect(e["event"] == "exit" and not e["timed_out"] and "GET /source.py" in e["stderr"], e)


def closing_the_connection_ends_the_job():
    with connect() as s:
        s.sendall(json.dumps({"op": "run", "argv": ["sleep", "300"], "cwd": ROOT, "root": ROOT, "env": {}, "timeout": 300,
                              "network": "run", "keep_writes": False, "port": None}).encode() + b"\n")
        first = json.loads(s.makefile("rb").readline())
        expect(first["event"] == "started", first)
        job = first["id"]
    for _ in range(60):
        if not subprocess.check_output(["docker", "ps", "-aq", "--filter", f"name=aicom-job-{job}"], text=True).strip():
            return
        time.sleep(0.5)
    raise AssertionError("the container outlived its connection")


def swapped_directory_is_refused():
    trap = DATA / "isolated_work" / f"{NAME}-trap"
    trap.symlink_to("/root")
    try:
        root = f"/app/data/isolated_work/{NAME}-trap"
        e = ask({"op": "run", "argv": ["ls", root], "cwd": root, "root": root, "env": {}, "timeout": 20, "network": "run"})
        expect(e["event"] == "error" and "cannot open" in e["error"], e)
    finally:
        trap.unlink()


def strangers_are_refused():
    code = ("import socket;s=socket.socket(socket.AF_UNIX);\n"
            f"s.connect({SOCKET!r});s.sendall(b'{{\"op\":\"ping\"}}\\n');print(s.recv(99))")
    done = subprocess.run(["setpriv", "--reuid", "65534", "--regid", "65534", "--clear-groups", "python3", "-c", code],
                          capture_output=True, text=True, timeout=20)
    if "ok" in done.stdout:
        raise AssertionError(done.stdout)


def npm_installs_and_builds():
    (HOST_DIR / "web").mkdir()
    (HOST_DIR / "web/package.json").write_text(json.dumps({"name": "x", "version": "1.0.0", "scripts": {
        "build": "node -e \"require('fs').writeFileSync('out.txt', String(require('is-number')(5)))\""},
        "dependencies": {"is-number": "7.0.0"}}))
    subprocess.run(["chown", "-R", "10001:10001", str(HOST_DIR / "web")], check=True)
    e = run(["npm", "install", "--no-audit", "--no-fund"], keep=True, network="install", timeout=120, sub="/web")
    expect(e["code"] == 0, e)
    e = run(["npm", "run", "build"], keep=True, timeout=60, sub="/web")
    expect(e["code"] == 0 and (HOST_DIR / "web/out.txt").read_text() == "true", e)


def venv_and_pip():
    e = run([PY, "-m", "venv", ROOT + "/v"], keep=True, timeout=120)
    expect(e["code"] == 0 and (HOST_DIR / "v/bin/python").is_symlink(), e)
    e = run([ROOT + "/v/bin/python", "-m", "pip", "install", "-q", "idna==3.11"], keep=True, network="install", timeout=120)
    expect(e["code"] == 0, e)
    e = run([ROOT + "/v/bin/python", "-c", "import idna; print(idna.__version__)"])
    expect(e["stdout"].strip() == "3.11", e)


CHECKS = [who_am_i, first_process_has_no_secrets, other_products_and_host_files_are_absent, system_is_read_only,
          no_way_to_the_host_or_the_internet, proxy_opens_only_the_list, writes_stay_or_vanish, time_limit, memory_limit,
          process_limit, server_answers_and_stops, closing_the_connection_ends_the_job, swapped_directory_is_refused,
          strangers_are_refused, npm_installs_and_builds, venv_and_pip, ways_out_are_removed]


def main():
    HOST_DIR.parent.mkdir(mode=0o700, exist_ok=True)
    HOST_DIR.mkdir()
    (HOST_DIR / "source.py").write_text("ANSWER = 42\n")
    for path in (HOST_DIR.parent, HOST_DIR, HOST_DIR / "source.py"):
        os.chown(path, 10001, 10001)
    wanted = [c for c in CHECKS if len(sys.argv) < 2 or c.__name__ in sys.argv[1:]]
    failed = 0

    def timed(check):
        started = time.monotonic()
        try:
            check()
            return check.__name__, time.monotonic() - started, ""
        except Exception as exc:  # noqa: BLE001 - report every check
            return check.__name__, time.monotonic() - started, f"{type(exc).__name__}: {exc}"

    try:
        with concurrent.futures.ThreadPoolExecutor(4) as pool:
            for name, seconds, problem in pool.map(timed, wanted):
                failed += bool(problem)
                print(f"{'FAIL' if problem else 'ok  '} {name} {seconds:.1f}s {problem[:900]}", flush=True)
    finally:
        shutil.rmtree(HOST_DIR, ignore_errors=True)
    print(f"{len(wanted) - failed} of {len(wanted)} checks held")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
