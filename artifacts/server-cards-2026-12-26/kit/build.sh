#!/usr/bin/env bash
set -euo pipefail
C=okx-a2mcp; NEW="$1"; D="$(cd "$(dirname "$0")" && pwd)"
IMG="$(docker inspect -f '{{.Image}}' "$C")"
check() {
  local mode="$1" expected="$2" actual
  actual=$(if [ "$mode" = running ]; then docker exec "$C" sh -c 'cd /app && find src -type f -print | sort | xargs sha256sum'; else docker run --rm --network none --entrypoint sh "$NEW" -c 'cd /app && find src -type f -print | sort | xargs sha256sum'; fi)
  diff -u <(awk -v col="$expected" '$col != "-" {print $col "  " $1}' "$D/expect.txt") <(printf '%s\n' "$actual")
}
check running 2
if docker image inspect "$NEW" >/dev/null 2>&1; then echo "tag already exists: $NEW" >&2; exit 1; fi
BASE=okx-a2mcp-base-server-cards-20261226:live
docker tag "$IMG" "$BASE"
docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" "$D" >/dev/null
check candidate 3
echo "base=$IMG new=$NEW $(docker image inspect -f '{{.Id}}' "$NEW")"
