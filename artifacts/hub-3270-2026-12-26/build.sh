#!/usr/bin/env bash
# build.sh CONTAINER NEW_TAG — hub 3.27.0 (13 package files of main 8784b9fd6) as one COPY layer on the image the container runs now. Every file is checked: the
# running copy must be a version the file had in main since 3.26.9 (expect.txt), the new image must hold main's. smoke.py must pass
# offline in the new image and fail in the old one.
set -euo pipefail
C="$1"; NEW="$2"; D="$(cd "$(dirname "$0")" && pwd)"
CTX="$(mktemp -d)"; trap 'rm -rf "$CTX"' EXIT; mkdir "$CTX/context"; cp "$D/Dockerfile" "$CTX/"; cp -a "$D/tree/." "$CTX/context/"
docker exec "$C" sh -c 'cd / && sha256sum "$@"' _ $(awk '{print $1}' "$D/expect.txt") </dev/null 2>/dev/null > "$CTX/running" || true
python3 "$D/check_files.py" before "$D/expect.txt" "$CTX/running"
IMG="$(docker inspect -f '{{.Image}}' "$C")"
if docker image inspect "$NEW" >/dev/null 2>&1; then echo "tag $NEW exists" >&2; exit 1; fi
BASE="hub-base-3270-$C:live"; docker tag "$IMG" "$BASE"
docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" "$CTX" >/dev/null
docker run --rm --network none --entrypoint sh "$NEW" -c 'cd / && sha256sum "$@"' _ $(awk '{print $1}' "$D/expect.txt") </dev/null > "$CTX/new"
python3 "$D/check_files.py" after "$D/expect.txt" "$CTX/new"
smoke() { docker run --rm -i --network none --tmpfs /tmp -e PYTHONPATH=/app -e PYTHONDONTWRITEBYTECODE=1 --entrypoint python3 "$1" - < "$D/smoke.py" 2>&1 | tail -1; }
out="$(smoke "$NEW" || true)"; [[ "$out" == "SMOKE-OK 3.27.0 binding-v3" ]] || { echo "smoke failed on $NEW: $out"; exit 6; }
old="$(smoke "$BASE" || true)"; [[ "$old" != SMOKE-OK* ]] || { echo "smoke passes on the old image too"; exit 6; }
echo "base=$IMG new=$NEW $(docker image inspect -f '{{.Id}}' "$NEW") | $out | old: $old"
