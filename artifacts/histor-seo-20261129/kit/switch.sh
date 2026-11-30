#!/usr/bin/env bash
# Production HISTOR onto histor-histor:seo-20261129 = the image `latest` named (f721b514) plus app.py and
# server_page_text.py of aicom main: query-shaped server-page titles with facts in the description, robots.txt
# closing /api/v1/labels/, /api/v1/journey/ and /badge/, X-Robots-Tag: noindex on /api/ and /badge/. No migration,
# no setting, nothing written to the database.
# Rollback: ./switch.sh rollback — `latest` and the app back on f721b514, /opt/histor's two files restored.
set -euo pipefail
D=/root/histor-seo-20261129
NEW=$(cat $D/new-image-id); OLD=$(cat $D/old-image-id); RUN=$(cat $D/run-image-id)
FILES="app.py server_page_text.py"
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
  up "$OLD" || return 1
  if [ -d "$D/opt-prev" ]; then cp -p "$D"/opt-prev/*.py /opt/histor/histor/; log "restored /opt/histor/histor"; fi
}
if [ "${1:-}" = rollback ]; then back && log "ROLLED-BACK"; exit; fi
[ "$(docker image inspect -f '{{.Id}}' histor-histor:seo-20261129)" = "$NEW" ]
[ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$RUN" ] || { log "production does not run $RUN; not switching"; exit 1; }
[ "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$OLD" ] || { log "latest is not $OLD; not switching"; exit 1; }
[ "$(echo 'SELECT max(version) FROM schema_migrations;' | sql)" = 27 ] || { log "the database is not at migration 27; not switching"; exit 1; }
[ "${ALLOW_CRAWL:-0}" = 1 ] || [ "$(crawls_running)" = 0 ] || { log "a crawl is running; not switching"; exit 1; }
! systemctl is-active -q histor-witness-push.service || { log "a witness push is running; not switching"; exit 1; }
! systemctl is-active -q histor-peers.service || { log "the peer checks are running; not switching"; exit 1; }
[ -z "$(docker ps -q --filter name=histor-peers-)" ] || { log "a peer check container is running; not switching"; exit 1; }
log "start"
if ! up "$NEW"; then log "SWITCH-FAILED"; docker logs --tail 15 histor-histor-1 2>&1 | cut -c1-200 >> "$D/switch.log"; back && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
sleep 15
ok=1
for p in / /health /api/v1/stats "/api/v1/changes?limit=2" /feed.xml /assets/desk.js /checkpoint /api/v1/log/checkpoint/cosigned /api/v1/issuer /api/v1/servers/1625252684c932f6 /s/1625252684c932f6 /sitemap.xml /robots.txt "/v0.1/servers?limit=1"; do
  c=$(curl -s -o /dev/null -w "%{http_code}" --max-time 30 --resolve histor.modelmarket.dev:443:127.0.0.1 "https://histor.modelmarket.dev$p")
  log "route $p $c"; [ "$c" = 200 ] || ok=0
done
r=$(curl -s --max-time 30 http://127.0.0.1:9490/robots.txt | tr '\n' ' ')
log "robots: $r"
case "$r" in *"Disallow: /badge/"*"Sitemap:"*) ;; *) ok=0 ;; esac
case "$r" in *"Disallow: /api/v1/servers"*|*"Disallow: /api/ "*) ok=0 ;; esac
xr=$(curl -s -o /dev/null -D - --max-time 30 http://127.0.0.1:9490/api/v1/stats | tr -d '\r' | grep -i '^x-robots-tag:' || true)
log "api header: $xr"; [ "$xr" = "x-robots-tag: noindex" ] || ok=0
pg=$(curl -s --max-time 30 http://127.0.0.1:9490/s/1625252684c932f6)
title=$(printf '%s' "$pg" | grep -o '<title>[^<]*' | head -1); desc=$(printf '%s' "$pg" | grep -o '<meta name="description" content="[^"]*' | head -1 | cut -c1-200)
log "page $title | $desc"
case "$title" in *"MCP server: tools and change history · HISTOR"*|*"MCP package: tools and change history · HISTOR"*) ;; *) ok=0 ;; esac
pxr=$(curl -s -o /dev/null -D - --max-time 30 http://127.0.0.1:9490/s/1625252684c932f6 | tr -d '\r' | grep -ci '^x-robots-tag' || true)
[ "$pxr" = 0 ] || { log "a server page carries X-Robots-Tag"; ok=0; }
k=$(docker exec histor-histor-1 sh -c 'stat -c "%s %a %u" /data/checkpoint-mldsa44.key' 2>&1)
v=$(docker exec histor-histor-1 node -e 'console.log(require("/app/scanner/node_modules/@aimarket/warden/package.json").version)' 2>&1)
log "ML-DSA key file (bytes mode owner) $k; vendored warden $v"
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
