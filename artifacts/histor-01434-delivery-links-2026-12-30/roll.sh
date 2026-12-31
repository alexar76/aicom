#!/bin/bash
# HISTOR 0.14.34 on log v2: three files over the running image. build | switch | rollback
set -Eeuo pipefail
umask 077
kit=$(cd "$(dirname "$0")" && pwd); cd /opt/histor-log-v2
c=histor-log-v2-log-1; old_tag=histor-log-v2:main-07bed752c
old_id=sha256:27a79b071c92b4e1ca51f7c3dd295fe243cdeef000fcfb24e64714d706788596
new_tag=histor-log-v2:delivery-01434-20261229
compose=(docker compose -p histor-log-v2 -f compose.yml); base=http://127.0.0.1:9491
get() { curl -fsS --max-time 15 -H 'Cache-Control: no-cache' "$@"; }
idle() {
  local a t s; a=$(docker exec histor-log-v2-db-1 sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT kind FROM runs WHERE finished_at IS NULL AND kind <> '\''remote'\''"')
  if [[ -n "$a" ]] || systemctl is-active -q histor-log-v2-witness-push.service histor-log-v2-backup.service histor-offhost-backup.service; then echo "busy (${a:-host job})" >&2; return 75; fi
  for t in histor-log-v2-witness-push.timer histor-log-v2-backup.timer; do
    s=$(systemctl show $t -p NextElapseUSecRealtime --value)
    if [[ -n "$s" && "$s" != n/a ]] && (( $(date -d "$s" +%s) - $(date +%s) < 180 )); then echo "$t is due within 3 minutes" >&2; return 75; fi
  done; }
healthy() { for _ in $(seq 60); do [[ $(docker inspect -f '{{.State.Health.Status}}' $c) = healthy ]] && return 0; sleep 2; done; return 1; }
restore() { cp -p "$kit/env.before" .env; "${compose[@]}" up -d --no-deps --no-build --pull never log; healthy; }
check() {  # the links appear once the background worker has read vet402
  for _ in $(seq 40); do
    if get "$1/api/v1/servers/15a674f0502e8fdc" | python3 -c '
import json,sys
rows=json.load(sys.stdin)["changes"]; paired={"histor_check","warden_scan"}
own=[r for r in rows if not r.get("log")]; old=[r for r in rows if r.get("log")]
assert any(r["id"]==266802 and r.get("deliveryLinks") for r in old), "266802 has no link"
assert any(r.get("deliveryLinks") for r in own), "own rows lost their links"
assert all(l["url"].startswith("https://modelmarket.dev/x402/") and l["tool"] in paired|{"x402_check"} for r in rows for l in r.get("deliveryLinks",[]))
print("links on", [r["id"] for r in rows if r.get("deliveryLinks")])' 2>"$kit/check.err"; then return 0; fi; sleep 3; done; tail -1 "$kit/check.err" >&2; return 1; }
case "${1:-}" in
build)
  [[ $(docker inspect -f '{{.Image}}' $c) = "$old_id" && $(docker image inspect -f '{{.Id}}' $old_tag) = "$old_id" ]]
  (cd "$kit/payload" && sha256sum -c --quiet "$kit/main.sha")
  docker build --pull=false --network none -q -t $new_tag -f - "$kit/payload" <<D
FROM $old_tag
COPY histor/ /app/histor/
RUN python -B -c 'from histor.app import create_app; import histor; assert histor.__version__ == "0.14.34"'
D
  docker image inspect -f '{{.Id}}' $new_tag | tee "$kit/image-id" ;;
switch)
  idle
  [[ $(docker inspect -f '{{.Image}}' $c) = "$old_id" && $(docker image inspect -f '{{.Id}}' $new_tag) = "$(cat "$kit/image-id")" ]]
  grep -Fxq "HISTOR_IMAGE=$old_tag" .env; cp -p .env "$kit/env.before"; get $base/log/v2/checkpoint > "$kit/before.checkpoint"
  trap 'rc=$?; trap - ERR; echo "check failed; restoring the previous image" >&2; restore; exit $rc' ERR
  sed -i "s|^HISTOR_IMAGE=.*|HISTOR_IMAGE=$new_tag|" .env
  "${compose[@]}" up -d --no-deps --no-build --pull never log; healthy
  docker exec -w /app $c sha256sum histor/__init__.py histor/app.py histor/delivery_links.py | diff "$kit/main.sha" -
  check $base; check https://histor.modelmarket.dev
  get $base/log/v2/checkpoint > "$kit/after.checkpoint"; (( $(sed -n 2p "$kit/after.checkpoint") >= $(sed -n 2p "$kit/before.checkpoint") ))
  trap - ERR; echo "SWITCH-OK tree $(sed -n 2p "$kit/before.checkpoint") -> $(sed -n 2p "$kit/after.checkpoint")" ;;
rollback) idle; restore; echo ROLLED-BACK ;;
*) exit 2 ;;
esac
