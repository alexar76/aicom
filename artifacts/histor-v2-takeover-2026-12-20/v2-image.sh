#!/usr/bin/env bash
# Log v2 onto the main log's image (same HISTOR 0.14.16 code, vendored WARDEN 0.43.5 instead of 0.39.0).
#   ./v2-image.sh switch | rollback        (run on histor-new, from the kit directory)
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd /opt/histor-log-v2
main_tag=histor-histor:01416-20261219; main_id=sha256:4b3afaeb3d0217f679263ed55865d4cf35b12afd4614d7eab521cab50f195277
v2_tag=histor-log-v2:01416-20261219;  c=histor-log-v2-log-1
compose=(docker compose -p histor-log-v2 -f compose.yml)
[ "$(docker image inspect -f '{{.Id}}' $main_tag)" = "$main_id" ] || { echo "$main_tag is not $main_id"; exit 1; }
case "${1:-}" in
switch) want=$main_tag; back=$v2_tag ;;
rollback) want=$v2_tag; back=$main_tag ;;
*) echo "usage: v2-image.sh switch|rollback"; exit 2 ;;
esac
m=$(date -u +%M); case $m in 58|59|00|01|02|28|29|30|31|32) echo "witness push runs at :00/:30; try in a few minutes"; exit 1 ;; esac
before="$(curl -s localhost:9491/log/v2/checkpoint)"
cp -p .env "$D/v2-env.before-$1"
sed -i "s|^HISTOR_IMAGE=.*|HISTOR_IMAGE=$want|" .env
"${compose[@]}" up -d --no-deps --no-build --pull never log
for i in $(seq 1 60); do [ "$(docker inspect -f '{{.State.Health.Status}}' $c)" = healthy ] && break; sleep 2; done
after="$(curl -s localhost:9491/log/v2/checkpoint)"
w="$(docker exec $c sh -c 'grep -m1 "\"version\"" /app/scanner/node_modules/@aimarket/warden/package.json' | tr -dc '0-9.')"
echo "health: $(curl -s localhost:9491/health)"; echo "warden: $w"
if [ "$(docker inspect -f '{{.State.Health.Status}}' $c)" = healthy ] && [ "$after" = "$before" ]; then
  echo "OK $1: $(docker inspect -f '{{.Config.Image}} {{.Image}}' $c); checkpoint unchanged"
else
  echo "FAILED $1; restoring $back"; cp -p "$D/v2-env.before-$1" .env; "${compose[@]}" up -d --no-deps --no-build --pull never log; exit 1
fi
