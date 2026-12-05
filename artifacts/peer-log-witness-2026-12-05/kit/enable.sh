#!/usr/bin/env bash
# HISTOR's witness learns Canari's log: HISTOR_WITNESS_LOGS=/data/witness-logs.json (compose line + host .env) and
# a container recreate on the SAME image. Then the peer-log audit runs once and hands Canari's checkpoint to the
# witness (old size 0: first contact). Rollback: ./enable.sh rollback (compose file, .env, recreate).
set -euo pipefail
D=/root/histor-witness-canari-20261206
IMG=sha256:42755167f28aecb8664c4f3b4de59dcd3556f604aa2a9768f7498a3de747cc6b
PRE_COMPOSE=7cfb8b068ee1d52595ca97598113f6cd6a2d92847736e5f93ae3211e762e982a
NEW_COMPOSE=d41701fb02791b635180abea96e5cf582c20acf19234c1fe2c05bbf1714920b6
VOL=/var/lib/docker/volumes/histor_histor-data/_data
ORIGIN="github.com/lanbass869-cell/canari/log"
C="docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml"
cd /opt/histor
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/enable.log"; }
sql() { docker exec -i histor-histor-postgres-1 sh -c 'psql -U ${POSTGRES_USER:-histor} -d ${POSTGRES_DB:-histor} -At'; }
up() {
  $C up -d --no-deps --no-build histor >> "$D/enable.log" 2>&1
  for i in $(seq 1 60); do
    s="$(docker inspect -f '{{.State.Health.Status}}' histor-histor-1)"; [ "$s" = healthy ] && break; sleep 5
  done
  log "health=$s image=$(docker inspect -f '{{.Image}}' histor-histor-1)"
  [ "$s" = healthy ] && [ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$IMG" ]
}
restore() { cp -p "$D/docker-compose.yml.before" docker-compose.yml; cp -p "$D/env.before" .env; }
if [ "${1:-}" = rollback ]; then restore; up && log "ROLLED-BACK"; exit; fi
[ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$IMG" ] || { log "production does not run $IMG; not enabling"; exit 1; }
[ "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$IMG" ] || { log "latest is not $IMG; not enabling"; exit 1; }
[ "$(sha256sum docker-compose.yml | cut -c1-64)" = "$PRE_COMPOSE" ] || { log "compose file is not the expected one; not enabling"; exit 1; }
[ "$(sha256sum "$D/docker-compose.yml" | cut -c1-64)" = "$NEW_COMPOSE" ] || { log "kit compose differs; not enabling"; exit 1; }
! grep -q '^HISTOR_WITNESS_LOGS=' .env || { log ".env already names HISTOR_WITNESS_LOGS; not enabling"; exit 1; }
[ "$(echo "SELECT count(*) FROM runs WHERE kind='crawl' AND finished_at IS NULL;" | sql)" = 0 ] || { log "a crawl is running; not enabling"; exit 1; }
! systemctl is-active -q histor-witness-push.service || { log "a witness push is running; not enabling"; exit 1; }
! systemctl is-active -q histor-peers.service || { log "the peer checks are running; not enabling"; exit 1; }
cp -p docker-compose.yml "$D/docker-compose.yml.before"; cp -p .env "$D/env.before"
install -o 65532 -g 65532 -m 644 "$D/witness-logs.json" "$VOL/witness-logs.json"
cp -p "$D/docker-compose.yml" docker-compose.yml
printf '\n# 2026-12-06: HISTOR witness co-signs the logs listed here (Canari)\nHISTOR_WITNESS_LOGS=/data/witness-logs.json\n' >> .env
log "start"
if ! up; then log "ENABLE-FAILED"; docker logs --tail 15 histor-histor-1 2>&1 | cut -c1-200 >> "$D/enable.log"; restore; up && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
sleep 15
ok=1
for p in / /health /api/v1/stats /checkpoint /api/v1/log/checkpoint/cosigned /api/v1/issuer "/v0.1/servers?limit=1" "/api/v1/check?endpoint=https://homouniversalis.ai/mcp" /declared /weekly; do
  c=$(curl -s -o /dev/null -w "%{http_code}" --max-time 60 --resolve histor.modelmarket.dev:443:127.0.0.1 "https://histor.modelmarket.dev$p")
  log "route $p $c"; [ "$c" = 200 ] || ok=0
done
k=$(curl -s --max-time 30 --resolve histor.modelmarket.dev:443:127.0.0.1 https://histor.modelmarket.dev/api/v1/issuer | python3 -c 'import sys,json; print(json.load(sys.stdin)["witness"]["knownLogs"])')
log "witness knows $k"; case "$k" in *"$ORIGIN"*) ;; *) ok=0 ;; esac
m=$(docker exec histor-histor-1 sh -c 'stat -c "%s %a %u" /data/checkpoint-mldsa44.key' 2>&1)
log "ML-DSA key file (bytes mode owner) $m"; [ "$m" = "32 600 65532" ] || ok=0
if [ "$ok" != 1 ]; then log "CHECKS-FAILED"; restore; up && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
log "ENABLE-OK"
systemctl start histor-peer-log-witness@canari.service || true
w=$(python3 -c 'import json; r=json.load(open("/var/lib/histor-peer-logs/canari/report.json")); print(r.get("ok"), (r.get("histor_witness") or {}).get("status"))')
log "first hand-off: audit ok, witness status = $w"
[ -s /var/lib/histor-peer-logs/canari/checkpoint-cosigned.txt ] && log "COSIGNED" || log "NOT-COSIGNED (see report.json)"
