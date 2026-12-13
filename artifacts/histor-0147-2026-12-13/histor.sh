#!/usr/bin/env bash
# HISTOR 0.14.7 on the HISTOR host: a differing signed statement is re-read before it stands (the server moves to the
# front of the remote queue when its last read predates the statement's check), and /declared shows the read age.
# Built from the exact production image (408145e7, 0.14.6) with three files of main overlaid: __init__.py, crawler.py
# and pages.py. The previous image keeps a rollback tag. Same switch, checks and rollback as 0.14.5; after a
# switch: scripts/ops/histor-momus/rebind.sh.
#
#   ./histor.sh build | switch | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd /opt/histor

old=sha256:408145e7f35653122b796a75874c2c963ee777356dc72540ed653e54645f410c
base=histor-histor:pre-0147-20261213
candidate=histor-histor:0147-20261213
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
    docker exec "$container" sh -c 'cd /app && sha256sum histor/__init__.py histor/crawler.py histor/pages.py' \
        | diff -u - "$D/live.sha"
    docker tag "$old" "$base"
    docker build --pull=false --network=none --build-arg "BASE=$base" -t "$candidate" -f - "$D/histor" <<'DOCKERFILE'
ARG BASE
FROM ${BASE}
COPY __init__.py crawler.py pages.py /app/histor/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.7"; from histor.app import create_app; from histor.crawler import Crawler; assert hasattr(Crawler, "recheck_differing_doors"); import inspect, histor.pages as p; assert "readBeforeStatement" in inspect.getsource(p.declared_json); from histor.remote_schedule import RemoteSchedule as R; assert hasattr(R, "_due_from_prefix")'
DOCKERFILE
    docker image inspect -f '{{.Id}}' "$candidate" | tee "$D/image-id"
    exit 0
fi

test "${1:-}" = switch
image="$(cat "$D/image-id")"
test "$(docker image inspect -f '{{.Id}}' "$candidate")" = "$image"
active="$(docker exec histor-histor-postgres-1 sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT kind FROM runs WHERE finished_at IS NULL ORDER BY id"')"
if [ -n "$active" ] || systemctl is-active -q histor-witness-push.service histor-peers.service histor-backup.service histor-offhost-backup.service; then
    echo "HISTOR busy (unfinished runs: ${active:-none}); retry switch when idle"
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
assert code == 200 and health["ok"] and health["store"] == "postgresql" and health["version"] == "0.14.7", health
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
