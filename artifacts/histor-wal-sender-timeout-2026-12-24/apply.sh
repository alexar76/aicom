#!/usr/bin/env bash
# HISTOR log v2: PostgreSQL's wal_sender_timeout from 15 s to 60 s. The setting is a command-line flag of the database
# container, so the container is recreated: the log stops for about a minute. Run on histor-new from the kit folder,
# which holds the new compose.yml (artifacts/histor-v2-takeover-2026-12-20/compose.switch.yml of main).
#   ./apply.sh check | apply | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd /opt/histor-log-v2
old_sha=2f949e8dd6b2e3d9987765c071506c6ab764efd7fa8bbba5a1fe0848fa7bd5f5
new_sha=9245cc606340f6acb76cd001ef186a495d458020ab9c727d7076c6422bdc8b1e
db=histor-log-v2-db-1; c=histor-log-v2-log-1
compose=(docker compose -p histor-log-v2 -f compose.yml)
sql() { docker exec "$db" sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "$1"' sh "$1"; }
sha() { sha256sum "$1" | cut -d' ' -f1; }
healthy() { for _ in $(seq 1 "$2"); do [ "$(docker inspect -f '{{.State.Health.Status}}' "$1" 2>/dev/null)" = healthy ] && return 0; sleep 2; done; return 1; }
streaming() {
  for _ in $(seq 1 60); do
    [ "$(sql "SELECT count(*) FROM pg_stat_replication WHERE state = 'streaming' AND pg_wal_lsn_diff(pg_current_wal_flush_lsn(), flush_lsn) < 1048576")" = 1 ] && return 0
    sleep 2
  done; return 1
}
idle() {
  # Not during a crawl, a witness push or a backup of v2.
  local active next
  active="$(sql "SELECT kind FROM runs WHERE finished_at IS NULL AND kind <> 'remote'" 2>/dev/null || true)"
  if [ -n "$active" ] || systemctl is-active -q histor-log-v2-witness-push.service histor-log-v2-backup.service; then
    echo "v2 busy (unfinished runs: ${active:-none}); retry when idle"; return 75
  fi
  next="$(date -d "$(systemctl show histor-log-v2-witness-push.timer -p NextElapseUSecRealtime --value)" +%s 2>/dev/null || echo 0)"
  if [ "$next" -gt 0 ] && [ $((next - $(date +%s))) -lt 180 ]; then echo "witness push due within three minutes; retry after it"; return 75; fi
}
install() {  # $1 = compose file to run with, $2 = setting expected afterwards
  "${compose[@]}" stop -t 60 log
  streaming || echo "standby had not flushed everything before the stop (PostgreSQL sends the rest while it shuts down)"
  "${compose[@]}" stop -t 120 db
  cp -p "$1" compose.yml.new && mv compose.yml.new compose.yml
  "${compose[@]}" up -d --no-build --pull never db
  healthy "$db" 60 || { echo "database not healthy"; return 1; }
  [ "$(sql 'SHOW wal_sender_timeout')" = "$2" ] || { echo "wal_sender_timeout is $(sql 'SHOW wal_sender_timeout'), not $2"; return 1; }
  "${compose[@]}" up -d --no-deps --no-build --pull never log
  healthy "$c" 90 || { echo "log not healthy"; return 1; }
}
case "${1:-}" in
check)
  echo "live compose:  $(sha compose.yml) (expected before: $old_sha)"
  echo "new compose:   $(sha "$D/compose.yml") (expected: $new_sha)"
  docker compose -p histor-log-v2 --project-directory /opt/histor-log-v2 -f "$D/compose.yml" config -q && echo "new compose parses with the live settings"
  echo "setting now:   $(sql 'SHOW wal_sender_timeout')"
  echo "standby:       $(sql "SELECT application_name || ' ' || state || ' lag ' || pg_wal_lsn_diff(pg_current_wal_flush_lsn(), flush_lsn) FROM pg_stat_replication")"
  echo "log image:     $(docker inspect -f '{{.Config.Image}}' $c) (not changed by this kit)"
  idle && echo "idle: yes" ;;
apply)
  [ "$(sha compose.yml)" = "$old_sha" ] || { echo "live compose.yml is not the file this kit was prepared against"; exit 1; }
  [ "$(sha "$D/compose.yml")" = "$new_sha" ] || { echo "kit compose.yml is not the prepared file"; exit 1; }
  idle
  before="$(curl -s localhost:9491/log/v2/checkpoint | sed -n 2p)"
  cp -p compose.yml "$D/compose.before"
  started=$(date +%s)
  if install "$D/compose.yml" 1min && streaming; then
    after="$(curl -s localhost:9491/log/v2/checkpoint | sed -n 2p)"
    [ -n "$after" ] && [ "$after" -ge "$before" ] || { echo "FAILED: checkpoint $before -> ${after:-none}"; exit 1; }
    echo "OK apply: wal_sender_timeout $(sql 'SHOW wal_sender_timeout'); checkpoint $before -> $after; standby streaming; $(( $(date +%s) - started )) s"
    curl -s localhost:9491/health; echo
  else
    echo "FAILED apply; restoring the previous compose.yml"; install "$D/compose.before" 15s; exit 1
  fi ;;
rollback)
  test -f "$D/compose.before" || { echo "no compose.before in the kit: apply has not run"; exit 1; }
  idle
  install "$D/compose.before" 15s && streaming && echo "OK rollback: wal_sender_timeout $(sql 'SHOW wal_sender_timeout')" ;;
*) echo "usage: apply.sh check|apply|rollback"; exit 2 ;;
esac
