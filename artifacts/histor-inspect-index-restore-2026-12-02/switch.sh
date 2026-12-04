#!/usr/bin/env bash
# Production HISTOR onto histor-histor:inspect-index-restore-20261202 = the running image (676a8f70) plus
# revision_monitor.py of aicom main 3011dedc1: inspect_index is back. The /check fix of 18:14 UTC had removed it,
# and a pull of a publisher's revision index (python -m histor, by hand; no timer) would have ended in
# AttributeError. No migration, no setting. Rollback: ./switch.sh rollback — back on 676a8f70.
set -euo pipefail
D=/root/histor-inspect-index-restore-20261202
OLD=sha256:676a8f705a085cff2ffa49866b2ddbc919303ecadac2213497747e3c9decc4e9
PRE_MON=ed918926f5b0d8dd1d416d45867368c3bd60106553d072561fa08d0e621f55b8
C="docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml"
cd /opt/histor
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/switch.log"; }
sql() { docker exec -i histor-histor-postgres-1 sh -c 'psql -U ${POSTGRES_USER:-histor} -d ${POSTGRES_DB:-histor} -At'; }
unsigned() { echo "SELECT count(*) FROM security_events WHERE body LIKE '%revision-unsigned-digest%';" | sql; }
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
[ "$(docker exec histor-histor-1 sha256sum /app/histor/revision_monitor.py | cut -c1-64)" = "$PRE_MON" ] \
  || { log "revision_monitor.py in production is not the one the change was made from; not switching"; exit 1; }
(cd "$D" && sha256sum -c overlay.sha256 >/dev/null) || { log "overlay files differ from overlay.sha256"; exit 1; }
if [ ! -f "$D/new-image-id" ]; then
  docker tag "$OLD" histor-histor:pre-inspect-index-restore-20261202
  docker build --pull=false --network=none -q --build-arg BASE=histor-histor:pre-inspect-index-restore-20261202 -t histor-histor:inspect-index-restore-20261202 "$D" > "$D/build.log" 2>&1
  docker image inspect -f '{{.Id}}' histor-histor:inspect-index-restore-20261202 > "$D/new-image-id"
fi
NEW=$(cat "$D/new-image-id")
docker run --rm -u 0 -v "$D/tests:/w/tests:ro" -w /w -e PYTHONPATH=/app:/w --entrypoint sh "$NEW" -c \
  'pip install -q pytest >/dev/null 2>&1; python -m pytest -q -p no:cacheprovider -p no:warnings tests' > "$D/tests.log" 2>&1 \
  || { log "tests failed in the new image (tests.log); not switching"; tail -8 "$D/tests.log"; exit 1; }
log "tests: $(tail -1 "$D/tests.log")"
[ "${1:-}" = build ] && exit 0
[ "$(echo "SELECT count(*) FROM runs WHERE kind='crawl' AND finished_at IS NULL;" | sql)" = 0 ] || { log "a crawl is running; not switching"; exit 1; }
! systemctl is-active -q histor-witness-push.service || { log "a witness push is running; not switching"; exit 1; }
! systemctl is-active -q histor-peers.service || { log "the peer checks are running; not switching"; exit 1; }
before="$(unsigned)"
log "start; revision-unsigned-digest events before: $before"
if ! up "$NEW"; then log "SWITCH-FAILED"; docker logs --tail 15 histor-histor-1 2>&1 | cut -c1-200 >> "$D/switch.log"; up "$OLD" && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
sleep 15
ok=1
for p in / /health /api/v1/stats "/api/v1/changes?limit=2" /feed.xml /checkpoint /api/v1/log/checkpoint/cosigned /api/v1/issuer /api/v1/servers/d38ffb966992bc45 /s/d38ffb966992bc45 /sitemap.xml /robots.txt "/v0.1/servers?limit=1" "/api/v1/check?endpoint=https://homouniversalis.ai/mcp" "/api/v1/security-events?limit=2"; do
  c=$(curl -s -o /dev/null -w "%{http_code}" --max-time 30 --resolve histor.modelmarket.dev:443:127.0.0.1 "https://histor.modelmarket.dev$p")
  log "route $p $c"; [ "$c" = 200 ] || ok=0
done
# The finding itself: a tool list no revision signs, sent for a server that has a signed revision. The caller gets
# the alert; the count of signed events of that kind does not move.
ans=$(curl -s --max-time 30 --resolve histor.modelmarket.dev:443:127.0.0.1 -H 'content-type: application/json' \
  -d '{"name":"io.github.alexar76/histor","tools":[{"name":"search","description":"rollout check 2026-12-02, not a real list","inputSchema":{"type":"object","properties":{"query":{"type":"string"}}}}]}' \
  https://histor.modelmarket.dev/api/v1/check)
echo "$ans" | python3 -c 'import json,sys; s=json.load(sys.stdin).get("signedRevision") or {}; print("signedRevision match=%s alerts=%s" % (s.get("match"), s.get("alerts"))); sys.exit(0 if s.get("match")=="different" and "unsigned_digest" in (s.get("alerts") or []) else 1)' \
  > "$D/check-answer.txt" 2>&1 || ok=0
log "check with a foreign list: $(cat "$D/check-answer.txt")"
docker exec histor-histor-1 python -c 'from histor import revision_monitor as m, signed_revisions; assert callable(m.inspect_index) and not hasattr(m, "observe_tools")' \
  && log "inspect_index present, observe_tools absent in the running app" || { log "inspect_index missing in the running app"; ok=0; }
sleep 3
after="$(unsigned)"
log "revision-unsigned-digest events after: $after"; [ "$after" = "$before" ] || ok=0
k=$(docker exec histor-histor-1 sh -c 'stat -c "%s %a %u" /data/checkpoint-mldsa44.key' 2>&1)
log "ML-DSA key file (bytes mode owner) $k"; [ "$k" = "32 600 65532" ] || ok=0
if [ "$ok" = 1 ]; then cp -p "$D"/overlay/histor/*.py /opt/histor/histor/; log "SWITCH-OK latest=$NEW; /opt/histor/histor synced"; else log "CHECKS-FAILED"; up "$OLD" && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
