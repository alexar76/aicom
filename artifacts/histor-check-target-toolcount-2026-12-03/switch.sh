#!/usr/bin/env bash
# Production HISTOR onto histor-histor:check-target-toolcount-20261203 = the running image (12301d60,
# registry-after-sync-20261203) plus check.py: the /check answer gives target.toolCount, the number already in
# observed.toolCount. minia2a.uk's "MCP tool check" page reads it from target and showed no tool count.
# No migration, no setting. Rollback: ./switch.sh rollback — back on 12301d60.
set -euo pipefail
D=/root/histor-check-target-toolcount-20261203
OLD=sha256:12301d60022a460020c32959e50e2bb4a569b8a2e97b254de43c2fe8002f1f84
PRE_CHECK=c199b7e8364c5ce0154e2eef9b953c3c5e0f6ba17a26d6e1d365dc76800fdbee
C="docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml"
cd /opt/histor
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/switch.log"; }
sql() { docker exec -i histor-histor-postgres-1 sh -c 'psql -U ${POSTGRES_USER:-histor} -d ${POSTGRES_DB:-histor} -At'; }
up() {
  docker tag "$1" histor-histor:latest
  $C up -d --no-deps --no-build histor >> "$D/switch.log" 2>&1
  for i in $(seq 1 60); do
    s="$(docker inspect -f '{{.State.Health.Status}}' histor-histor-1)"; [ "$s" = healthy ] && break; sleep 5
  done
  log "health=$s image=$(docker inspect -f '{{.Image}}' histor-histor-1)"
  [ "$s" = healthy ] && [ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$1" ]
}
if [ "${1:-}" = rollback ]; then up "$OLD" && log "ROLLED-BACK"; exit; fi
[ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$OLD" ] || { log "production does not run $OLD; not switching"; exit 1; }
[ "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$OLD" ] || { log "latest is not $OLD; not switching"; exit 1; }
[ "$(docker exec histor-histor-1 sha256sum /app/histor/check.py | cut -c1-64)" = "$PRE_CHECK" ] \
  || { log "check.py in production is not the one the change was made from; not switching"; exit 1; }
(cd "$D" && sha256sum -c overlay.sha256 >/dev/null) || { log "overlay files differ from overlay.sha256"; exit 1; }
if [ ! -f "$D/new-image-id" ]; then
  docker tag "$OLD" histor-histor:pre-check-target-toolcount-20261203
  docker build --pull=false --network=none -q --build-arg BASE=histor-histor:pre-check-target-toolcount-20261203 -t histor-histor:check-target-toolcount-20261203 "$D" > "$D/build.log" 2>&1
  docker image inspect -f '{{.Id}}' histor-histor:check-target-toolcount-20261203 > "$D/new-image-id"
fi
NEW=$(cat "$D/new-image-id")
docker run --rm -u 0 -v "$D/tests:/w/tests:ro" -w /w -e PYTHONPATH=/app:/w --entrypoint sh "$NEW" -c \
  'pip install -q pytest >/dev/null 2>&1; python -m pytest -q -p no:cacheprovider -p no:warnings tests -k check' > "$D/tests.log" 2>&1 \
  || { log "tests failed in the new image (tests.log); not switching"; tail -8 "$D/tests.log"; exit 1; }
log "tests: $(tail -1 "$D/tests.log")"
[ "${1:-}" = build ] && exit 0
[ "$(echo "SELECT count(*) FROM runs WHERE kind='crawl' AND finished_at IS NULL;" | sql)" = 0 ] || { log "a crawl is running; not switching"; exit 1; }
! systemctl is-active -q histor-witness-push.service || { log "a witness push is running; not switching"; exit 1; }
! systemctl is-active -q histor-peers.service || { log "the peer checks are running; not switching"; exit 1; }
log "start"
if ! up "$NEW"; then log "SWITCH-FAILED"; docker logs --tail 15 histor-histor-1 2>&1 | cut -c1-200 >> "$D/switch.log"; up "$OLD" && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
sleep 15
ok=1
for p in / /health /api/v1/stats "/api/v1/changes?limit=2" /feed.xml /checkpoint /api/v1/log/checkpoint/cosigned /api/v1/issuer /api/v1/servers/d38ffb966992bc45 /s/d38ffb966992bc45 /sitemap.xml /robots.txt "/v0.1/servers?limit=1" "/api/v1/check?endpoint=https://homouniversalis.ai/mcp" "/api/v1/security-events?limit=2"; do
  c=$(curl -s -o /dev/null -w "%{http_code}" --max-time 30 --resolve histor.modelmarket.dev:443:127.0.0.1 "https://histor.modelmarket.dev$p")
  log "route $p $c"; [ "$c" = 200 ] || ok=0
done
ans=$(curl -s --max-time 30 --resolve histor.modelmarket.dev:443:127.0.0.1 "https://histor.modelmarket.dev/api/v1/check?endpoint=https://homouniversalis.ai/mcp")
echo "$ans" | python3 -c 'import json,sys; d=json.load(sys.stdin); t=d.get("target") or {}; o=d.get("observed") or {}; print("target.toolCount=%s observed.toolCount=%s signature=%s" % (t.get("toolCount"), o.get("toolCount"), bool(d.get("signature")))); sys.exit(0 if t.get("toolCount") is not None and t.get("toolCount") == o.get("toolCount") and d.get("signature") else 1)' \
  > "$D/check-answer.txt" 2>&1 || ok=0
log "check answer: $(cat "$D/check-answer.txt")"
k=$(docker exec histor-histor-1 sh -c 'stat -c "%s %a %u" /data/checkpoint-mldsa44.key' 2>&1)
log "ML-DSA key file (bytes mode owner) $k"; [ "$k" = "32 600 65532" ] || ok=0
if [ "$ok" = 1 ]; then cp -p "$D"/overlay/histor/*.py /opt/histor/histor/; log "SWITCH-OK latest=$NEW; /opt/histor/histor synced"; else log "CHECKS-FAILED"; up "$OLD" && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
