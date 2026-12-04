#!/usr/bin/env bash
# build.sh CONTAINER NEW_TAG CONTEXT — image FROM the one CONTAINER runs, plus the files of CONTEXT/files.
# CONTEXT/expect.txt, one line per file: <path in the container> <sha256 the running file must have> <sha256 of the new file>.
# Refuses when a running file is not the one the change was made from, or when the container holds files next to
# them that its image does not have (another session's docker-cp activation would be lost on recreate).
set -euo pipefail
C="$1"; NEW="$2"; CTX="$(cd "$3" && pwd)"
IMG="$(docker inspect -f '{{.Image}}' "$C")"
while read -r path pre new; do
  [ -n "$path" ] || continue
  got="$(docker exec "$C" sha256sum "$path" | cut -c1-64)"
  [ "$got" = "$pre" ] || { echo "$C: $path is $got, not the version the change was made from ($pre)"; exit 3; }
  dir="$(dirname "$path")"
  extra="$(docker diff "$C" | grep -E "^[AC] $dir/" | grep -vE '__pycache__|\.pyc$' | while read -r kind p; do
    docker exec "$C" test -d "$p" || echo "$kind $p"; done || true)"
  [ -z "$extra" ] || { echo "$C holds files its image does not have:"; echo "$extra"; exit 4; }
done < "$CTX/expect.txt"
BASE="$(docker inspect -f '{{.Config.Image}}' "$C")"
# A bare image id cannot be a FROM (docker build would try to pull it), and a tag that moved is not the running image.
if [[ "$BASE" == sha256:* ]] || [ "$(docker image inspect -f '{{.Id}}' "$BASE" 2>/dev/null || true)" != "$IMG" ]; then
  BASE="compactsig-base-20261204:$C"; docker tag "$IMG" "$BASE"
fi
docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" "$CTX" >/dev/null
while read -r path pre new; do
  [ -n "$path" ] || continue
  got="$(docker run --rm --network none --entrypoint sha256sum "$NEW" "$path" | cut -c1-64)"
  [ "$got" = "$new" ] || { echo "$NEW: $path is $got, expected $new"; exit 5; }
done < "$CTX/expect.txt"
echo "base=$BASE ($IMG) new=$NEW $(docker image inspect -f '{{.Id}}' "$NEW")"
