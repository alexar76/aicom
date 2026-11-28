#!/usr/bin/env bash
# Production HISTOR onto histor-histor:mldsa44-own-20261128 = the running image plus five files of aicom 5ad52c7ad,
# and HISTOR_CHECKPOINT_MLDSA44=1: the log makes an ML-DSA-44 key of its own (checkpoint-mldsa44.key on the data
# volume) and adds its line to every checkpoint from the next head on. No migration; two rows in `meta`.
# Rollback: ./switch.sh rollback — the old image, compose file and .env. The key file and the two meta rows stay
# (the old code reads neither); turning the setting on again later continues with the same key.
set -euo pipefail
D=/root/histor-mldsa44-own-20261128
NEW=$(cat $D/new-image-id); OLD=$(cat $D/old-image-id)
FILES="checkpoint.py config.py keys.py service.py app.py"
C="docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml"
cd /opt/histor
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/switch.log"; }
sql() { docker exec -i histor-histor-postgres-1 sh -c 'psql -U ${POSTGRES_USER:-histor} -d ${POSTGRES_DB:-histor} -At'; }
crawls_running() { echo "SELECT count(*) FROM runs WHERE kind='crawl' AND finished_at IS NULL;" | sql; }
up() {
  docker tag "$1" histor-histor:latest
  $C up -d --no-deps --no-build histor >> "$D/switch.log" 2>&1
  for i in $(seq 1 60); do
    s="$(docker inspect -f '{{.State.Health.Status}}' histor-histor-1)"; [ "$s" = healthy ] && break; sleep 5
  done
  log "health=$s image=$(docker inspect -f '{{.Image}}' histor-histor-1)"
  [ "$s" = healthy ] && [ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$1" ]
}
back() {
  [ -f "$D/docker-compose.prev.yml" ] && cp -p "$D/docker-compose.prev.yml" /opt/histor/docker-compose.yml
  [ -f "$D/env.prev" ] && cp -p "$D/env.prev" /opt/histor/.env
  up "$OLD" || return 1
  if [ -d "$D/opt-prev" ]; then cp -p "$D"/opt-prev/*.py /opt/histor/histor/; log "restored /opt/histor/histor"; fi
}
if [ "${1:-}" = rollback ]; then back && log "ROLLED-BACK"; exit; fi
[ "$(docker image inspect -f '{{.Id}}' histor-histor:mldsa44-own-20261128)" = "$NEW" ]
[ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$OLD" ] || { log "production does not run $OLD; not switching"; exit 1; }
[ "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$OLD" ] || { log "latest is not $OLD; not switching"; exit 1; }
[ "$(echo 'SELECT max(version) FROM schema_migrations;' | sql)" = 27 ] || { log "the database is not at migration 27; not switching"; exit 1; }
[ "${ALLOW_CRAWL:-0}" = 1 ] || [ "$(crawls_running)" = 0 ] || { log "a crawl is running; not switching"; exit 1; }
! systemctl is-active -q histor-witness-push.service || { log "a witness push is running; not switching"; exit 1; }
! grep -q '^HISTOR_CHECKPOINT_MLDSA44=' /opt/histor/.env || { log ".env already has the setting; not switching"; exit 1; }
log "start"
cp -p /opt/histor/docker-compose.yml "$D/docker-compose.prev.yml"
install -m 0600 /opt/histor/.env "$D/env.prev"
cp "$D/docker-compose.yml" /opt/histor/docker-compose.yml
printf '\n# 2026-11-28: the log signs its checkpoints with an ML-DSA-44 key of its own as well\nHISTOR_CHECKPOINT_MLDSA44=1\n' >> /opt/histor/.env
if ! up "$NEW"; then log "SWITCH-FAILED"; docker logs --tail 15 histor-histor-1 2>&1 | cut -c1-200 >> "$D/switch.log"; back && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
sleep 15
ok=1
for p in / /health /api/v1/stats "/api/v1/changes?limit=2" /feed.xml /assets/desk.js /checkpoint /log/checkpoint /api/v1/log/checkpoint/cosigned /api/v1/issuer "/api/v1/check?endpoint=https://www.stackerscan.com/mcp"; do
  c=$(curl -s -o /dev/null -w "%{http_code}" --max-time 30 --resolve histor.modelmarket.dev:443:127.0.0.1 "https://histor.modelmarket.dev$p")
  log "route $p $c"; [ "$c" = 200 ] || ok=0
done
k=$(docker exec histor-histor-1 sh -c 'stat -c "%s %a %u" /data/checkpoint-mldsa44.key' 2>&1)
m=$(echo "SELECT string_agg(key || '=' || value, ' ' ORDER BY key) FROM meta WHERE key LIKE 'checkpoint_mldsa44%';" | sql)
v=$(docker exec histor-histor-1 node -e 'console.log(require("/app/scanner/node_modules/@aimarket/warden/package.json").version)' 2>&1)
log "key file (bytes mode owner) $k; meta $m; vendored warden $v"
[ "$k" = "32 600 65532" ] || ok=0
[ "$v" = "$(cat $D/warden-before)" ] || ok=0
line=""
for i in $(seq 1 36); do
  line=$(docker exec -i -w /app -e PYTHONPATH=/app histor-histor-1 python - < "$D/check_line.py" 2>&1 | tail -1) && break
  case "$line" in waiting*) sleep 10 ;; *) break ;; esac
done
log "checkpoint: $line"
case "$line" in *"both of the log lines verify") ;; *) ok=0 ;; esac
if [ $ok = 1 ]; then
  mkdir -p "$D/opt-prev"
  for f in $FILES; do cp -p "/opt/histor/histor/$f" "$D/opt-prev/$f"; cp "$D/overlay/histor/$f" "/opt/histor/histor/$f"; done
  log "/opt/histor/histor updated (previous files in $D/opt-prev)"
  log "SWITCH-OK"
else log "CHECK-FAILED: rolling back"; back && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
