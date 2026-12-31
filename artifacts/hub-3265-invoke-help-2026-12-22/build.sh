#!/usr/bin/env bash
# build.sh CONTAINER NEW_TAG — hub 3.26.5 (GET on /ai-market/v2/invoke answers how to call, /customers -> /) as one COPY
# layer on the running image. Only hub_routes/pages.py and __init__.py change; the running copies must be main's 3.26.4
# files (expect.txt), so the per-hub home pages and everything else in the image stay as they are.
set -euo pipefail
C="$1"; NEW="$2"; D="$(cd "$(dirname "$0")" && pwd)"
read -r _ P_OLD P_NEW < <(grep "^pages " "$D/expect.txt"); read -r _ I_OLD I_NEW < <(grep "^init " "$D/expect.txt")
chk() { got="$(docker exec "$C" sha256sum "$1" | cut -c1-64)"; [ "$got" = "$2" ] || { echo "$C: $1 is $got, not $2"; exit 3; }; }
chk /app/aimarket_hub/hub_routes/pages.py "$P_OLD"; chk /app/aimarket_hub/__init__.py "$I_OLD"
IMG="$(docker inspect -f '{{.Image}}' "$C")"
if docker image inspect "$NEW" >/dev/null 2>&1; then echo "tag $NEW exists" >&2; exit 1; fi
BASE="hub-base-3265-$C:live"; docker tag "$IMG" "$BASE"
docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" -f "$D/Dockerfile" "$D" >/dev/null
run() { docker run --rm --network none --entrypoint "$1" "$NEW" "${@:2}"; }
[ "$(run sha256sum /app/aimarket_hub/hub_routes/pages.py | cut -c1-64)" = "$P_NEW" ] || { echo "new pages.py wrong"; exit 5; }
[ "$(run sha256sum /app/aimarket_hub/__init__.py | cut -c1-64)" = "$I_NEW" ] || { echo "new __init__.py wrong"; exit 5; }
TH="$(docker exec "$C" sha256sum /app/terminal-home.html | cut -c1-64)"
[ "$(run sha256sum /app/terminal-home.html | cut -c1-64)" = "$TH" ] || { echo "home page changed"; exit 5; }
out="$(run python3 -c 'import sys; sys.path.insert(0,"/app"); import aimarket_hub; from aimarket_hub.hub_routes import pages; s=open(pages.__file__).read(); assert "invoke_get" in s and "/customers" in s; print("OK", aimarket_hub.__version__)' 2>&1 | tail -1)"
[[ "$out" == "OK 3.26.5" ]] || { echo "check failed on $NEW: $out"; exit 6; }
echo "base=$IMG new=$NEW $(docker image inspect -f '{{.Id}}' "$NEW") $out home=${TH:0:8}"
