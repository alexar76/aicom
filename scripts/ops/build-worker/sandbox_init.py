"""First process inside a job's container: reads the job from stdin, runs it, returns its exit code.

Runs as the same unprivileged user as the generated code, so nothing here is a security boundary.
It only prepares the environment and, for a server, makes its loopback port reachable from the
host side of the sandbox.
"""
import json
import os
import signal
import socket
import subprocess
import sys
import threading
import time

RELAY_PORT = 39000
STARTED = b"\x00aicom-job-started\n"


def relay(port, child):
    """0.0.0.0:RELAY_PORT -> 127.0.0.1:port, opened only once the product itself listens."""
    while child.poll() is None:
        try:
            socket.create_connection(("127.0.0.1", port), 1).close()
            break
        except OSError:
            time.sleep(0.1)
    else:
        return
    server = socket.create_server(("0.0.0.0", RELAY_PORT), backlog=64)
    while True:
        client, _ = server.accept()
        threading.Thread(target=serve, args=(client, port), daemon=True).start()


def serve(client, port):
    try:
        upstream = socket.create_connection(("127.0.0.1", port), 10)
        upstream.settimeout(None)
    except OSError:
        client.close()
        return

    def copy(src, dst):
        try:
            while chunk := src.recv(65536):
                dst.sendall(chunk)
        except OSError:
            pass
        try:
            dst.shutdown(socket.SHUT_WR)
        except OSError:
            pass

    back = threading.Thread(target=copy, args=(upstream, client), daemon=True)
    back.start()
    copy(client, upstream)
    back.join()
    client.close()
    upstream.close()


def main():
    spec = json.load(sys.stdin)
    scratch = "/scratch"
    for name in ("home", "tmp"):
        os.makedirs(f"{scratch}/{name}", exist_ok=True)
    env = {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "LANG": "C.UTF-8", **spec["env"]}
    env.update(HOME=f"{scratch}/home", TMPDIR=f"{scratch}/tmp", XDG_CACHE_HOME=f"{scratch}/cache",
               npm_config_cache=f"{scratch}/npm", PIP_CACHE_DIR=f"{scratch}/pip", **spec["forced_env"])
    sys.stderr.buffer.write(STARTED)
    sys.stderr.flush()
    try:
        child = subprocess.Popen(spec["argv"], cwd=spec["cwd"], env=env, stdin=subprocess.DEVNULL,
                                 start_new_session=True)
    except OSError as exc:
        print(f"[isolated worker] cannot start {spec['argv'][0]}: {exc}", file=sys.stderr)
        return 127

    def stop(*_):
        def finish():
            for sig, pause in ((signal.SIGTERM, 4), (signal.SIGKILL, 0)):
                try:
                    os.killpg(child.pid, sig)
                except OSError:
                    return
                time.sleep(pause)
        threading.Thread(target=finish, daemon=True).start()

    signal.signal(signal.SIGTERM, stop)
    if spec.get("port"):
        threading.Thread(target=relay, args=(spec["port"], child), daemon=True).start()
    while True:
        try:
            code = child.wait(1)
            break
        except subprocess.TimeoutExpired:
            continue
    return code if code >= 0 else 128 - code


if __name__ == "__main__":
    code = main()
    sys.stdout.flush()
    sys.stderr.flush()
    os._exit(code)
