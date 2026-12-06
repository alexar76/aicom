#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

old=sha256:e08a8b598323e08f5b8dbb2df4004930f0d6ee69172a5a78907308cd82560aff
base=okx-a2mcp:pre-vet402-auto-20261206
candidate=okx-a2mcp:vet402-auto-20261206
url=http://127.0.0.1:9485

test "$(docker inspect -f '{{.Image}}' okx-a2mcp)" = "$old"
docker exec okx-a2mcp sha256sum /app/src/app.js /app/src/mcp/server.js /app/src/x402.js | diff -u - <(cat <<'EOF'
a203019a1bce555dd7a0c6e12cfa6c3f1070a1bc57fe8cc8fc8fb870296bd646  /app/src/app.js
c0f695103ed03c8aa7bbc9e8a3f283c29216e89b8e661f3a34b2b2ecb8fc23c4  /app/src/mcp/server.js
00da6127ae6aedef314a4325264eed43ddc21aa9fd4560c2af3fae3695ef98f7  /app/src/x402.js
EOF
)
docker tag "$old" "$base"
docker build --pull=false --network=none --build-arg "BASE=$base" -t "$candidate" -f - src <<'EOF'
ARG BASE
FROM ${BASE}
COPY app.js x402.js /app/src/
COPY mcp/server.js /app/src/mcp/server.js
RUN node --check /app/src/app.js && node --check /app/src/x402.js && node --check /app/src/mcp/server.js
EOF
test "$(docker inspect -f '{{.Image}}' okx-a2mcp)" = "$old"
python3 rollout_container.py okx-a2mcp --image "$candidate" --health "$url/health" | tee gateway-swap.json
if python3 verify.py gateway "$url" && curl -fsS --max-time 10 "$url/a2mcp" >/dev/null; then
    docker inspect -f 'GATEWAY LIVE {{.Image}} {{.State.Status}} restarts={{.RestartCount}}' okx-a2mcp
    exit 0
fi

previous="$(jq -er '.previous_container' gateway-swap.json)"
test "$(docker inspect -f '{{.Image}}' "$previous")" = "$old"
docker stop okx-a2mcp
docker rename okx-a2mcp okx-a2mcp-vet402-auto-failed-20261206
docker rename "$previous" okx-a2mcp
docker start okx-a2mcp
echo "Gateway validation failed; previous container restored" >&2
exit 1
