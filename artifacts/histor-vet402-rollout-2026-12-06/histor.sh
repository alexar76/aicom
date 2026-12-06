#!/usr/bin/env bash
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd /opt/histor

old=sha256:53b0bcd8cc85d2714e6ec655f96cc82768722daee7d72bff90b4ca0b8831f958
base=histor-histor:pre-vet402-auto-20261206
candidate=histor-histor:vet402-auto-20261206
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
    docker exec "$container" sha256sum /app/histor/app.py /app/histor/service.py /app/histor/delivery_links.py | diff -u - <(cat <<'EOF'
9405579ca6dc710e7362d9a7e042993d05fb9a749ee2c3a700024018170e5df0  /app/histor/app.py
7bec6e68173085375ee1e1639414436f4c8ac97ac279b972c3f8b8ff30300072  /app/histor/service.py
d93d06e64ee0921d523fd0c278df870a8e228bfeb83c2499982409aa9883ea9c  /app/histor/delivery_links.py
EOF
)
    docker tag "$old" "$base"
    docker build --pull=false --network=none --build-arg "BASE=$base" -t "$candidate" -f - "$D/histor" <<'EOF'
ARG BASE
FROM ${BASE}
COPY app.py service.py delivery_links.py /app/histor/
RUN python -B -c 'from histor.app import create_app; from histor.delivery_links import DeliveryLinks; assert DeliveryLinks'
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

if up "$image" \
    && python3 "$D/verify.py" histor "$url" \
    && docker exec -i "$container" python -B - installed < "$D/verify.py" \
    && curl -fsS --max-time 10 "$url/health" | jq -e '{ok,tree_size,store,profile} | select(.ok and .store == "postgresql")'; then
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
