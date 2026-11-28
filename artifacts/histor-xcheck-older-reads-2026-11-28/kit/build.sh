#!/usr/bin/env bash
# build.sh — the candidate image, not the switch. Refuses unless `latest` and production are the images this was
# prepared against and the four files in production are the ones the change was written on.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
BASE_ID=sha256:73a39271d39d6e109e43fb476e6747b9dd7c3d06a8d52146f48f065b9c846b77   # `latest`: the app's image + the witness interval
RUN_ID=sha256:ff8a4522e025f7a33a5b9b9bbde6e76222018e2bc73cbb0df9663bdeffa51262    # what histor-histor-1 runs
FILES="app.py store.py digest_xcheck.py fingerprint_xcheck.py"
[ "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$BASE_ID" ] || { echo "latest is not $BASE_ID"; exit 3; }
[ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$RUN_ID" ] || { echo "production does not run $RUN_ID"; exit 3; }
want="app.py 075c9df4e35f
store.py e78b4a9f11fd
digest_xcheck.py 001e01a8ebd9
fingerprint_xcheck.py 7ce82da7cce6"
have="$(for f in $FILES; do echo "$f $(docker exec histor-histor-1 sha256sum /app/histor/$f | cut -c1-12)"; done)"
[ "$have" = "$want" ] || { echo "unexpected files in production:"; diff <(echo "$want") <(echo "$have"); exit 3; }
base="$(for f in $FILES; do echo "$f $(docker run --rm --network none --entrypoint sha256sum "$BASE_ID" /app/histor/$f | cut -c1-12)"; done)"
[ "$base" = "$want" ] || { echo "unexpected files in latest:"; diff <(echo "$want") <(echo "$base"); exit 3; }
(cd "$D/overlay" && sha256sum -c ../overlay.sha256 >/dev/null)
docker tag "$BASE_ID" histor-histor:pre-xcheck-older-20261128
docker build -q --build-arg BASE=histor-histor:pre-xcheck-older-20261128 -t histor-histor:xcheck-older-20261128 "$D" > "$D/build.log" 2>&1
NEW="$(docker image inspect -f '{{.Id}}' histor-histor:xcheck-older-20261128)"
echo "$NEW" > "$D/new-image-id"; echo "$BASE_ID" > "$D/old-image-id"; echo "$RUN_ID" > "$D/run-image-id"
for f in $FILES; do
  a="$(docker run --rm --network none --entrypoint sha256sum "$NEW" /app/histor/$f | cut -d' ' -f1)"
  b="$(grep " histor/$f\$" "$D/overlay.sha256" | cut -d' ' -f1)"; [ "$a" = "$b" ] || { echo "$f in the image is not the kit's"; exit 4; }
done
docker exec histor-histor-1 node -e 'console.log(require("/app/scanner/node_modules/@aimarket/warden/package.json").version)' > "$D/warden-before"
docker run --rm --network none -e PYTHONPATH=/app -w /app -v "$D/smoke.py:/tmp/smoke.py:ro" --tmpfs /tmp/data --entrypoint python "$NEW" /tmp/smoke.py 2>&1 | tail -1
echo "built $NEW"
