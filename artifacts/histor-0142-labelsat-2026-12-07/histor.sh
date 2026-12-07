#!/usr/bin/env bash
# HISTOR 0.14.2 on the HISTOR host: labelsAt in /api/v1/servers/<id>?at= (plus the 0.14.2 version, `histor sarif` and
# the peer cross-check revision preference already in main). Built from the exact production image with the six
# changed runtime files overlaid, as artifacts/histor-vet402-rollout-2026-12-06/histor.sh did; the previous image keeps
# a rollback tag. The switch refuses while a run is unfinished (the nightly crawl) and restores the previous image if
# the checks fail. After a switch: scripts/ops/histor-momus/rebind.sh.
#
#   ./histor.sh build      # check the production files, build the candidate, write image-id
#   ./histor.sh switch     # only when no run is unfinished
#   ./histor.sh rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd /opt/histor

old=sha256:8d65b7c87b4f248c0d6dae181aee4952e37d672490aa2180541854cfc4af0739
base=histor-histor:pre-0142-labelsat-20261207
candidate=histor-histor:0142-labelsat-20261207
container=histor-histor-1
url=http://127.0.0.1:9490
compose=(docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml)

up() {
    local image="$1"
    docker tag "$image" histor-histor:latest || return 1
    "${compose[@]}" up -d --no-deps --no-build --pull never histor || return 1
    for _ in $(seq 1 36); do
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
    docker exec "$container" sha256sum /app/histor/__init__.py /app/histor/__main__.py /app/histor/app.py \
        /app/histor/digest_xcheck.py /app/histor/store.py | diff -u - <(cat <<'EOF'
f9e4588f786606e9e04731ba505f626a0451597fe73582d1414cc5c81404a795  /app/histor/__init__.py
4956d625d2cf6d957fe8e94e6058ee8146c21d538b5f07a2d049b9d3848ce6e9  /app/histor/__main__.py
3a4c4dd879de0277b6663e5a49ecc24acc45124d9b0ea16a71f104b12d58589e  /app/histor/app.py
332647c137bfd3a7995445eb8c3865c54ba28dfd0ec88c1b35ea9e0abb9f6253  /app/histor/digest_xcheck.py
aab53cb8b779644d60cdf9969a27882257bcf2a0dcba608cc7915317a6eedc1d  /app/histor/store.py
EOF
)
    docker tag "$old" "$base"
    docker build --pull=false --network=none --build-arg "BASE=$base" -t "$candidate" -f - "$D/histor" <<'EOF'
ARG BASE
FROM ${BASE}
COPY __init__.py __main__.py app.py digest_xcheck.py store.py sarif_export.py /app/histor/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.2"; from histor.app import create_app; from histor.store import Store; assert Store.labels_around; import histor.sarif_export, histor.digest_xcheck'
EOF
    docker image inspect -f '{{.Id}}' "$candidate" | tee "$D/image-id"
    exit 0
fi

test "${1:-}" = switch
image="$(cat "$D/image-id")"
test "$(docker image inspect -f '{{.Id}}' "$candidate")" = "$image"
active="$(docker exec histor-histor-postgres-1 sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT kind FROM runs WHERE finished_at IS NULL ORDER BY id"')"
if [ -n "$active" ] || systemctl is-active -q histor-witness-push.service histor-peers.service; then
    echo "HISTOR busy (unfinished runs: ${active:-none}); retry switch when idle"
    exit 75
fi

# labelsAt for a read we know: ca.bakhour/profitcollector, HISTOR's 25-tool read of 2026-12-04T16:40:24Z (change 274530).
check() {
    curl -fsS --max-time 10 "$url/health" | jq -e 'select(.ok and .store == "postgresql")' >/dev/null &&
    curl -fsS --max-time 20 "$url/api/v1/servers/a5dc1bbcd9111e97?at=2026-12-04T17:00:00Z" |
        jq -e '.labelsAt.atOrBefore | length > 0 and all(.observed_at == "2026-12-04T16:40:24Z")' >/dev/null
}

if up "$image" && check; then
    docker inspect -f 'HISTOR LIVE {{.Image}} health={{.State.Health.Status}} restarts={{.RestartCount}}' "$container"
    curl -fsS --max-time 10 "$url/health" | jq -c '{ok,tree_size,store,profile}'
    exit 0
fi

echo "HISTOR validation failed; restoring previous image" >&2
if up "$old"; then
    echo "HISTOR restored $old"
else
    echo "HISTOR rollback did not pass health" >&2
fi
exit 1
