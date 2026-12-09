#!/usr/bin/env bash
# HISTOR 0.14.3 on the HISTOR host (151.243.171.216 since 2026-12-08): a proof that needs a tree node the log does not
# hold answers 410, and a witness can be paused in the witnesses file. Built from the exact production image with the
# three changed runtime files overlaid, as artifacts/histor-0142-labelsat-2026-12-07/histor.sh did; the previous image
# keeps a rollback tag. The switch refuses while a run is unfinished (the nightly crawl) or a backup or witness push is
# running, and restores the previous image if the checks fail. After a switch: scripts/ops/histor-momus/rebind.sh (the
# image has to be on the MOMUS host with a tag first, or its hourly cleanup removes it).
#
#   ./histor.sh build      # check the production files, build the candidate, write image-id
#   ./histor.sh switch     # only when no run is unfinished
#   ./histor.sh rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd /opt/histor

old=sha256:6885e25aec1832ab8bd9020d12f0ac073cca86653c40007dba325f7ad1eec8fb
base=histor-histor:pre-0143-20261209
candidate=histor-histor:0143-20261209
container=histor-histor-1
url=http://127.0.0.1:9490
compose=(docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml)

up() {
    local image="$1"
    docker tag "$image" histor-histor:latest || return 1
    "${compose[@]}" up -d --no-deps --no-build --pull never histor || return 1
    for _ in $(seq 1 45); do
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
    docker exec "$container" sha256sum /app/histor/__init__.py /app/histor/app.py /app/histor/cosign_cli.py | diff -u - <(cat <<'SUMS'
6d3b690b07e442ecbf5cc25511fe341e10c3d1ca7f443f20d7f341632b0d2bb9  /app/histor/__init__.py
1e3a5595afa99f5f126b173eb3d12857bbf45122e0029ad3d20706db0f400451  /app/histor/app.py
f30c51f0d5595f8e35e3699cf72b0bb24b217c92cddfc6b977977bbb58b6dc24  /app/histor/cosign_cli.py
SUMS
)
    docker tag "$old" "$base"
    docker build --pull=false --network=none --build-arg "BASE=$base" -t "$candidate" -f - "$D/histor" <<'DOCKERFILE'
ARG BASE
FROM ${BASE}
COPY __init__.py app.py cosign_cli.py /app/histor/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.3"; from histor.app import create_app, LOST_NODE; import histor.cosign_cli as c; assert "paused" in c.WitnessTarget.__dataclass_fields__'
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

# The version, the store, and the three proof cases: a label beside the lost stretch (410), the first re-appended
# label (200) and the proof the witnesses ask for, from the size they held on 2026-12-08 (200).
check() {
    python3 - "$url" <<'PY'
import json, sys, urllib.error, urllib.request
url = sys.argv[1]
def get(path):
    try:
        with urllib.request.urlopen(url + path, timeout=20) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
code, health = get("/health")
assert code == 200 and health["ok"] and health["store"] == "postgresql" and health["version"] == "0.14.3", health
size = get("/api/v1/log/sth")[1]["treeSize"]
code, body = get("/api/v1/log/proof/inclusion?leaf_index=4418600&tree_size=%d" % size)
assert code == 410 and "no longer holds" in body["detail"], (code, body)
assert get("/api/v1/log/proof/inclusion?leaf_index=4419348&tree_size=%d" % size)[0] == 200
assert get("/api/v1/log/proof/consistency?first=4419348&second=%d" % size)[0] == 200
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
