#!/usr/bin/env bash
# build.sh CONTAINER NEW_TAG [apex] — hub 3.26.7 (/pricing; pages and files out of /openapi.json) as one COPY layer on the
# running image. The running copies must be 3.26.6's files (expect.txt). "apex" also replaces the home page, whose
# footer gains the link: only modelmarket.dev runs main's home page, the other hubs keep their own.
set -euo pipefail
C="$1"; NEW="$2"; APEX="${3:-}"; D="$(cd "$(dirname "$0")" && pwd)"
CTX="$(mktemp -d)"; trap 'rm -rf "$CTX"' EXIT; mkdir "$CTX/context"; cp "$D/Dockerfile" "$CTX/"; cp -a "$D/tree/." "$CTX/context/"
[ "$APEX" = apex ] && cp -a "$D/tree-apex/." "$CTX/context/"
rows() { if [ "$APEX" = apex ]; then cat "$D/expect.txt"; else grep "^tree " "$D/expect.txt"; fi; }
while read -r _ f old new; do
  got="$(docker exec "$C" sha256sum "/$f" </dev/null 2>/dev/null | cut -c1-64 || true)"
  [ "${got:-absent}" = "$old" ] || { echo "$C: /$f is ${got:-absent}, not $old"; exit 3; }
done < <(rows)
IMG="$(docker inspect -f '{{.Image}}' "$C")"
if docker image inspect "$NEW" >/dev/null 2>&1; then echo "tag $NEW exists" >&2; exit 1; fi
BASE="hub-base-3267-$C:live"; docker tag "$IMG" "$BASE"
docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" "$CTX" >/dev/null
run() { docker run --rm --network none --entrypoint "$1" "$NEW" "${@:2}" </dev/null; }
while read -r _ f old new; do
  [ "$(run sha256sum "/$f" | cut -c1-64)" = "$new" ] || { echo "new /$f wrong"; exit 5; }
done < <(rows)
TH="$(docker exec "$C" sha256sum /app/terminal-home.html | cut -c1-64)"
[ "$APEX" = apex ] || [ "$(run sha256sum /app/terminal-home.html | cut -c1-64)" = "$TH" ] || { echo "home page changed"; exit 5; }
out="$(run python3 -c 'import sys; sys.path.insert(0,"/app"); import aimarket_hub; from aimarket_hub import pricing_page, theme; from aimarket_hub.hub_routes import pages; assert "/pricing" in open(pages.__file__).read() and "/pricing" in theme.footer_html(); print("OK", aimarket_hub.__version__, len(pricing_page.COPY))' 2>&1 | tail -1)"
[[ "$out" == "OK 3.26.7 5" ]] || { echo "check failed on $NEW: $out"; exit 6; }
echo "base=$IMG new=$NEW $(docker image inspect -f '{{.Id}}' "$NEW") $out"
