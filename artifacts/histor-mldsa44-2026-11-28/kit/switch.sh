#!/usr/bin/env bash
# Production HISTOR onto histor-histor:mldsa44-20261128 = the image `latest` pointed to on 2026-11-28 (the running
# application's image plus the peer-check modules of 2026-11-27, tagged histor-histor:pre-mldsa44-20261128) plus four
# files of aicom ac7bd6976: ML-DSA-44 verifier keys and checkpoint cosignatures. Compose runs "histor-histor:latest",
# so the switch retags latest and recreates the service without building; the witness push runs from the same tag.
# No migration. Then the witness list gets the ML-DSA-44 key of the one witness that publishes one.
# Rollback: ./switch.sh rollback (the old code reads the new witness list — it ignores "vkeys" — and serves a stored
# row that holds two lines; the list is put back all the same).
set -euo pipefail
D=/root/histor-mldsa44-20261128
NEW=$(cat $D/new-image-id); OLD=$(cat $D/old-image-id); BASE=$(cat $D/base-image-id)
FILES="checkpoint.py cosign_cli.py store.py witness.py"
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
  # The peer check and the witness push run throw-away containers from `latest`; the application keeps its image by id.
  docker tag "$BASE" histor-histor:latest
  if [ -d "$D/opt-prev" ]; then cp -p "$D"/opt-prev/*.py /opt/histor/histor/; log "restored /opt/histor/histor"; fi
  if [ -f "$D/witnesses.prev.json" ]; then install -m 0644 "$D/witnesses.prev.json" /etc/histor/witnesses.json; log "restored /etc/histor/witnesses.json"; fi
  if [ -f "$D/witnesses.staging.prev.json" ]; then cp -p "$D/witnesses.staging.prev.json" /opt/histor/deploy/witnesses.staging.json; fi
}
if [ "${1:-}" = rollback ]; then back && log "ROLLED-BACK"; exit; fi
[ "$(docker image inspect -f '{{.Id}}' histor-histor:mldsa44-20261128)" = "$NEW" ]
[ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$OLD" ] || { log "production does not run $OLD; not switching"; exit 1; }
[ "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$BASE" ] || { log "latest is not $BASE; not switching"; exit 1; }
[ "$(echo 'SELECT max(version) FROM schema_migrations;' | sql)" = 27 ] || { log "the database is not at migration 27; not switching"; exit 1; }
[ "${ALLOW_CRAWL:-0}" = 1 ] || [ "$(crawls_running)" = 0 ] || { log "a crawl is running; not switching"; exit 1; }
[ "$(sha256sum /etc/histor/witnesses.json | cut -c1-12)" = d81e0277d1cd ] || { log "the witness list is not the one this was prepared against; not switching"; exit 1; }
! systemctl is-active -q histor-witness-push.service || { log "a witness push is running; not switching"; exit 1; }
log "start"
if ! up "$NEW"; then log "SWITCH-FAILED"; back && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
sleep 20
ok=1
for p in / /health /api/v1/stats "/api/v1/changes?limit=2" /feed.xml /assets/desk.js /checkpoint /api/v1/log/checkpoint/cosigned /api/v1/issuer "/api/v1/check?endpoint=https://www.stackerscan.com/mcp"; do
  c=$(curl -s -o /dev/null -w "%{http_code}" --max-time 30 --resolve histor.modelmarket.dev:443:127.0.0.1 "https://histor.modelmarket.dev$p")
  log "route $p $c"; [ "$c" = 200 ] || ok=0
done
m=$(echo 'SELECT max(version) FROM schema_migrations;' | sql)
r=$(docker exec -w /app -e PYTHONPATH=/app histor-histor-1 python -c "from histor import checkpoint as c, cosign_cli as w; print(c.MLDSA44_TYPE, c.mldsa44_available(), hasattr(w.WitnessTarget, 'key_for'))" 2>&1)
v=$(docker exec histor-histor-1 node -e 'console.log(require("/app/scanner/node_modules/@aimarket/warden/package.json").version)' 2>&1)
n=$(curl -s --max-time 30 --resolve histor.modelmarket.dev:443:127.0.0.1 https://histor.modelmarket.dev/api/v1/log/checkpoint/cosigned | grep -c '^— ' || true)
log "migration $m; checkpoint and witness-submit $r; vendored warden $v; signature lines on the cosigned checkpoint $n"
[ "$m" = 27 ] || ok=0
[ "$r" = "6 True True" ] || ok=0
[ "$v" = "$(cat $D/warden-before)" ] || ok=0
[ "$n" -ge 2 ] || ok=0
if [ $ok = 1 ]; then
  mkdir -p "$D/opt-prev"
  for f in $FILES; do cp -p "/opt/histor/histor/$f" "$D/opt-prev/$f"; cp "$D/overlay/histor/$f" "/opt/histor/histor/$f"; done
  log "/opt/histor/histor updated (previous files in $D/opt-prev)"
  cp -p /etc/histor/witnesses.json "$D/witnesses.prev.json"
  cp -p /opt/histor/deploy/witnesses.staging.json "$D/witnesses.staging.prev.json"
  install -m 0644 "$D/witnesses.json" /etc/histor/witnesses.json
  cp "$D/witnesses.json" /opt/histor/deploy/witnesses.staging.json
  log "witness list installed (previous in $D/witnesses.prev.json): $(python3 -c 'import json,sys; d=json.load(open(sys.argv[1])); print(len(d), "witnesses,", sum(1+len(e.get("vkeys") or []) for e in d), "keys")' /etc/histor/witnesses.json)"
  log "SWITCH-OK"
else log "CHECK-FAILED: rolling back"; back && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
