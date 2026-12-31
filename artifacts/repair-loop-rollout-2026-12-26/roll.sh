#!/usr/bin/env bash
# roll.sh build|token|conductor|fixer|autopilot|rollback-<part> : the repair loop's three services on admin-vps.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D"; TAG=repair-loop-20261226
ENVF=/root/momus-deploy/.env; CC=/root/momus-deploy/docker-compose.prod.yml; FC=/root/aicom/docker-compose.remediation-fix.yml
AE=/etc/skopos-autopilot.env; HOST=/root/aicom/skopos/skopos/remediation
name() { case $1 in conductor) echo skopos-remediation;; fixer) echo remediation-fixer;; esac; }
port() { case $1 in conductor) echo 9402;; fixer) echo 9086;; esac; }
keep() { [ -e "$D/$2" ] || cp -p "$1" "$D/$2"; }
build() { # part
  local c img ctx f; c="$(name "$1")"; img="$(docker inspect -f '{{.Image}}' "$c")"
  ! docker image inspect "$TAG:$c" >/dev/null 2>&1 || { echo "tag $TAG:$c exists"; exit 1; }
  # Only over the files this change was made from.
  (cd "old/$1" && find . -type f | sort) | while read -r f; do
    [ "$(docker exec "$c" sha256sum "/app/$f" | cut -d' ' -f1)" = "$(sha256sum "old/$1/$f" | cut -d' ' -f1)" ] || { echo "$c: $f is not the expected version"; exit 1; }
  done
  docker tag "$img" "$TAG:$c-base"; ctx="$(mktemp -d)"; cp -R "new/$1" "$ctx/app"
  find "$ctx/app" -type d -exec chmod 755 {} +; find "$ctx/app" -type f -exec chmod 644 {} +
  printf 'FROM %s\nCOPY --chown=0:0 app /app\n' "$TAG:$c-base" > "$ctx/Dockerfile"
  docker build --pull=false --network=none -q -t "$TAG:$c" "$ctx" >/dev/null; rm -rf "$ctx"
  smoke() { docker run --rm -i --network none --entrypoint python "$1" - < "smoke_$2.py" 2>&1 | tail -1; }
  local out old; out="$(smoke "$TAG:$c" "$1" || true)"; old="$(smoke "$TAG:$c-base" "$1" || true)"
  [[ "$out" == SMOKE-OK* ]] || { echo "$c smoke failed: $out"; docker rmi "$TAG:$c" >/dev/null; exit 6; }
  [[ "$old" != SMOKE-OK* ]] || { echo "the smoke passes on the old image too"; exit 6; }
  echo "$c: $out | old image: ${old:0:120}"
}
case "${1:-}" in
build) build conductor; build fixer ;;
token) # one value, both sides; never printed
  keep $ENVF momus-deploy.env.before; keep $AE skopos-autopilot.env.before; keep $CC docker-compose.prod.yml.before; keep $FC docker-compose.remediation-fix.yml.before
  ! grep -q '^SKOPOS_READER_TOKEN=' $ENVF && ! grep -q '^AUTOPILOT_CONDUCTOR_TOKEN=' $AE || { echo "a token is already set"; exit 1; }
  T="$(openssl rand -hex 32)"
  for p in "$ENVF SKOPOS_READER_TOKEN" "$AE AUTOPILOT_CONDUCTOR_TOKEN"; do set -- $p; [ -z "$(tail -c1 "$1")" ] || echo >> "$1"; printf '%s=%s\n' "$2" "$T" >> "$1"; done
  sed -i -E '/^  skopos-remediation:/,/^    volumes:/s/^( +)(SKOPOS_A2A_TOKEN: .*)$/\1\2\n\1SKOPOS_READER_TOKEN: ${SKOPOS_READER_TOKEN:-}/' $CC
  [ "$(grep -c SKOPOS_READER_TOKEN: $CC)" = 1 ] || { echo "compose: expected one line"; cp -p docker-compose.prod.yml.before $CC; exit 1; }
  stat -c '%a %U %n' $ENVF $AE ;;
conductor|fixer)
  c="$(name "$1")"; n="$(port "$1")"
  ROLL_ARGS="$c --image $TAG:$c --health http://127.0.0.1:$n/health" WITH_TOKEN="$1" python3 - <<'P'
import os, runpy, sys
args = os.environ["ROLL_ARGS"].split()
if os.environ["WITH_TOKEN"] == "conductor":   # not on the command line: it would show in ps
    env = dict(l.rstrip("\n").split("=", 1) for l in open("/root/momus-deploy/.env") if "=" in l and not l.startswith("#"))
    args += ["--set", "SKOPOS_READER_TOKEN=" + env["SKOPOS_READER_TOKEN"]]
sys.path.insert(0, "."); sys.argv = ["rollout_container.py", *args]
runpy.run_path("rollout_container.py", run_name="__main__")
P
  f=$CC; [ "$1" = conductor ] || f=$FC
  old="$(grep -oE "aicom-security:$c-code-20261116b[^\n]*" $f)"; [ -n "$old" ]
  sed -i -E "s#image: aicom-security:$c-code-20261116b.*#image: $TAG:$c  \# rollback: $D/roll.sh rollback-$1#" $f; grep -n "image: $TAG" $f ;;
autopilot)
  for f in autopilot health; do [ "$(sha256sum $HOST/$f.py | cut -d' ' -f1)" = "$(sha256sum old/host/$f.py | cut -d' ' -f1)" ] || { echo "$f.py on the host is not the expected version"; exit 1; }; done
  for f in autopilot health; do install -m 644 -o "$(stat -c %u $HOST/$f.py)" -g "$(stat -c %g $HOST/$f.py)" new/host/$f.py $HOST/$f.py; done
  (cd /root/aicom/skopos && python3 -c 'import skopos.remediation.autopilot as a, skopos.remediation.node_agent, skopos.remediation.fleet_forwarder; print("imports ok", sorted(a.PRACTICE_COMPONENTS))') || { "$0" rollback-autopilot; exit 1; }
  systemctl restart skopos-autopilot; sleep 4; systemctl is-active skopos-autopilot ;;
rollback-autopilot) for f in autopilot health; do cp old/host/$f.py $HOST/$f.py; done; systemctl restart skopos-autopilot; systemctl is-active skopos-autopilot ;;
rollback-conductor|rollback-fixer) p="${1#rollback-}"; c="$(name "$p")"; python3 rollout_container.py "$c" --image "$TAG:$c-base" --health "http://127.0.0.1:$(port "$p")/health" ;;
*) echo "roll.sh build|token|conductor|fixer|autopilot|rollback-conductor|rollback-fixer|rollback-autopilot"; exit 2 ;;
esac
