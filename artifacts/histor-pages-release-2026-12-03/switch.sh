#!/usr/bin/env bash
# Production HISTOR onto histor-histor:pages-release-20261203 = the running image (ab98c76e) plus bleach and the whole
# histor package and landing folder of aicom main (see Dockerfile). No migration, no setting. Finished weeks are
# counted once and kept in meta under weekly.numbers/1:<week>; an older image ignores those keys.
# Rollback: ./switch.sh rollback — back on ab98c76e.
set -euo pipefail
D=/root/histor-pages-release-20261203
OLD=sha256:ab98c76ee3c58ac10ab95df640eabb70f0f04fe716fac91c7ff728670e5ce871
# Files that may differ between production and main before this switch: the seven that were behind, and today's work.
EXPECTED="histor/__init__.py histor/__main__.py histor/app.py histor/declare_cli.py histor/digest_xcheck.py histor/peers.py histor/watch_paid.py histor/pages.py histor/store.py docs/landing/index.html docs/landing/assets/desk.js"
C="docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml"
EXTRA_SKIP="${EXTRA_SKIP:-}"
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
(cd "$D" && sha256sum -c overlay.sha256 >/dev/null) || { log "overlay files differ from overlay.sha256"; exit 1; }
# What differs between the running container and the overlay must be within the expected list.
docker exec histor-histor-1 sh -c 'cd /app && find histor -maxdepth 1 -name "*.py" -type f | sort | xargs sha256sum; find docs/landing -type f | sort | xargs sha256sum' | sed 's#  #  overlay/#' | sort -k2 > "$D/running.sha256"
differing="$(join -1 2 -2 2 -a 2 -e missing -o 0,1.1,2.1 <(sort -k2 "$D/running.sha256") <(sort -k2 "$D/overlay.sha256") | awk '$2 != $3 {sub("^overlay/", "", $1); print $1}' | sort)"
echo "$differing" > "$D/differing.txt"
unexpected="$(for f in $differing; do case " $EXPECTED " in *" $f "*) ;; *) echo "$f";; esac; done)"
[ -z "$unexpected" ] || { log "files differ from production that were not expected to: $(echo $unexpected)"; exit 1; }
only_prod="$(join -1 2 -2 2 -v 1 <(sort -k2 "$D/running.sha256") <(sort -k2 "$D/overlay.sha256") | awk '{print $1}')"
[ -z "$only_prod" ] || { log "production has files the overlay does not: $(echo $only_prod)"; exit 1; }
log "files that change: $(echo $differing)"
if [ ! -f "$D/new-image-id" ]; then
  docker tag "$OLD" histor-histor:pre-pages-release-20261203
  docker build --pull=false -q --build-arg BASE=histor-histor:pre-pages-release-20261203 -t histor-histor:pages-release-20261203 "$D" > "$D/build.log" 2>&1 \
    || { log "build failed (build.log)"; tail -5 "$D/build.log"; exit 1; }
  docker image inspect -f '{{.Id}}' histor-histor:pages-release-20261203 > "$D/new-image-id"
fi
NEW=$(cat "$D/new-image-id")
# Test modules that read files the serving image does not carry (sandbox/ observers, scripts/, sibling packages of
# the monorepo). They pass in the repository; here they cannot be collected.
# sandbox/, scripts/: test_badge_json, test_change_kinds, test_journey, test_launch_profiles, test_observer, test_sink,
# test_xcheck_digests. test-vectors/: test_spec_vectors. examples/: test_upgrade_i18n. deploy/: test_peers,
# test_landing_csp and two tests of test_dataset_schema. The stdio test of test_upgrade_end_to_end has a 20 s deadline
# and fails under load with the old code as with the new (2 of 4 runs each on 2026-12-03).
SKIP="-o addopts= --ignore tests/test_badge_json.py --ignore tests/test_change_kinds.py --ignore tests/test_journey.py --ignore tests/test_launch_profiles.py --ignore tests/test_observer.py --ignore tests/test_sink.py --ignore tests/test_xcheck_digests.py --ignore tests/test_spec_vectors.py --ignore tests/test_upgrade_i18n.py --ignore tests/test_peers.py --ignore tests/test_landing_csp.py --deselect tests/test_dataset_schema.py::test_uploader_repairs_old_cards_without_changing_raw_or_snapshot_tags --deselect tests/test_upgrade_end_to_end.py::test_toolcost_client_and_histor_server_interoperate_modern_without_initialize $EXTRA_SKIP"
if [ ! -f "$D/tests.ok" ]; then
  # Mounted as /app/tests, so that a test looking for docs/ or scanner/ beside it finds the image's own.
  docker run --rm -u 0 --cpus 2 --memory 2g -v "$D/tests:/app/tests:ro" -w /app -e PYTHONPATH=/app --entrypoint sh "$NEW" -c \
    'pip install -q pytest pytest-asyncio >/dev/null 2>&1; python -m pytest -q -p no:cacheprovider -p no:warnings tests '"$SKIP" > "$D/tests.log" 2>&1 \
    || { log "tests failed in the new image (tests.log); not switching"; grep -E "^(FAILED|ERROR)" "$D/tests.log" | head -8; tail -2 "$D/tests.log"; exit 1; }
  touch "$D/tests.ok"
fi
log "tests: $(tail -1 "$D/tests.log")"
[ "${1:-}" = build ] && exit 0
[ "$(echo "SELECT count(*) FROM runs WHERE kind='crawl' AND finished_at IS NULL;" | sql)" = 0 ] || { log "a crawl is running; not switching"; exit 1; }
! systemctl is-active -q histor-witness-push.service || { log "a witness push is running; not switching"; exit 1; }
! systemctl is-active -q histor-peers.service || { log "the peer checks are running; not switching"; exit 1; }
log "start"
if ! up "$NEW"; then log "SWITCH-FAILED"; docker logs --tail 15 histor-histor-1 2>&1 | cut -c1-200 >> "$D/switch.log"; up "$OLD" && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
sleep 15
ok=1
for p in / /health /api/v1/stats "/api/v1/changes?limit=2" /feed.xml /checkpoint /api/v1/log/checkpoint/cosigned /api/v1/issuer /api/v1/servers/d38ffb966992bc45 /s/d38ffb966992bc45 /sitemap.xml /sitemap-site.xml /sitemap-publishers.xml /robots.txt "/v0.1/servers?limit=1" "/api/v1/check?endpoint=https://homouniversalis.ai/mcp" "/api/v1/security-events?limit=2" /watch /check /servers /declared /api/v1/declared /p/ai.homouniversalis /weekly/2026-W48 /api/v1/weekly/2026-W48 /weekly /weekly/feed.xml /assets/desk.js; do
  c=$(curl -s -o /dev/null -w "%{http_code} %{time_total}s" --max-time 90 --resolve histor.modelmarket.dev:443:127.0.0.1 "https://histor.modelmarket.dev$p")
  log "route $p $c"; [ "${c%% *}" = 200 ] || ok=0
done
for p in /p/nobody.at.all /weekly/2026-W38; do
  c=$(curl -s -o /dev/null -w "%{http_code}" --max-time 30 --resolve histor.modelmarket.dev:443:127.0.0.1 "https://histor.modelmarket.dev$p")
  log "route $p $c (404 expected)"; [ "$c" = 404 ] || ok=0
done
ans=$(curl -s --max-time 30 --resolve histor.modelmarket.dev:443:127.0.0.1 "https://histor.modelmarket.dev/api/v1/check?endpoint=https://homouniversalis.ai/mcp")
echo "$ans" | python3 -c 'import json,sys; d=json.load(sys.stdin); t=d.get("target") or {}; print("target.toolCount=%s signature=%s" % (t.get("toolCount"), bool(d.get("signature")))); sys.exit(0 if t.get("toolCount") is not None and d.get("signature") else 1)' > "$D/check-answer.txt" 2>&1 || ok=0
log "check answer: $(cat "$D/check-answer.txt")"
docker exec histor-histor-1 python -c 'import bleach, histor; from histor import crawler as c, revision_monitor as m, pages; assert c.SYNC_TARGETS_BATCH == 500 and callable(m.inspect_index); print("histor", histor.__version__, "bleach", bleach.__version__)' > "$D/app-check.txt" 2>&1 || ok=0
log "running app: $(cat "$D/app-check.txt")"
k=$(docker exec histor-histor-1 sh -c 'stat -c "%s %a %u" /data/checkpoint-mldsa44.key' 2>&1)
log "ML-DSA key file (bytes mode owner) $k"; [ "$k" = "32 600 65532" ] || ok=0
if [ "$ok" = 1 ]; then
  cp -p "$D"/overlay/histor/*.py /opt/histor/histor/
  mkdir -p /opt/histor/docs && cp -pR "$D"/overlay/docs/landing /opt/histor/docs/ 2>/dev/null || log "note: /opt/histor/docs/landing not synced"
  log "SWITCH-OK latest=$NEW; /opt/histor synced"
else log "CHECKS-FAILED"; up "$OLD" && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1; fi
