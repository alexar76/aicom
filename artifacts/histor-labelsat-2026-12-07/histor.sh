#!/usr/bin/env bash
# histor.sh build|switch|rollback — HISTOR onto main's histor package (0.14.2): labelsAt in /api/v1/servers/<id>?at=,
# plus main's other changes not yet running (histor sarif CLI, peer cross-check revision preference, version string,
# the scanner's optional ruleset `code` field). Image FROM the running one with seven files overlaid; the running
# image is kept as histor-histor:pre-labelsat-20261207. Adapted from /root/histor-vet402-rollout-20261206/histor.sh.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd /opt/histor

old=sha256:8d65b7c87b4f248c0d6dae181aee4952e37d672490aa2180541854cfc4af0739
base=histor-histor:pre-labelsat-20261207
candidate=histor-histor:labelsat-20261207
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
        /app/histor/digest_xcheck.py /app/histor/store.py /app/scanner/scan.mjs | diff -u - <(cat <<'EOT'
f9e4588f786606e9e04731ba505f626a0451597fe73582d1414cc5c81404a795  /app/histor/__init__.py
4956d625d2cf6d957fe8e94e6058ee8146c21d538b5f07a2d049b9d3848ce6e9  /app/histor/__main__.py
3a4c4dd879de0277b6663e5a49ecc24acc45124d9b0ea16a71f104b12d58589e  /app/histor/app.py
332647c137bfd3a7995445eb8c3865c54ba28dfd0ec88c1b35ea9e0abb9f6253  /app/histor/digest_xcheck.py
aab53cb8b779644d60cdf9969a27882257bcf2a0dcba608cc7915317a6eedc1d  /app/histor/store.py
33089e305a26a23aa19ef80eed3bdf81f898477174d26004fc3ff0f8886d34bc  /app/scanner/scan.mjs
EOT
)
    ! docker exec "$container" test -e /app/histor/sarif_export.py
    (cd "$D/files" && sha256sum -c --quiet "$D/files.sha256")
    docker tag "$old" "$base"
    docker build --pull=false --network=none --build-arg "BASE=$base" -t "$candidate" -f - "$D/files" <<'EOT'
ARG BASE
FROM ${BASE}
COPY __init__.py __main__.py app.py digest_xcheck.py store.py sarif_export.py /app/histor/
COPY scan.mjs /app/scanner/scan.mjs
RUN python -B -c 'from histor.app import create_app; from histor.store import Store; from histor import digest_xcheck, sarif_export, __version__; assert Store.labels_around and digest_xcheck.reads_in_revision and __version__ == "0.14.2"'
EOT
    docker run --rm --network none --entrypoint sh "$candidate" -c 'cd /app && sha256sum histor/__init__.py histor/__main__.py histor/app.py histor/digest_xcheck.py histor/store.py histor/sarif_export.py scanner/scan.mjs' \
        | sed 's#histor/##; s#scanner/##' | sort -k2 | diff -u - <(sort -k2 "$D/files.sha256")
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
