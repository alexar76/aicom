#!/usr/bin/env bash
# HISTOR 0.14.14 on the HISTOR host: endpoints of a mass host (> HISTOR_REMOTE_HOT_HOST_MAX) never go hot.
# switch: scripts/ops/histor-momus/rebind.sh.
#
#   ./histor.sh build | switch | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd /opt/histor

old=sha256:46b56476df5ea460934ef4ece0ef36aa08f8b06280d981dff759bda18d24c187
base=histor-histor:pre-01414-20261216
candidate=histor-histor:01414-20261216
container=histor-histor-1
url=http://127.0.0.1:9490
compose=(docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml)

up() {
    local image="$1"
    docker tag "$image" histor-histor:latest || return 1
    "${compose[@]}" up -d --no-deps --no-build --pull never histor || return 1
    for _ in $(seq 1 60); do
        if [ "$(docker inspect -f '{{.State.Health.Status}}' "$container" 2>/dev/null)" = healthy ]; then
            test "$(docker inspect -f '{{.Image}}' "$container")" = "$image"
            return $?
        fi
        sleep 2
    done
    return 1
}

if [ "${1:-}" = rollback ]; then
    test "$(docker inspect -f '{{.Image}}' "$container")" = "$(cat "$D/image-id")"
    up "$old"
    echo "HISTOR restored $old"
    exit 0
fi

test "$(docker inspect -f '{{.Image}}' "$container")" = "$old"
test "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$old"
if [ "${1:-}" = build ]; then
    docker exec "$container" sh -c 'cd /app && sha256sum histor/__init__.py histor/config.py histor/remote_schedule.py' \
        | sort -k2 | diff -u - "$D/live.sha"
    docker tag "$old" "$base"
    docker build --pull=false --network=none --build-arg "BASE=$base" -t "$candidate" -f - "$D/histor" <<'DOCKERFILE'
ARG BASE
FROM ${BASE}
COPY __init__.py config.py remote_schedule.py /app/histor/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.14"; from histor.app import create_app; from histor.crawler import Crawler; from histor.remote_schedule import RemoteSchedule; from histor.config import Settings; assert hasattr(RemoteSchedule, "mass_hosts") and Settings.__dataclass_fields__["remote_hot_host_max"].default == 50 and hasattr(Crawler, "_remote_feed"); from histor.tls import client_context; from histor.lineage import record'
DOCKERFILE
    docker image inspect -f '{{.Id}}' "$candidate" | tee "$D/image-id"
    exit 0
fi

test "${1:-}" = switch
image="$(cat "$D/image-id")"
test "$(docker image inspect -f '{{.Id}}' "$candidate")" = "$image"
# A crawl blocks the switch; a remote run does not. Since 0.14.12 a remote run lasts ~60-90 s with 0.1 s between
# runs, so "no unfinished run at all" waited 45 min and more (2026-12-14). Every switch that day already cut a remote
# run that started between this check and the recreate: its committed reads stay (one transaction each), the reads
# in flight stay due, and the restart marks the run "interrupted".
active="$(docker exec histor-histor-postgres-1 sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT kind FROM runs WHERE finished_at IS NULL AND kind <> '"'"'remote'"'"' ORDER BY id"')"
if [ -n "$active" ] || systemctl is-active -q histor-witness-push.service histor-peers.service histor-backup.service histor-offhost-backup.service; then
    echo "HISTOR busy (unfinished runs: ${active:-none}); retry switch when idle"
    exit 75
fi
# Nor in the two minutes before the witness push: on 2026-12-14 the push of 11:15:22 UTC started after this check
# and failed when the recreate reset its connection; that cosigning round was lost until the next one.
next_push="$(date -d "$(systemctl show histor-witness-push.timer -p NextElapseUSecRealtime --value)" +%s 2>/dev/null || echo 0)"
if [ "$next_push" -gt 0 ] && [ $((next_push - $(date +%s))) -lt 120 ]; then
    echo "witness push due within two minutes; retry switch after it"
    exit 75
fi

check() {
    python3 - "$url" <<'PY'
import json, sys, time, urllib.error, urllib.request
url = sys.argv[1]
def get(path, timeout=20):
    try:
        with urllib.request.urlopen(url + path, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
code, health = get("/health")
assert code == 200 and health["ok"] and health["store"] == "postgresql" and health["version"] == "0.14.14", health
first = get("/api/v1/log/sth")[1]["treeSize"]
assert get("/api/v1/log/proof/consistency?first=4419348&second=%d" % first)[0] == 200
# The remote lane must be running again and keep publishing: a newer head within three minutes.
deadline = time.time() + 180
while time.time() < deadline:
    stats = get("/api/v1/stats", timeout=60)[1]
    size = get("/api/v1/log/sth")[1]["treeSize"]
    if stats.get("remotePolling", {}).get("enabled") and size > first:
        print("checks passed: head", first, "->", size)
        break
    time.sleep(10)
else:
    raise SystemExit("no newer signed head within three minutes")
PY
}

if up "$image" && check; then
    docker inspect -f 'HISTOR LIVE {{.Image}} health={{.State.Health.Status}} restarts={{.RestartCount}}' "$container"
    exit 0
fi

echo "HISTOR validation failed; restoring previous image" >&2
if up "$old"; then
    echo "HISTOR restored $old"
else
    echo "HISTOR rollback did not pass health" >&2
fi
exit 1
