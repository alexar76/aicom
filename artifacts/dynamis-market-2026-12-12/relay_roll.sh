#!/usr/bin/env bash
# relay_roll.sh TAG — on competing-lab, from /opt/dynamis: build dynamis-server:TAG from the release folder
# /opt/dynamis/releases/TAG/server (a `git archive main` of dynamis/server), keep a copy of the live compose file,
# point server and store at the new image, add the market settings (probation enrollment, the hub's ML-DSA-65 key,
# the check record and the relay's hybrid key in /app/operator), and recreate only those two services.
# Rollback: cp releases/TAG/docker-compose.before.yml docker-compose.yml && docker compose up -d --no-deps server store
set -euo pipefail
TAG="$1"; HUB_PQ="$2"; cd /opt/dynamis
R="releases/$TAG"; test -d "$R/server"
docker image inspect "dynamis-server:$TAG" >/dev/null 2>&1 || docker build -q -t "dynamis-server:$TAG" "$R/server"
cp docker-compose.yml "$R/docker-compose.before.yml"
OLD="$(awk '/^  server:/{f=1} f&&/image:/{print $2; exit}' docker-compose.yml)"
echo "old image $OLD"
python3 - "$TAG" "$HUB_PQ" "$OLD" <<'EOF'
import re, sys
tag, pq, old = sys.argv[1:4]
s = open("docker-compose.yml").read()
assert s.count(f"image: {old}") == 2, "server and store must share one image"
s = s.replace(f"image: {old}", f"image: dynamis-server:{tag}")
anchor = re.search(r'\n( +)DYNAMIS_MODELMARKET_SIGNER_PUBKEY: [^\n]*\n', s)
assert anchor and "DYNAMIS_ENROLLMENT" not in s
pad = anchor.group(1)
add = (f'{pad}DYNAMIS_MODELMARKET_SIGNER_PQ_PUBKEY: "{pq}"\n{pad}DYNAMIS_ENROLLMENT: "probation"\n'
       f'{pad}DYNAMIS_CHECKS_FILE: /app/operator/checks.json\n{pad}DYNAMIS_RELAY_KEY_FILE: /app/operator/relay-signing-key.json\n')
s = s[:anchor.end()] + add + s[anchor.end():]
open("docker-compose.yml", "w").write(s)
EOF
docker compose config -q
docker compose up -d --no-deps server store
for i in $(seq 1 60); do
  [ "$(docker inspect -f '{{.State.Health.Status}}' dynamis-server-1 2>/dev/null)" = healthy ] && break; sleep 2
done
docker ps --format '{{.Names}}\t{{.Image}}\t{{.Status}}' | grep dynamis
