#!/bin/bash
# HISTOR 0.14.36 on log v2: eleven files of main over the running image (five Python files, six landing assets).
#   build | switch | check | rollback
# No migration: the schema stays at revision 29, so a rollback is the previous image and nothing else.
# What it changes for a reader: a server only the previous log knew (3,478 on 30 December 2026) answers from that
# log's record instead of 404. The check asks for the public example, 236eb5f0481cc99c, which was one of them.
set -Eeuo pipefail
umask 077
kit=$(cd "$(dirname "$0")" && pwd); cd /opt/histor-log-v2
c=histor-log-v2-log-1; db=histor-log-v2-db-1
old_tag=histor-log-v2:libraries-01435-20261230
old_id=sha256:5c526dcd516ea5261d7912a7d8710b87e05c37a1603c02dfc44532c2f966205f
new_tag=histor-log-v2:earlier-only-01436-20261231
sample=236eb5f0481cc99c      # known to the previous log only
listed=a792a696e5b056eb      # listed by this log
compose=(docker compose -p histor-log-v2 -f compose.yml); base=http://127.0.0.1:9491
get() { curl -fsS --max-time 20 -H 'Cache-Control: no-cache' "$@"; }
code() { curl -sS -o /dev/null -w '%{http_code}' --max-time 20 -H 'Cache-Control: no-cache' "$@"; }
sql() { docker exec $db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "$1"' sh "$1"; }
idle() {
  local a t s; a=$(sql "SELECT kind FROM runs WHERE finished_at IS NULL AND kind <> 'remote'")
  if [[ -n "$a" ]] || systemctl is-active -q histor-log-v2-witness-push.service histor-log-v2-backup.service histor-offhost-backup.service; then echo "busy (${a:-host job})" >&2; return 75; fi
  for t in histor-log-v2-witness-push.timer histor-log-v2-backup.timer; do
    s=$(systemctl show $t -p NextElapseUSecRealtime --value)
    if [[ -n "$s" && "$s" != n/a ]] && (( $(date -d "$s" +%s) - $(date +%s) < 180 )); then echo "$t is due within 3 minutes" >&2; return 75; fi
  done; }
healthy() { for _ in $(seq 90); do [[ $(docker inspect -f '{{.State.Health.Status}}' $c) = healthy ]] && return 0; sleep 2; done; return 1; }
restore() { "${compose[@]}" stop log; cp -p "$kit/env.before" .env; "${compose[@]}" up -d --no-deps --no-build --pull never log; healthy; }
# The addresses that answer the same before and after the switch: asked of the RUNNING service before anything changes.
steady() {
  for b in $base https://histor.modelmarket.dev; do
    get "$b/api/v1/issuer" > /dev/null
    [[ $(code "$b/api/v1/servers/$listed") = 200 ]]
    [[ $(code "$b/api/v1/servers/0000000000000000") = 404 ]]
    [[ $(code "$b/s/0000000000000000") = 404 ]]
  done
  # The log's own address: histor.modelmarket.dev/log/ is the previous log, so its checkpoint is not asked there.
  get $base/log/v2/checkpoint > /dev/null; get https://logs.modelmarket.dev/log/v2/checkpoint > /dev/null
  # The previous log must be readable where this one will ask for it.
  get "https://histor.modelmarket.dev/log/api/v1/servers/$sample" > /dev/null; }
check() {
  [[ $(docker exec $c python -B -c 'import histor; print(histor.__version__)') = 0.14.36 ]]
  docker exec -w /app $c sha256sum $(cut -c67- "$kit/main.sha") | diff "$kit/main.sha" -
  [[ $(sql "SELECT max(version) FROM schema_migrations") = 29 ]]
  steady
  for b in $base https://histor.modelmarket.dev; do
    get "$b/api/v1/servers/$sample" | python3 -c '
import json, sys
d = json.load(sys.stdin)
assert d.get("log"), "the record does not say which log it comes from"
assert d["server"]["thisLog"] is None and d["server"]["badgeText"] is None
assert d["predecessor"]["included"] is True and d["predecessor"]["record"].endswith("/log/api/v1/servers/'"$sample"'")
rows = d["timeline"] + d["changes"] + d["labels"]
assert rows and all(r.get("log") == d["log"] for r in rows), "a row is not marked with its log"'
    get "$b/api/v1/servers/$listed" | python3 -c '
import json, sys
d = json.load(sys.stdin)
assert "log" not in d, "a server this log lists must not be marked as the previous log only"'
    page=$(get "$b/s/$sample"); grep -q 'warn-t earlier-only' <<<"$page"; ! grep -q "feed.xml?watch=$sample" <<<"$page"
    [[ $(code "$b/s/$sample?lang=ru") = 200 ]]
  done
  echo "server $sample answers from the previous log, locally and on the public address"; }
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
RUN python -B -c 'from histor.app import create_app; import histor; assert histor.__version__ == "0.14.36"'
D
  docker image inspect -f '{{.Id}} user={{.Config.User}}' $new_tag | tee "$kit/image-id"
  docker run --rm --network none --entrypoint sh -w /app $new_tag -c 'sha256sum '"$(cut -c67- "$kit/main.sha" | tr '\n' ' ')" | diff "$kit/main.sha" -
  [[ $(docker run --rm --network none --entrypoint sh $new_tag -c 'find /app -name "._*" | wc -l') = 0 ]]
  echo BUILD-OK ;;
steady) steady; echo STEADY-OK ;;
switch)
  idle
  [[ $(docker inspect -f '{{.Image}}' $c) = "$old_id" && "$(docker image inspect -f '{{.Id}} user={{.Config.User}}' $new_tag)" = "$(cat "$kit/image-id")" ]]
  grep -Fxq "HISTOR_IMAGE=$old_tag" .env; cp -p .env "$kit/env.before"; get $base/log/v2/checkpoint > "$kit/before.checkpoint"
  [[ $(sql "SELECT max(version) FROM schema_migrations") = 29 ]]
  steady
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
