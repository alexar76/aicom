#!/usr/bin/env bash
# Production HISTOR onto histor-histor:label-extras-20261204 = the running image (b08463a1, steady-search-20261203)
# plus labels.py, crawler.py, dataset.py: MTL/1.3, labels carry the extras digest (toolSet.extras) and an annotation
# that moves alone gets a continuity label at that read. No migration, no setting. Rollback: ./switch.sh rollback.
# After SWITCH-OK: rebind MOMUS (scripts/ops/histor-momus/rebind.sh).
set -euo pipefail
D=/root/histor-label-extras-20261204
OLD=sha256:b08463a140ad1455e69a9ad78a906795e8574386f514b084de290d3edbb2303c
PRE="labels.py e7a6257627be6d04fa20f6c18a9684172bef3bc0fe3e9fac8d722ff23c452819
crawler.py 49549dffff1fa24241c8b74b6715441dd47a9649a3131630a1e835d28b3fde38
dataset.py 27d920052d2b24addeb2a29ef6ac1809539f41bf78ad0c873821535d3e592006"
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
while read -r f h; do
  [ "$(docker exec histor-histor-1 sha256sum /app/histor/$f | cut -c1-64)" = "$h" ] \
    || { log "$f in production is not the one the change was made from; not switching"; exit 1; }
done <<< "$PRE"
(cd "$D" && sha256sum -c overlay.sha256 >/dev/null) || { log "overlay files differ from overlay.sha256"; exit 1; }
if [ ! -f "$D/new-image-id" ]; then
  docker tag "$OLD" histor-histor:pre-label-extras-20261204
  docker build --pull=false --network=none -q --build-arg BASE=histor-histor:pre-label-extras-20261204 -t histor-histor:label-extras-20261204 "$D" > "$D/build.log" 2>&1
  docker image inspect -f '{{.Id}}' histor-histor:label-extras-20261204 > "$D/new-image-id"
fi
NEW=$(cat "$D/new-image-id")
docker run --rm -u 0 -v "$D/tests:/app/tests:ro" -w /app -e PYTHONPATH=/app --entrypoint sh "$NEW" -c \
  'pip install -q pytest >/dev/null 2>&1; python -m pytest -o addopts= -q -p no:cacheprovider -p no:warnings tests' > "$D/tests.log" 2>&1 \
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
v=$(docker exec histor-histor-1 python -c "from histor.labels import PROFILE_REVISION, DIGEST_RULES_REVISION; print(PROFILE_REVISION, DIGEST_RULES_REVISION)")
log "running code: profile $v"; [ "$v" = "1.3.0 1.2.0" ] || ok=0
for p in /declared /api/v1/declared /p/dev.modelmarket /weekly; do
  c=$(curl -s -o /dev/null -w "%{http_code}" --max-time 60 --resolve histor.modelmarket.dev:443:127.0.0.1 "https://histor.modelmarket.dev$p")
  log "route $p $c"; [ "$c" = 200 ] || ok=0
done
k=$(docker exec histor-histor-1 sh -c 'stat -c "%s %a %u" /data/checkpoint-mldsa44.key' 2>&1)
log "ML-DSA key file (bytes mode owner) $k"; [ "$k" = "32 600 65532" ] || ok=0
if [ "$ok" = 1 ]; then cp -p "$D"/overlay/histor/*.py /opt/histor/histor/; log "SWITCH-OK latest=$NEW; /opt/histor/histor synced"; else log "CHECKS-FAILED"; up "$OLD" && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
