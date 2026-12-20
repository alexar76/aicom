#!/usr/bin/env bash
# Switch day: log v2 takes over histor.modelmarket.dev from the original log. Run on histor-new from the kit directory
# (/root/histor-v2-takeover-20261220), one step at a time, in this order; each step checks its result and stops on
# anything unexpected. README.md beside this file says why each step is there.
#
#   ./switch.sh preflight     everything in place; changes nothing
#   ./switch.sh freeze        original log: no crawl, no remote polling; waits until its tree stops growing
#   ./switch.sh successor     original log's last leaf (dry run first). IRREVERSIBLE: the log appends nothing after it
#   ./switch.sh final         waits until the witnesses cosigned the original log's final head (>= 3 of them)
#   ./switch.sh predecessor   v2's leaf naming the original log's final, cosigned head (dry run first)
#   ./switch.sh takeover      v2 on 0.14.17 with crawl, remote polling, sandboxes; no witness; predecessor links
#   ./switch.sh nginx         histor.modelmarket.dev from v2; the original log under /log/; checks every route
#   ./switch.sh timers        dataset export, peers and the MOMUS runtime record follow v2
#   ./switch.sh status        what runs where
#
# `python -m histor`, not the `histor` script: the script imports the wheel in /opt/venv (an older __main__ without
# `lineage`); the overlay files under /app/histor are what `python -m` (and the server) load. Found 2026-12-20.
set -euo pipefail
K="$(cd "$(dirname "$0")" && pwd)"
OLD=histor-histor-1; V2=histor-log-v2-log-1
OLD_API=http://127.0.0.1:9490; V2_API=http://127.0.0.1:9491
OLD_ORIGIN=histor.modelmarket.dev/log; V2_ORIGIN=logs.modelmarket.dev/log/v2
V2_IMAGE_TAG=histor-histor:01417-20261220          # built by ./v2-image.sh build-01417
STAGE=/opt/histor-log-v2/switch-20261220
LOG="$K/switch.log"
say() { echo "[$(date -u +%FT%TZ)] $*" | tee -a "$LOG"; }
die() { say "STOP: $*"; exit 1; }
health() { curl -sf --max-time 10 "$1/health"; }
field() { python3 -c "import sys,json; print(json.load(sys.stdin)$1)"; }
size_of() { health "$1" | field '["tree_size"]'; }

preflight() {
  for c in $OLD $V2 histor-histor-postgres-1 histor-log-v2-db-1; do
    [ "$(docker inspect -f '{{.State.Health.Status}}' $c 2>/dev/null || echo none)" = healthy ] || die "$c is not healthy"
  done
  [ "$(health $OLD_API | field '["crawl_running"]')" = False ] || die "the original log is crawling; start after its crawl"
  docker image inspect "$V2_IMAGE_TAG" > /dev/null 2>&1 || die "$V2_IMAGE_TAG is not built (./v2-image.sh build-01417)"
  [ "$(docker run --rm --network none --entrypoint python "$V2_IMAGE_TAG" -c 'import histor; print(histor.__version__)')" = 0.14.17 ] \
    || die "$V2_IMAGE_TAG is not HISTOR 0.14.17"
  for f in "$STAGE/compose.yml" "$STAGE/operator.env" "$K/nginx-histor.switch"; do [ -s "$f" ] || die "missing $f"; done
  docker compose -p histor-log-v2 -f "$STAGE/compose.yml" --env-file /opt/histor-log-v2/.env config -q || die "staged compose invalid"
  docker exec $OLD python -c 'import histor.lineage' || die "the original log has no histor.lineage"
  docker exec histor-histor-postgres-1 psql -U histor -d histor -At -c "select value from meta where key='lineage_successor'" | grep -q . \
    && die "the original log already has its successor leaf"
  df -h / | tail -1
  say "preflight OK: original $(size_of $OLD_API), v2 $(size_of $V2_API); nothing changed"
}

freeze() {
  cd /opt/histor
  cp -p .env "$K/old-env.before-freeze"
  for kv in HISTOR_CRAWL_INTERVAL_S=0 HISTOR_REMOTE_INTERVAL_S=0 HISTOR_CRAWL_ON_START=0; do
    k=${kv%%=*}
    if grep -q "^$k=" .env; then sed -i "s|^$k=.*|$kv|" .env; else echo "$kv" >> .env; fi
  done
  docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml up -d --no-deps --no-build --pull never histor
  for i in $(seq 1 90); do [ "$(docker inspect -f '{{.State.Health.Status}}' $OLD)" = healthy ] && break; sleep 2; done
  [ "$(docker inspect -f '{{.State.Health.Status}}' $OLD)" = healthy ] || die "the original log did not come back healthy"
  # Remote polling and a crawl may still be draining: the size must hold for five minutes.
  last=$(size_of $OLD_API); still=0
  while [ $still -lt 10 ]; do sleep 30; now=$(size_of $OLD_API); if [ "$now" = "$last" ]; then still=$((still+1)); else still=0; last=$now; fi; done
  say "freeze OK: the original log holds at $last; rollback: cp $K/old-env.before-freeze /opt/histor/.env and recreate"
}

successor() {
  curl -sf "$V2_API/api/v1/log/checkpoint/cosigned" > "$K/v2-checkpoint.note" || die "no cosigned v2 checkpoint"
  head -1 "$K/v2-checkpoint.note" | grep -qx "$V2_ORIGIN" || die "the v2 checkpoint is not $V2_ORIGIN"
  vkey=$(curl -sf "$V2_API/api/v1/issuer" | field '["checkpoint"]["vkey"]')
  [ "$vkey" = "logs.modelmarket.dev/log/v2+029c1018+AX82UMMn49ALancRfpcUuCmmwbQqNkw4QgrjY6PgutHE" ] || die "v2 vkey is not the listed one: $vkey"
  docker exec -i $OLD python -m histor lineage successor --checkpoint - --log-vkey "$vkey" --dry-run < "$K/v2-checkpoint.note" > "$K/successor.dry.json" \
    || die "dry run refused (see above)"
  say "successor dry run OK; writing the leaf"
  docker exec -i $OLD python -m histor lineage successor --checkpoint - --log-vkey "$vkey" < "$K/v2-checkpoint.note" | tee "$K/successor.json"
  final=$(field '["treeSize"]' < "$K/successor.json")
  say "successor leaf $(field '["leafIndex"]' < "$K/successor.json"); FINAL HEAD of the original log: $final"
}

final() {
  want=$(field '["treeSize"]' < "$K/successor.json")
  for i in $(seq 1 30); do   # the old witness push runs every 15 minutes
    curl -sf "$OLD_API/api/v1/log/checkpoint/cosigned" > "$K/final.note" || true
    have=$(sed -n 2p "$K/final.note"); lines=$(grep "^— " "$K/final.note" | grep -vc "^— $OLD_ORIGIN " || true)
    [ "$have" = "$want" ] && [ "$lines" -ge 3 ] && break
    say "cosigned head $have (want $want), $lines signature lines; waiting"; sleep 120
  done
  [ "$have" = "$want" ] || die "no cosigned final head after an hour"
  say "final OK: $want cosigned ($lines witness lines)"
}

predecessor() {
  head -2 "$K/final.note" | tr '\n' ' ' | grep -q "^$OLD_ORIGIN $(field '["treeSize"]' < "$K/successor.json") " || die "final.note is not the final head"
  old_vkey=$(curl -sf "$OLD_API/api/v1/issuer" | field '["checkpoint"]["vkey"]')
  [ "$old_vkey" = "histor.modelmarket.dev/log+ad3ca066+AfXpkWqXVW93sChXnhKsNzvGLTFAAredl1jLlEjbr4wU" ] || die "unexpected original vkey $old_vkey"
  # The Ed25519 cosignature/v1 keys of the witnesses the original log pushes to (/etc/histor/witnesses.json).
  python3 -c 'import json; print(json.dumps([w["vkey"] for w in json.load(open("/etc/histor/witnesses.json")) if not w.get("paused")]))' > "$K/predecessor-witnesses.json"
  say "witness keys for the predecessor leaf: $(python3 -c "import json;print(len(json.load(open('$K/predecessor-witnesses.json'))))")"
  docker exec -i $V2 sh -c 'cat > /tmp/witnesses.json' < "$K/predecessor-witnesses.json"
  docker exec -i $V2 python -m histor lineage predecessor --checkpoint - --log-vkey "$old_vkey" --witnesses /tmp/witnesses.json \
    --min-cosigners 3 --dry-run < "$K/final.note" > "$K/predecessor.dry.json" || die "dry run refused"
  docker exec -i $V2 python -m histor lineage predecessor --checkpoint - --log-vkey "$old_vkey" --witnesses /tmp/witnesses.json \
    --min-cosigners 3 < "$K/final.note" | tee "$K/predecessor.json"
  say "predecessor leaf $(field '["leafIndex"]' < "$K/predecessor.json") in v2"
}

takeover() {
  cd /opt/histor-log-v2
  cp -p compose.yml "$K/v2-compose.before-takeover"; cp -p operator.env "$K/v2-operator.env.before-takeover"; cp -p .env "$K/v2-env.before-takeover"
  before=$(curl -sf "$V2_API/log/v2/checkpoint" | sed -n 2p)
  install -m 600 "$STAGE/operator.env" operator.env
  install -m 644 "$STAGE/compose.yml" compose.yml
  sed -i "s|^HISTOR_IMAGE=.*|HISTOR_IMAGE=$V2_IMAGE_TAG|" .env
  docker compose -p histor-log-v2 -f compose.yml up -d --no-build --pull never
  for i in $(seq 1 90); do [ "$(docker inspect -f '{{.State.Health.Status}}' $V2)" = healthy ] && break; sleep 2; done
  [ "$(docker inspect -f '{{.State.Health.Status}}' $V2)" = healthy ] || die "v2 did not come back healthy; restore the three files from $K and recreate"
  after=$(curl -sf "$V2_API/log/v2/checkpoint" | sed -n 2p)
  [ "$after" -ge "$before" ] || die "v2 checkpoint went back: $before -> $after"
  issuer=$(curl -sf "$V2_API/api/v1/issuer")
  echo "$issuer" | field '["checkpoint"]["url"]' | grep -qx "https://logs.modelmarket.dev/log/v2/checkpoint" || die "v2 issuer names another checkpoint"
  [ "$(echo "$issuer" | field '["witness"]')" = None ] || die "v2 still runs a witness"
  say "takeover OK: v2 $(health $V2_API | field '["version"]'), checkpoint $before -> $after, crawl on start"
}

nginx_switch() {
  cp -p /etc/nginx/sites-available/histor.modelmarket.dev "$K/nginx-histor.before-switch"
  install -m 644 "$K/nginx-histor.switch" /etc/nginx/sites-available/histor.modelmarket.dev
  if ! docker exec nginx-pq nginx -t; then
    install -m 644 "$K/nginx-histor.before-switch" /etc/nginx/sites-available/histor.modelmarket.dev; die "nginx -t failed; restored"
  fi
  systemctl reload nginx
  sleep 2
  U=https://histor.modelmarket.dev
  old_label=$(docker exec histor-histor-postgres-1 psql -U histor -d histor -At -c "select id from labels where target_id is not null order by leaf_index desc limit 1")
  ok=1
  check() { code=$(curl -s -o /tmp/switch-body -w '%{http_code}' "$U$1"); body=$(head -c 120 /tmp/switch-body | tr '\n' ' ');
            if [ "$code" = 200 ] && grep -q -- "$2" /tmp/switch-body; then say "  ok  $1"; else say "  BAD $1 -> $code $body"; ok=0; fi; }
  check /health '"version":"0.14.17"'
  check /api/v1/issuer 'z6Mko1qr'
  check /log/checkpoint "^$OLD_ORIGIN"
  check /checkpoint "^$OLD_ORIGIN"
  check /log/api/v1/log/checkpoint/cosigned "^$OLD_ORIGIN"
  check /log/api/v1/issuer 'z6Mkw1CV'
  check "/api/v1/labels/$old_label" "$old_label"
  check /api/v1/receipts/sth 'receipts-sth'
  # HISTOR's witness answers from the original instance: a malformed add-checkpoint gets its 400 (v2 has no witness: 404).
  w=$(curl -s -o /dev/null -w '%{http_code}' -X POST --data x "$U/witness/v1/add-checkpoint")
  if [ "$w" = 400 ]; then say "  ok  /witness/v1/add-checkpoint (400 from the original instance)"; else say "  BAD /witness/v1/add-checkpoint -> $w"; ok=0; fi
  check /log/api/v1/servers/7c3248da987439aa '"7c3248da987439aa"'
  check /api/v1/log/checkpoint/cosigned "^$V2_ORIGIN"
  rm -f /tmp/switch-body
  [ $ok = 1 ] || die "a route answered wrong; to go back: install $K/nginx-histor.before-switch and reload"
  say "nginx OK"
}

timers() {
  for unit in histor-export-dataset histor-peers; do
    install -d "/etc/systemd/system/$unit.service.d"
    printf '[Service]\nEnvironment=HISTOR_APP_CONTAINER=%s\nEnvironment=HISTOR_DATA_VOLUME=/srv/histor-log-v2/data\nEnvironment=HISTOR_NETWORK=histor-log-v2_default\nEnvironment=HISTOR_LOCAL_API=%s\n' \
      "$V2" "$V2_API" > "/etc/systemd/system/$unit.service.d/log-v2.conf"
  done
  install -d /etc/systemd/system/histor-runtime-publish.service.d
  printf '[Service]\nEnvironment=HISTOR_RUNTIME_CONTAINER=%s\n' "$V2" > /etc/systemd/system/histor-runtime-publish.service.d/log-v2.conf
  systemctl daemon-reload
  systemctl start histor-runtime-publish.service
  grep -q "\"container\":\"$V2\"" /run/histor-runtime/live.json || die "the runtime record does not name $V2"
  say "timers OK: export, peers and the runtime record follow v2. On the Mac: MOMUS rebind with HISTOR_CONTAINER=$V2"
}

status() {
  for c in $OLD $V2; do echo "$c: $(docker inspect -f '{{.Config.Image}}' $c) $(curl -sf --max-time 5 "$( [ $c = $OLD ] && echo $OLD_API || echo $V2_API)/health")"; done
  cat /run/histor-runtime/live.json 2>/dev/null; echo
}

case "${1:-}" in
  preflight) preflight ;; freeze) freeze ;; successor) successor ;; final) final ;; predecessor) predecessor ;;
  takeover) takeover ;; nginx) nginx_switch ;; timers) timers ;; status) status ;;
  *) sed -n 2,16p "$0"; exit 2 ;;
esac
