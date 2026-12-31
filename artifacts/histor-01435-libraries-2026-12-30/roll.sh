#!/bin/bash
# HISTOR 0.14.35 on log v2: ten Python files and the landing files of main over the running image.
#   build | switch | rollback
# Migration 029 adds changes.libraries. The previous build refuses a database that knows revision 29, so a
# rollback stops the service, keeps a copy of what the column holds, drops it and the revision, and starts the
# previous image.
set -Eeuo pipefail
umask 077
kit=$(cd "$(dirname "$0")" && pwd); cd /opt/histor-log-v2
c=histor-log-v2-log-1; db=histor-log-v2-db-1
old_tag=histor-log-v2:delivery-01434-20261229
old_id=sha256:2731910a93fc8cd4ccde1fa705903bbcbf32d104402590d6905dc410c2e19da0
new_tag=histor-log-v2:libraries-01435-20261230
compose=(docker compose -p histor-log-v2 -f compose.yml); base=http://127.0.0.1:9491
get() { curl -fsS --max-time 20 -H 'Cache-Control: no-cache' "$@"; }
sql() { docker exec $db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "$1"' sh "$1"; }
idle() {
  local a t s; a=$(sql "SELECT kind FROM runs WHERE finished_at IS NULL AND kind <> 'remote'")
  if [[ -n "$a" ]] || systemctl is-active -q histor-log-v2-witness-push.service histor-log-v2-backup.service histor-offhost-backup.service; then echo "busy (${a:-host job})" >&2; return 75; fi
  for t in histor-log-v2-witness-push.timer histor-log-v2-backup.timer; do
    s=$(systemctl show $t -p NextElapseUSecRealtime --value)
    if [[ -n "$s" && "$s" != n/a ]] && (( $(date -d "$s" +%s) - $(date +%s) < 180 )); then echo "$t is due within 3 minutes" >&2; return 75; fi
  done; }
healthy() { for _ in $(seq 90); do [[ $(docker inspect -f '{{.State.Health.Status}}' $c) = healthy ]] && return 0; sleep 2; done; return 1; }
restore() {
  "${compose[@]}" stop log
  if [[ $(sql "SELECT count(*) FROM schema_migrations WHERE version = 29") = 1 ]]; then
    sql "COPY (SELECT id, libraries FROM changes WHERE libraries IS NOT NULL) TO STDOUT" > "$kit/libraries-at-rollback.tsv"
    sql "BEGIN; ALTER TABLE changes DROP COLUMN IF EXISTS libraries; DELETE FROM schema_migrations WHERE version = 29; COMMIT"
  fi
  cp -p "$kit/env.before" .env; "${compose[@]}" up -d --no-deps --no-build --pull never log; healthy; }
check() {
  [[ $(docker exec $c python -B -c 'import histor; print(histor.__version__)') = 0.14.35 ]]
  docker exec -w /app $c sha256sum $(cut -c67- "$kit/main.sha") | diff "$kit/main.sha" -
  [[ $(sql "SELECT max(version) FROM schema_migrations") = 29 ]]
  [[ $(sql "SELECT count(*) FROM information_schema.columns WHERE table_name = 'changes' AND column_name = 'libraries'") = 1 ]]
  local id; id=$(sql "SELECT max(id) FROM changes")
  for b in $base https://histor.modelmarket.dev; do
    get "$b/api/v1/changes/$id" | python3 -c '
import json, sys
def has(o):
    if isinstance(o, dict): return "libraries" in o or any(has(v) for v in o.values())
    if isinstance(o, list): return any(has(v) for v in o)
    return False
assert has(json.load(sys.stdin)), "the change has no libraries member"'
    get "$b/api/v1/issuer" > /dev/null
  done
  # The log's own address: histor.modelmarket.dev/log/ is the previous log, so its checkpoint is not asked there.
  get $base/log/v2/checkpoint > /dev/null; get https://logs.modelmarket.dev/log/v2/checkpoint > /dev/null
  echo "change $id answers with the libraries member, locally and on the public address"; }
case "${1:-}" in
build)
  [[ $(docker inspect -f '{{.Image}}' $c) = "$old_id" && $(docker image inspect -f '{{.Id}}' $old_tag) = "$old_id" ]]
  (cd "$kit/payload" && sha256sum -c --quiet "$kit/payload.sha")
  docker build --pull=false --network none -q -t $new_tag -f - "$kit/payload" <<D
FROM $old_tag
USER 0
COPY histor/ /app/histor/
COPY docs/landing/ /app/docs/landing/
RUN find /app -name '._*' -delete
USER 65532:65532
RUN python -B -c 'from histor.app import create_app; import histor; assert histor.__version__ == "0.14.35"'
D
  docker image inspect -f '{{.Id}} user={{.Config.User}}' $new_tag | tee "$kit/image-id"
  docker run --rm --network none --entrypoint sh -w /app $new_tag -c 'sha256sum '"$(cut -c67- "$kit/main.sha" | tr '\n' ' ')" | diff "$kit/main.sha" -
  [[ $(docker run --rm --network none --entrypoint sh $new_tag -c 'find /app -name "._*" | wc -l') = 0 ]]
  echo BUILD-OK ;;
switch)
  idle
  [[ $(docker inspect -f '{{.Image}}' $c) = "$old_id" && "$(docker image inspect -f '{{.Id}} user={{.Config.User}}' $new_tag)" = "$(cat "$kit/image-id")" ]]
  grep -Fxq "HISTOR_IMAGE=$old_tag" .env; cp -p .env "$kit/env.before"; get $base/log/v2/checkpoint > "$kit/before.checkpoint"
  [[ $(sql "SELECT max(version) FROM schema_migrations") = 28 ]]
  trap 'rc=$?; trap - ERR; echo "check failed; restoring the previous image" >&2; docker logs --tail 40 $c > "$kit/failed.log" 2>&1 || true; restore; exit $rc' ERR
  sed -i "s|^HISTOR_IMAGE=.*|HISTOR_IMAGE=$new_tag|" .env
  "${compose[@]}" up -d --no-deps --no-build --pull never log; healthy
  check
  get $base/log/v2/checkpoint > "$kit/after.checkpoint"; (( $(sed -n 2p "$kit/after.checkpoint") >= $(sed -n 2p "$kit/before.checkpoint") ))
  trap - ERR; echo "SWITCH-OK tree $(sed -n 2p "$kit/before.checkpoint") -> $(sed -n 2p "$kit/after.checkpoint")" ;;
check) check ;;
rollback) idle; restore; echo ROLLED-BACK ;;
*) exit 2 ;;
esac
