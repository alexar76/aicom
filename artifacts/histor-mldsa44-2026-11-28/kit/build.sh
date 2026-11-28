#!/usr/bin/env bash
# build.sh — the candidate image, not the switch. Refuses unless `latest` is the image this was prepared against
# and the four files in it are the ones the change was written on.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
BASE_ID=sha256:bf5527350774629dea8c05e6d439d52f9a22242441b7bc5c6d5fb8db45824797
LIVE_ID=sha256:9414eb56dd1474d0020d90776737a15906b6ab304d7d3eab7c214f4bf358fa94
FILES="checkpoint.py cosign_cli.py store.py witness.py"
[ "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$BASE_ID" ] || { echo "latest is not $BASE_ID"; exit 3; }
[ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$LIVE_ID" ] || { echo "production does not run $LIVE_ID"; exit 3; }
want="checkpoint.py 11f4c6ebf124
cosign_cli.py 95d94e2ef1fd
store.py 7e74ee158e68
witness.py 0d057fe4d447"
have="$(for f in $FILES; do
  echo "$f $(docker run --rm --network none --entrypoint sha256sum "$BASE_ID" /app/histor/$f | cut -c1-12)"; done)"
[ "$have" = "$want" ] || { echo "unexpected files in latest:"; diff <(echo "$want") <(echo "$have"); exit 3; }
(cd "$D/overlay" && sha256sum -c ../overlay.sha256 >/dev/null)
docker tag "$BASE_ID" histor-histor:pre-mldsa44-20261128
# BuildKit does not take a bare image id in FROM: the tag just set to it is used.
docker build -q --build-arg BASE=histor-histor:pre-mldsa44-20261128 -t histor-histor:mldsa44-20261128 "$D" > "$D/build.log" 2>&1
NEW="$(docker image inspect -f '{{.Id}}' histor-histor:mldsa44-20261128)"
echo "$NEW" > "$D/new-image-id"; echo "$BASE_ID" > "$D/base-image-id"; echo "$LIVE_ID" > "$D/old-image-id"
for f in $FILES; do
  a="$(docker run --rm --network none --entrypoint sha256sum "$NEW" /app/histor/$f | cut -d' ' -f1)"
  b="$(grep " histor/$f\$" "$D/overlay.sha256" | cut -d' ' -f1)"; [ "$a" = "$b" ] || { echo "$f in the image is not the kit's"; exit 4; }
done
docker exec histor-histor-1 node -e 'console.log(require("/app/scanner/node_modules/@aimarket/warden/package.json").version)' > "$D/warden-before"
docker run --rm --network none -e PYTHONPATH=/app -w /app -v "$D:/kit:ro" --entrypoint python "$NEW" /kit/smoke.py 2>&1 | tail -1
echo "built $NEW"
