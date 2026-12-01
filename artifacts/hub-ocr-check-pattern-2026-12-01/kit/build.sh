#!/usr/bin/env bash
# build.sh CONTAINER — image FROM the running one with the new code-check header. Refuses unless the running files are
# the main f6b08983e versions, or when the container holds files under /app its image does not.
set -euo pipefail
C="$1"; D="$(cd "$(dirname "$0")" && pwd)"
BASE="$(docker inspect -f '{{.Config.Image}}' "$C")"
h() { docker exec "$C" sha256sum "/app/aimarket_hub/$1" 2>/dev/null | cut -c1-12; }
want() { [[ "$(h "$1")" == "$2" ]] || { echo "unexpected $1 in $C: $(h "$1") (want $2)"; exit 3; }; }
want halowerk_ocr.py 96269d8f151c
want external_services.py 8c2dd4d0545b
copied="$(docker diff "$C" | grep -E '^[AC] /app/' | grep -vE '__pycache__|\.pyc$' | while read -r kind path; do
  docker exec "$C" test -d "$path" || echo "$kind $path"; done || true)"
[[ -z "$copied" ]] || { echo "files in $C that its image does not have:"; echo "$copied"; exit 4; }
NEW="${BASE%-ocrcheck-20261201}-ocrcheck-20261201"
docker build -q --build-arg BASE="$BASE" -t "$NEW" "$D" >/dev/null
echo "$NEW"
