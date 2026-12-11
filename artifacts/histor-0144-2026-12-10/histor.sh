#!/usr/bin/env bash
# HISTOR 0.14.4 on the HISTOR host (151.243.171.216): production ran the head-guard image built from 93f9a77f3,
# which still said 0.14.3 and lacked three files of main: digest_xcheck.py and peers.py of d8a015134 (servers closed
# by robots.txt, other observers' reads of them in /datasets/peers/unread) and subregistry.py of 2fd34d1d0 (a 400
# answer carries only the sentence it was raised with). Built from the exact production image with the four files
# of main overlaid (the same pattern as artifacts/histor-0143-2026-12-09/histor.sh); the previous image keeps a
# rollback tag. The switch refuses while a run is unfinished or a backup, peers run or witness push is running,
# and restores the previous image if the checks fail. After a switch: install peers_check.sh as
# /usr/local/sbin/histor-peers, then scripts/ops/histor-momus/rebind.sh (image on the MOMUS host, tagged, first).
#
#   ./histor.sh build      # check the production files, build the candidate, write image-id
#   ./histor.sh switch     # only when no run is unfinished
#   ./histor.sh rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd /opt/histor

old=sha256:8904376d2c59b09858018617b2d5645a5ad456195ff634119c60c5e9bb03f800
base=histor-histor:pre-0144-20261210
candidate=histor-histor:0144-20261210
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
    docker exec "$container" sh -c 'cd /app && sha256sum histor/__init__.py histor/digest_xcheck.py histor/peers.py histor/subregistry.py' | diff -u - <(cat <<'SUMS'
846d137eab63be5e33f9effcfdf2340d4c3ce3dce430db4c21121e527f013c4c  histor/__init__.py
64df0b4bc1fd7d8fa75016c1ed4f96a782755202837792c6cfdaf04a912d413b  histor/digest_xcheck.py
2665d3b53ced3ad399c98629e50a3e646d353195643f7f6f5b13c91961c6a5b1  histor/peers.py
ffb9a5a3cc1773a7627e0bfbc0a00064dff1e55fa89d15d7e0ca6ac61edcffa6  histor/subregistry.py
SUMS
)
    docker tag "$old" "$base"
    docker build --pull=false --network=none --build-arg "BASE=$base" -t "$candidate" -f - "$D/histor" <<'DOCKERFILE'
ARG BASE
FROM ${BASE}
COPY __init__.py digest_xcheck.py peers.py subregistry.py /app/histor/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.4"; from histor.app import create_app; from histor.peers import write_unread; from histor.subregistry import BadRequest; assert BadRequest("x").reason == "x"; import histor.digest_xcheck, histor.head_guard'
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

# The version, the store, the three proof cases (a label beside the lost stretch 410, the first re-appended label
# 200, the proof from the witnessed size 200) and the robots statistics route of d8a015134.
check() {
    python3 - "$url" <<'PY'
import json, sys, urllib.error, urllib.request
url = sys.argv[1]
def get(path, timeout=20):
    try:
        with urllib.request.urlopen(url + path, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
code, health = get("/health")
assert code == 200 and health["ok"] and health["store"] == "postgresql" and health["version"] == "0.14.4", health
size = get("/api/v1/log/sth")[1]["treeSize"]
code, body = get("/api/v1/log/proof/inclusion?leaf_index=4418600&tree_size=%d" % size)
assert code == 410 and "no longer holds" in body["detail"], (code, body)
assert get("/api/v1/log/proof/inclusion?leaf_index=4419348&tree_size=%d" % size)[0] == 200
assert get("/api/v1/log/proof/consistency?first=4419348&second=%d" % size)[0] == 200
assert get("/api/v1/stats/robots", timeout=60)[0] == 200
print("checks passed at tree size", size)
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
