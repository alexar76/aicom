#!/usr/bin/env bash
# roll.sh build|switch|rota — MOMUS watches modelmarket.dev: the probe's new choice, the target in both containers, the scan list.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; F=/app/momus/momus/targets/hub.py; TAG=momus-modelmarket-20261226
SPEC='modelmarket|https://modelmarket.dev|hub'; ROTA=/etc/skopos-autopilot.env; COMPOSE=/root/momus-deploy/docker-compose.prod.yml
OLD="$(sha256sum "$D/hub.old.py" | cut -d' ' -f1)"; NEW="$(sha256sum "$D/hub.py" | cut -d' ' -f1)"
sum() { docker exec "$1" sha256sum $F | cut -d' ' -f1; }
extra() { docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' "$1" | sed -n 's/^MOMUS_EXTRA_TARGETS=//p'; }
case "${1:-}" in
build)
  for c in momus-verifier momus-backend; do
    [ "$(sum $c)" = "$OLD" ] || { echo "$c does not run the file the change was made from"; exit 1; }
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
  cd "$D"; export ROLLOUT_HEALTH_TIMEOUT=90
  ip="$(docker inspect -f '{{.NetworkSettings.Networks.ecosystem_ecosystem.IPAddress}}' momus-verifier)"
  for c in momus-verifier momus-backend; do
    now="$(extra $c)"; [ -n "$now" ] && [[ "$now" != *modelmarket\|* ]] || { echo "$c: unexpected target list"; exit 1; }
    url=http://127.0.0.1:9410/health; [ $c = momus-backend ] || url="http://$ip:9400/health"
    python3 rollout_container.py $c --image $TAG:$c --health "$url" --set "MOMUS_EXTRA_TARGETS=$now,$SPEC"
    [ "$(sum $c)" = "$NEW" ] && [ "$(extra $c)" = "$now,$SPEC" ] && echo "$c: new probe, target added"
  done
  # The same setting in the compose file, so a later compose-based roll does not drop the target.
  cp -p $COMPOSE "$D/docker-compose.prod.yml.before"
  sed -i -E "/^ +MOMUS_EXTRA_TARGETS: /{/modelmarket\\|/! s#\$#,$SPEC#}" $COMPOSE
  diff "$D/docker-compose.prod.yml.before" $COMPOSE || true ;;
rota)
  cp -p $ROTA "$D/skopos-autopilot.env.before"
  grep -q '^AUTOPILOT_SCAN_ROTA=.*,hub,' $ROTA; ! grep -q '^AUTOPILOT_SCAN_ROTA=.*modelmarket' $ROTA
  ! grep '^AUTOPILOT_POLICY=' $ROTA | grep -q modelmarket || { echo "the policy names it: it would be repaired without a person"; exit 1; }
  sed -i -E '/^AUTOPILOT_SCAN_ROTA=/s/,hub,/,hub,modelmarket,/' $ROTA
  grep '^AUTOPILOT_SCAN_ROTA=' $ROTA; stat -c '%a %U' $ROTA
  systemctl restart skopos-autopilot; sleep 3; systemctl is-active skopos-autopilot ;;
*) echo "roll.sh build|switch|rota"; exit 2 ;;
esac
