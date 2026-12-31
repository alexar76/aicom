#!/bin/bash
# Switch on repeat installs on log v2 (owner, 30 December: «включай»): 30 days, 150 a crawl.
#   apply | rollback        The image does not change; only compose.yml gains two environment lines.
set -Eeuo pipefail
umask 077
kit=$(cd "$(dirname "$0")" && pwd); cd /opt/histor-log-v2
c=histor-log-v2-log-1; db=histor-log-v2-db-1
image=sha256:5c526dcd516ea5261d7912a7d8710b87e05c37a1603c02dfc44532c2f966205f
before=9245cc606340f6acb76cd001ef186a495d458020ab9c727d7076c6422bdc8b1e
compose=(docker compose -p histor-log-v2 -f compose.yml); base=http://127.0.0.1:9491
get() { curl -fsS --max-time 20 -H 'Cache-Control: no-cache' "$@"; }
sql() { docker exec $db sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "$1"' sh "$1"; }
sum() { sha256sum "$1" | cut -d' ' -f1; }
idle() {
  local a t s; a=$(sql "SELECT kind FROM runs WHERE finished_at IS NULL AND kind <> 'remote'")
  if [[ -n "$a" ]] || systemctl is-active -q histor-log-v2-witness-push.service histor-log-v2-backup.service histor-offhost-backup.service; then echo "busy (${a:-host job})" >&2; return 75; fi
  for t in histor-log-v2-witness-push.timer histor-log-v2-backup.timer; do
    s=$(systemctl show $t -p NextElapseUSecRealtime --value)
    if [[ -n "$s" && "$s" != n/a ]] && (( $(date -d "$s" +%s) - $(date +%s) < 180 )); then echo "$t is due within 3 minutes" >&2; return 75; fi
  done; }
healthy() { for _ in $(seq 90); do [[ $(docker inspect -f '{{.State.Health.Status}}' $c) = healthy ]] && return 0; sleep 2; done; return 1; }
read_settings() { docker exec $c python -B -c 'from histor.config import load_settings as l; s = l(); print(s.package_repeat_days, s.package_repeat_per_crawl)'; }
up() { "${compose[@]}" up -d --no-deps --no-build --pull never log; healthy; }
check() {  # $1: the two settings expected
  [[ $(docker inspect -f '{{.Image}}' $c) = "$image" ]]
  [[ $(read_settings) = "$1" ]]
  [[ $(docker exec $c python -B -c 'import histor; print(histor.__version__)') = 0.14.35 ]]
  [[ $(sql "SELECT max(version) FROM schema_migrations") = 29 ]]
  local id; id=$(sql "SELECT max(id) FROM changes")
  for b in $base https://histor.modelmarket.dev; do get "$b/api/v1/changes/$id" > /dev/null; get "$b/api/v1/issuer" > /dev/null; done
  get $base/log/v2/checkpoint > /dev/null; get https://logs.modelmarket.dev/log/v2/checkpoint > /dev/null; }
case "${1:-}" in
apply)
  idle
  [[ $(sum compose.yml) = "$before" && $(docker inspect -f '{{.Image}}' $c) = "$image" && $(read_settings) = "0 0" ]]
  [[ $(sum "$kit/compose.repeat.yml") = "$(cat "$kit/compose.repeat.sha")" ]]
  docker compose -p histor-log-v2 -f "$kit/compose.repeat.yml" --project-directory /opt/histor-log-v2 config -q
  # Only the log service's environment may differ between the two files.
  [[ $(diff <(grep -v 'HISTOR_PACKAGE_REPEAT_\|^      # Owner 2026-12-30\|^      # unchanged version once\|^      # already come round' "$kit/compose.repeat.yml") compose.yml | wc -l) = 0 ]]
  cp -p compose.yml "$kit/compose.before-repeat.yml"; get $base/log/v2/checkpoint > "$kit/repeat-before.checkpoint"
  trap 'rc=$?; trap - ERR; echo "check failed; restoring the previous compose file" >&2; cp -p "$kit/compose.before-repeat.yml" compose.yml; up; exit $rc' ERR
  install -o root -g root -m 0644 "$kit/compose.repeat.yml" compose.yml
  up; check "30 150"
  get $base/log/v2/checkpoint > "$kit/repeat-after.checkpoint"; (( $(sed -n 2p "$kit/repeat-after.checkpoint") >= $(sed -n 2p "$kit/repeat-before.checkpoint") ))
  trap - ERR; echo "REPEAT-ON 30 days, 150 a crawl; tree $(sed -n 2p "$kit/repeat-before.checkpoint") -> $(sed -n 2p "$kit/repeat-after.checkpoint"); started $(docker inspect -f '{{.State.StartedAt}}' $c)" ;;
rollback)
  idle
  [[ $(sum "$kit/compose.before-repeat.yml") = "$before" ]]
  cp -p "$kit/compose.before-repeat.yml" compose.yml; up; check "0 0"; echo REPEAT-OFF ;;
*) exit 2 ;;
esac
