#!/usr/bin/env bash
# build.sh — the candidate image, not the switch. Refuses unless production runs the image this was prepared
# against and the five files in it are the ones the change was written on (app.py: main's before the change differs
# from the live one by an import statement reflowed for the linter, nothing else).
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
LIVE_ID=sha256:586f5504177a35ff73ed8462493a4e7744ec242117958295f6ddbe7acde261ec
FILES="checkpoint.py config.py keys.py service.py app.py"
[ "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$LIVE_ID" ] || { echo "latest is not $LIVE_ID"; exit 3; }
[ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$LIVE_ID" ] || { echo "production does not run $LIVE_ID"; exit 3; }
want="checkpoint.py b12df3411886
config.py 8757539d0a7e
keys.py 6e61937ae8bd
service.py f282377593a2
app.py f9fd02b2d4a0"
have="$(for f in $FILES; do echo "$f $(docker exec histor-histor-1 sha256sum /app/histor/$f | cut -c1-12)"; done)"
[ "$have" = "$want" ] || { echo "unexpected files in production:"; diff <(echo "$want") <(echo "$have"); exit 3; }
[ "$(sha256sum /opt/histor/docker-compose.yml | cut -c1-12)" = c92280537624 ] || { echo "the compose file on the host is not main's before the change"; exit 3; }
(cd "$D/overlay" && sha256sum -c ../overlay.sha256 >/dev/null)
docker tag "$LIVE_ID" histor-histor:pre-mldsa44-own-20261128
docker build -q --build-arg BASE=histor-histor:pre-mldsa44-own-20261128 -t histor-histor:mldsa44-own-20261128 "$D" > "$D/build.log" 2>&1
NEW="$(docker image inspect -f '{{.Id}}' histor-histor:mldsa44-own-20261128)"
echo "$NEW" > "$D/new-image-id"; echo "$LIVE_ID" > "$D/old-image-id"
for f in $FILES; do
  a="$(docker run --rm --network none --entrypoint sha256sum "$NEW" /app/histor/$f | cut -d' ' -f1)"
  b="$(grep " histor/$f\$" "$D/overlay.sha256" | cut -d' ' -f1)"; [ "$a" = "$b" ] || { echo "$f in the image is not the kit's"; exit 4; }
done
docker exec histor-histor-1 node -e 'console.log(require("/app/scanner/node_modules/@aimarket/warden/package.json").version)' > "$D/warden-before"
docker run --rm --network none -e PYTHONPATH=/app -w /app -v "$D/smoke.py:/tmp/smoke.py:ro" --tmpfs /tmp/data --entrypoint python "$NEW" /tmp/smoke.py 2>&1 | tail -1
echo "built $NEW"
