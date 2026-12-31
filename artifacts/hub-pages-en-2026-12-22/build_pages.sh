#!/usr/bin/env bash
# build_pages.sh CONTAINER VARIANT NEW_TAG — the hub's home page and /start in English by default (main b6ac48320) as
# one COPY layer on the running image. VARIANT names which home page the hub runs (expect.txt): apex gets main's file,
# b814 and 4126 keep their own page with only the language hunk of b6ac48320 applied (main's page links /services and
# /favicon.svg, which only modelmarket.dev serves). start.html is the same everywhere and comes from main.
set -euo pipefail
C="$1"; V="$2"; NEW="$3"; D="$(cd "$(dirname "$0")" && pwd)"
read -r _ TH_OLD TH_NEW < <(grep "^$V " "$D/expect.txt"); read -r _ ST_OLD ST_NEW < <(grep "^start " "$D/expect.txt")
chk() { got="$(docker exec "$C" sha256sum "$1" | cut -c1-64)"; [ "$got" = "$2" ] || { echo "$C: $1 is $got, not $2"; exit 3; }; }
chk /app/terminal-home.html "$TH_OLD"; chk /app/aimarket_hub/static/start.html "$ST_OLD"
IMG="$(docker inspect -f '{{.Image}}' "$C")"
if docker image inspect "$NEW" >/dev/null 2>&1; then echo "tag $NEW exists" >&2; exit 1; fi
BASE="hub-base-pagesen-$C:live"; docker tag "$IMG" "$BASE"
docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" -f "$D/Dockerfile.$V" "$D" >/dev/null
run() { docker run --rm --network none --entrypoint "$1" "$NEW" "${@:2}"; }
[ "$(run sha256sum /app/terminal-home.html | cut -c1-64)" = "$TH_NEW" ] || { echo "new home page wrong"; exit 5; }
[ "$(run sha256sum /app/aimarket_hub/static/start.html | cut -c1-64)" = "$ST_NEW" ] || { echo "new start page wrong"; exit 5; }
out="$(run python3 -c 'import sys; sys.path.insert(0,"/app"); import aimarket_hub, os; from aimarket_hub.ui_assets import ui_asset_path; p=ui_asset_path("terminal-home.html", "/app"); s=open(p).read()+open("/app/aimarket_hub/static/start.html").read(); assert p=="/app/terminal-home.html", p; assert "navigator.language" not in s; print("PAGES-OK", aimarket_hub.__version__)' 2>&1 | tail -1)"
[[ "$out" == "PAGES-OK 3.26.4" ]] || { echo "check failed on $NEW: $out"; exit 6; }
echo "base=$IMG new=$NEW $(docker image inspect -f '{{.Id}}' "$NEW") $out"
