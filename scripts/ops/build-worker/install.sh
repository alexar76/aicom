#!/usr/bin/env bash
# install.sh — put the build worker on a Docker host. Safe to run again. Run as root from this folder.
#
# Needs runsc, containerd-shim-runsc-v1 and the folder gvisor-bin in /usr/local/bin (see README.md). The distribution package
# is not used: its installer restarts Docker, and every container on the host with it.
set -euo pipefail
cd "$(dirname "$0")"
[[ $EUID -eq 0 ]] || { echo "run as root" >&2; exit 1; }
for tool in runsc containerd-shim-runsc-v1 gvisor-bin/gvisor_sentry; do
  [[ -x /usr/local/bin/$tool ]] || { echo "/usr/local/bin/$tool is missing" >&2; exit 1; }
done

# Two runtimes: one writes through to the product directory, one keeps every write in memory.
python3 -I - <<'PY'
import json, os, pathlib
path = pathlib.Path("/etc/docker/daemon.json")
config = json.loads(path.read_text()) if path.exists() else {}
wanted = {
    "runsc-job": {"path": "/usr/local/bin/runsc", "runtimeArgs": ["--overlay2=none"]},
    "runsc-job-discard": {"path": "/usr/local/bin/runsc", "runtimeArgs": ["--overlay2=all:memory"]},
}
if {name: config.get("runtimes", {}).get(name) for name in wanted} != wanted:
    config.setdefault("runtimes", {}).update(wanted)
    path.parent.mkdir(exist_ok=True)
    fresh = path.with_suffix(".json.next")
    fresh.write_text(json.dumps(config, indent=2) + "\n")
    os.replace(fresh, path)
    print("daemon.json: runtimes added")
PY
dockerd --validate --config-file /etc/docker/daemon.json >/dev/null
before=$(docker ps -q | sort | sha256sum)
systemctl reload docker   # SIGHUP: reads the runtimes, leaves the containers alone
for _ in $(seq 20); do docker info --format '{{json .Runtimes}}' | grep -q runsc-job-discard && break; sleep 0.5; done
docker info --format '{{json .Runtimes}}' | grep -q runsc-job-discard
[[ "$before" == "$(docker ps -q | sort | sha256sum)" ]] || echo "note: the list of running containers changed during the reload" >&2

install -d -m 0755 /opt/aicom-build-worker
install -m 0644 aicom_build_worker.py sandbox_init.py Dockerfile README.md /opt/aicom-build-worker/
[[ -f /etc/aicom-build-worker.json ]] || { echo '{}' > /etc/aicom-build-worker.json; chmod 0644 /etc/aicom-build-worker.json; }
install -d -m 0711 /var/lib/aicom-build-worker /var/lib/aicom-build-worker/sock
install -m 0644 aicom-build-worker.service /etc/systemd/system/
systemctl daemon-reload
systemctl enable -q aicom-build-worker
systemctl restart aicom-build-worker
for _ in $(seq 30); do [[ -S /var/lib/aicom-build-worker/sock/worker.sock ]] && break; sleep 0.5; done
systemctl is-active aicom-build-worker
