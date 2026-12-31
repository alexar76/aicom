#!/usr/bin/env bash
# roll.sh build|switch — momus/targets/hub.py of MOMUS 0.2.3 as one layer on the images momus-verifier and momus-backend run.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; F=/app/momus/momus/targets/hub.py; TAG=momus-hub-probe-20261226
OLD=9fb314282eb80fd4033383113c8d3e853a10a6ab98fa9f02b9c1fb31a9bd2ef1; NEW="$(sha256sum "$D/hub.py" | cut -d' ' -f1)"
sum() { docker exec "$1" sha256sum $F | cut -d' ' -f1; }
case "${1:-}" in
build)
  for c in momus-verifier momus-backend; do
    [ "$(sum $c)" = $OLD ] || { echo "$c does not run the file the change was made from"; exit 1; }
    ! docker image inspect $TAG:$c >/dev/null 2>&1 || { echo "tag $TAG:$c exists"; exit 1; }
    img="$(docker inspect -f '{{.Image}}' $c)"; docker tag "$img" $TAG:$c-base; CTX="$(mktemp -d)"; cp "$D/hub.py" "$CTX/"
    printf 'FROM %s\nCOPY --chown=0:0 --chmod=644 hub.py %s\n' "$TAG:$c-base" $F > "$CTX/Dockerfile"
    docker build --pull=false --network=none -q -t $TAG:$c "$CTX" >/dev/null; rm -rf "$CTX"
    smoke() { docker run --rm -i --network none --entrypoint python "$1" - < "$D/smoke.py" 2>&1 | tail -1; }
    out="$(smoke $TAG:$c || true)"; [[ "$out" == SMOKE-OK* ]] || { echo "$c smoke failed: $out"; exit 6; }
    old="$(smoke "$img" || true)"; [[ "$old" != SMOKE-OK* ]] || { echo "smoke passes on the old image too"; exit 6; }
    echo "$c: $out | old: $old"
  done ;;
switch)
  ip="$(docker inspect -f '{{.NetworkSettings.Networks.ecosystem_ecosystem.IPAddress}}' momus-verifier)"
  cd "$D"; export ROLLOUT_HEALTH_TIMEOUT=90
  python3 rollout_container.py momus-verifier --image $TAG:momus-verifier --health "http://$ip:9400/health"
  python3 rollout_container.py momus-backend --image $TAG:momus-backend --health http://127.0.0.1:9410/health
  for c in momus-verifier momus-backend; do [ "$(sum $c)" = "$NEW" ] && echo "$c runs the new probe"; done ;;
*) echo "roll.sh build|switch"; exit 2 ;;
esac
