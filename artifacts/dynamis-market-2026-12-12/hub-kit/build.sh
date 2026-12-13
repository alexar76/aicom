#!/usr/bin/env bash
# Check the running hub's files against expect.txt, build the overlay FROM its image, check the new files.
set -euo pipefail
C=modelmarket-hub; NEW="$1"; D="$(cd "$(dirname "$0")" && pwd)"
IMG="$(docker inspect -f '{{.Image}}' "$C")"
while read -r path pre new; do
  if [ "$pre" = "-" ]; then
    ! docker exec "$C" test -e "$path" || { echo "$path already exists in the container"; exit 3; }
  else
    got="$(docker exec "$C" sha256sum "$path" | cut -c1-64)"
    [ "$got" = "$pre" ] || { echo "$path is $got, not $pre"; exit 3; }
  fi
done < "$D/expect.txt"
if docker image inspect "$NEW" >/dev/null 2>&1; then echo "tag $NEW exists" >&2; exit 1; fi
BASE="modelmarket-hub-base-dynamis-market-20261212:live"; docker tag "$IMG" "$BASE"
docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" "$D" >/dev/null
while read -r path pre new; do
  got="$(docker run --rm --network none --entrypoint sha256sum "$NEW" "$path" | cut -c1-64)"
  [ "$got" = "$new" ] || { echo "$NEW: $path is $got, expected $new"; exit 5; }
done < "$D/expect.txt"
echo "base=$IMG new=$NEW $(docker image inspect -f '{{.Id}}' "$NEW")"
