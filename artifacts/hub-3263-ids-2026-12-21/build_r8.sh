#!/usr/bin/env bash
# build.sh CONTAINER NEW_TAG EXPECT_FILE — check the running hub's files against EXPECT_FILE, build the overlay FROM its
# image, check the new files, then run smoke.py offline in the new image (must pass) and in the old one (must fail).
set -euo pipefail
C="$1"; NEW="$2"; EXP="$3"; D="$(cd "$(dirname "$0")" && pwd)"
IMG="$(docker inspect -f '{{.Image}}' "$C")"
while read -r path pre new; do
  got="$(docker exec "$C" sha256sum "$path" | cut -c1-64)"
  [ "$got" = "$pre" ] || { echo "$C: $path is $got, not $pre"; exit 3; }
done < "$D/$EXP"
if docker image inspect "$NEW" >/dev/null 2>&1; then echo "tag $NEW exists" >&2; exit 1; fi
BASE="hub-base-3263-$C:live"; docker tag "$IMG" "$BASE"
docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" "$D/r8" >/dev/null
while read -r path pre new; do
  got="$(docker run --rm --network none --entrypoint sha256sum "$NEW" "$path" | cut -c1-64)"
  [ "$got" = "$new" ] || { echo "$NEW: $path is $got, expected $new"; exit 5; }
done < "$D/$EXP"
smoke() { docker run --rm --network none -v "$D/smoke_r8.py:/tmp/smoke.py:ro" -w /tmp -e PYTHONPATH=/app --entrypoint python3 "$1" /tmp/smoke.py 2>&1 | grep -v WARNING | tail -1; }
out="$(smoke "$NEW" || true)"; [[ "$out" == SMOKE-OK* ]] || { echo "smoke failed on $NEW: $out"; exit 6; }
old="$(smoke "$IMG" || true)"; [[ "$old" != SMOKE-OK* ]] || { echo "smoke passes on the old image too: it proves nothing"; exit 7; }
echo "base=$IMG new=$NEW $(docker image inspect -f '{{.Id}}' "$NEW") smoke=[$out] old=[${old:0:80}]"
