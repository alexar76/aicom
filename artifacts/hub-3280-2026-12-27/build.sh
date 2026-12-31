#!/usr/bin/env bash
# build.sh CONTAINER NEW_TAG — hub 3.28.0 (4 package files of main ee75a7105, and plugin.py of aimarket-tee 3.0.0 where that plugin is installed) as one
# COPY layer on the image the container runs now. Every file is checked: the running copy must be a version the file had in main
# (expect.txt, expect-plugin.txt), the new image must hold main's. smoke.py must pass
# offline in the new image and fail in the old one.
set -euo pipefail
C="$1"; NEW="$2"; D="$(cd "$(dirname "$0")" && pwd)"
CTX="$(mktemp -d)"; trap 'rm -rf "$CTX"' EXIT; mkdir "$CTX/context"; cp "$D/Dockerfile" "$CTX/"; cp -a "$D/tree/." "$CTX/context/"
cp "$D/expect.txt" "$CTX/expect"
# The images carry aimarket-tee 2.0.1, which re-exports the module this release rewrites and lists itself in /plugins.
if docker exec "$C" sh -c "test -f /$(awk '{print $1}' "$D/expect-plugin.txt")"; then cp -a "$D/tree-plugin/." "$CTX/context/"; cat "$D/expect-plugin.txt" >> "$CTX/expect"; echo "with aimarket-tee"; fi
docker exec "$C" sh -c 'cd / && sha256sum "$@"' _ $(awk '{print $1}' "$CTX/expect") </dev/null 2>/dev/null > "$CTX/running" || true
python3 "$D/check_files.py" before "$CTX/expect" "$CTX/running"
IMG="$(docker inspect -f '{{.Image}}' "$C")"
if docker image inspect "$NEW" >/dev/null 2>&1; then echo "tag $NEW exists" >&2; exit 1; fi
BASE="hub-base-3280-$C:live"; docker tag "$IMG" "$BASE"
docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" "$CTX" >/dev/null
docker run --rm --network none --entrypoint sh "$NEW" -c 'cd / && sha256sum "$@"' _ $(awk '{print $1}' "$CTX/expect") </dev/null > "$CTX/new"
python3 "$D/check_files.py" after "$CTX/expect" "$CTX/new"
smoke() { docker run --rm -i --network none --tmpfs /tmp -e PYTHONPATH=/app -e PYTHONDONTWRITEBYTECODE=1 --entrypoint python3 "$1" - < "$D/smoke.py" 2>&1 | tail -1; }
out="$(smoke "$NEW" || true)"; [[ "$out" == "SMOKE-OK 3.28.0 nitro"* ]] || { echo "smoke failed on $NEW: $out"; exit 6; }
old="$(smoke "$BASE" || true)"; [[ "$old" != SMOKE-OK* ]] || { echo "smoke passes on the old image too"; exit 6; }
echo "base=$IMG new=$NEW $(docker image inspect -f '{{.Id}}' "$NEW") | $out | old: $old"
