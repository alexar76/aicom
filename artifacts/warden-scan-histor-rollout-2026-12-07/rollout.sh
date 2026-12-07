#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

old=sha256:5d8efd5c2a2314157e93ed0664db48886c6f8fdf7d64ca7f986c31f4b0ce2978
baseline_file=b8046c7158adc05a1cb92d65f747656aa38fbcda22e8f823643841a17db7f37b
previous=okx-a2mcp:pre-warden-scan-input-20261207
candidate=okx-a2mcp:warden-scan-input-20261207
url=http://127.0.0.1:9485

test "$(docker inspect -f '{{.Image}}' okx-a2mcp)" = "$old"
test "$(docker exec okx-a2mcp sha256sum /app/src/mcp/profiles.js | cut -d' ' -f1)" = "$baseline_file"
python3 verify.py snapshot "$url" tools-before.json
docker tag "$old" "$previous"
docker build --pull=false --network=none --build-arg "BASE=$previous" \
    --label org.opencontainers.image.revision=b2d5f7ac8083fd95017d2eb697aa9c6b72f8f582 \
    -t "$candidate" -f - payload <<'DOCKERFILE'
ARG BASE=okx-a2mcp:pre-warden-scan-input-20261207
FROM ${BASE}
COPY profiles.js /app/src/mcp/profiles.js
RUN node --check /app/src/mcp/profiles.js
DOCKERFILE

test "$(docker inspect -f '{{.Image}}' okx-a2mcp)" = "$old"
python3 rollout_container.py okx-a2mcp --image "$candidate" --health "$url/health" | tee swap.json
if python3 verify.py gateway "$url" tools-before.json description.txt; then
    docker inspect -f 'GATEWAY LIVE {{.Image}} {{.State.Status}} restarts={{.RestartCount}}' okx-a2mcp
    docker exec okx-a2mcp sha256sum /app/src/mcp/profiles.js
    date -u +%FT%TZ
    exit 0
fi

holder="$(jq -er '.previous_container' swap.json)"
test "$(docker inspect -f '{{.Image}}' "$holder")" = "$old"
docker stop okx-a2mcp
docker rename okx-a2mcp okx-a2mcp-warden-scan-input-failed-20261207
docker rename "$holder" okx-a2mcp
docker start okx-a2mcp
echo "Gateway validation failed; previous container restored" >&2
exit 1
