#!/usr/bin/env bash
# build.sh CONTAINER — image FROM the running one with the signed card. Refuses unless the running files are the main
# 524e9e6e2 versions this change was made against, or when the container holds files under /app its image does not.
set -euo pipefail
C="$1"; D="$(cd "$(dirname "$0")" && pwd)"
BASE="$(docker inspect -f '{{.Config.Image}}' "$C")"
h() { docker exec "$C" sha256sum "/app/aimarket_hub/$1" 2>/dev/null | cut -c1-12; }
want() { [[ "$(h "$1")" == "$2" ]] || { echo "unexpected $1 in $C: $(h "$1") (want $2)"; exit 3; }; }
want a2a.py cf20ba7c8ed0
want api.py a67a5bde4d7b
want hub_routes/agents.py 1d43ce693b02
want ard.py b5ef8cee17cc
copied="$(docker diff "$C" | grep -E '^[AC] /app/' | grep -vE '__pycache__|\.pyc$' | while read -r kind path; do
  docker exec "$C" test -d "$path" || echo "$kind $path"; done || true)"
[[ -z "$copied" ]] || { echo "files in $C that its image does not have:"; echo "$copied"; exit 4; }
NEW="${BASE%-cardsig-20261128}-cardsig-20261128"
docker build -q --build-arg BASE="$BASE" -t "$NEW" "$D" >/dev/null
echo "$NEW"
