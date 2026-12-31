#!/usr/bin/env bash
# HISTOR log v2 to 0.14.21: a server's history reads across the 2026-12-20 switch (firstPinned, unchangedSince and
# changes include the frozen original's record of the server, imported once from its signed final snapshot), and the
# peers cross-check judges reads from before the switch against the original's timeline. Built on 0.14.20
# (histor-log-v2:01420-20261222, another session's roll of 04:02 UTC, unchanged). Run on histor-new from the kit dir.
#   ./v2.sh build | switch | import | xcheck | rollback | rollback-xcheck
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd /opt/histor-log-v2
old_tag=histor-log-v2:01420-20261222; old=sha256:e921e40429f45137a4530db9c50a34a1128588949079d7c7b4440b74a40b4204
new_tag=histor-log-v2:01421-20261222; c=histor-log-v2-log-1
files="histor/__init__.py histor/app.py histor/check.py histor/digest_xcheck.py histor/lineage.py histor/migrations.py histor/store.py histor/subregistry.py pyproject.toml"
newfiles="$files histor/lineage_view.py"
snapshot=/var/lib/histor-datasets/2026-12-20
log_did=did:key:z6Mkw1CVxsPj9utYp7VXWEbuuGM9Ev47itwKu1UfKd5ByxR9
xcheck_module=/opt/histor/histor/digest_xcheck.py
compose=(docker compose -p histor-log-v2 -f compose.yml)
case "${1:-}" in
build)
  test "$(docker inspect -f '{{.Image}}' $c)" = "$old" || { echo "v2 does not run $old"; exit 1; }
  docker exec $c sh -c "cd /app && sha256sum $files" | sort -k2 | diff -u "$D/live.sha" -
  (cd "$D/payload" && sha256sum -c --quiet "$D/new.sha")
  docker build --pull=false --network=none -q -t "$new_tag" -f - "$D/payload" <<DOCKERFILE >/dev/null
FROM $old_tag
COPY histor/__init__.py histor/app.py histor/check.py histor/digest_xcheck.py histor/lineage.py histor/lineage_view.py histor/migrations.py histor/store.py histor/subregistry.py /app/histor/
COPY pyproject.toml /app/pyproject.toml
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.21"; from histor.app import create_app; from histor import lineage_view, check, subregistry; from histor.lineage import import_predecessor_servers; from histor.migrations import MIGRATIONS; assert MIGRATIONS[-1][0] == 28'
DOCKERFILE
  docker run --rm --network none --entrypoint sh "$new_tag" -c "cd /app && sha256sum $newfiles" | sort -k2 | diff -u "$D/new.sha" -
  docker image inspect -f '{{.Id}}' "$new_tag" | tee "$D/image-id.v2" ;;
switch|rollback)
  if [ "$1" = switch ]; then want="$new_tag"; back="$old_tag"; else want="$old_tag"; back="$new_tag"; fi
  # Not during a crawl, a witness push or a backup of v2.
  active="$(docker exec histor-log-v2-db-1 sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT kind FROM runs WHERE finished_at IS NULL AND kind <> '"'"'remote'"'"'"' 2>/dev/null || true)"
  if [ -n "$active" ] || systemctl is-active -q histor-log-v2-witness-push.service histor-log-v2-backup.service; then
    echo "v2 busy (unfinished runs: ${active:-none}); retry when idle"; exit 75
  fi
  next="$(date -d "$(systemctl show histor-log-v2-witness-push.timer -p NextElapseUSecRealtime --value)" +%s 2>/dev/null || echo 0)"
  if [ "$next" -gt 0 ] && [ $((next - $(date +%s))) -lt 180 ]; then echo "witness push due within three minutes; retry after it"; exit 75; fi
  before="$(curl -s localhost:9491/log/v2/checkpoint)"
  cp -p .env "$D/env.before-$1"
  sed -i "s|^HISTOR_IMAGE=.*|HISTOR_IMAGE=$want|" .env
  "${compose[@]}" up -d --no-deps --no-build --pull never log
  for i in $(seq 1 90); do [ "$(docker inspect -f '{{.State.Health.Status}}' $c)" = healthy ] && break; sleep 2; done
  v="$(curl -s localhost:9491/health | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d["version"], d["tree_size"], d["store"])')"
  after="$(curl -s localhost:9491/log/v2/checkpoint)"
  echo "health: $v"
  bsize="$(printf '%s\n' "$before" | sed -n 2p)"; asize="$(printf '%s\n' "$after" | sed -n 2p)"
  if [ "$(docker inspect -f '{{.State.Health.Status}}' $c)" = healthy ] && [ -n "$asize" ] && [ "$asize" -ge "$bsize" ]; then
    echo "OK $1: $(docker inspect -f '{{.Config.Image}} {{.Image}}' $c); checkpoint $bsize -> $asize"
  else
    echo "FAILED $1; restoring $back"; cp -p "$D/env.before-$1" .env; "${compose[@]}" up -d --no-deps --no-build --pull never log; exit 1
  fi ;;
import)
  # The original's signed final snapshot of 2026-12-20; the command checks the manifest's signature, that it names
  # v2 as successor, and the digest of servers.jsonl.gz, and refuses a second import.
  test "$(docker inspect -f '{{.Config.Image}}' $c)" = "$new_tag" || { echo "v2 is not on $new_tag"; exit 1; }
  # The data bind (/srv/histor-log-v2/data = /data); the container's /tmp is a tmpfs docker cp cannot reach.
  # A folder this step creates and removes again.
  tmp=/srv/histor-log-v2/data/predecessor-20261220
  [ ! -e "$tmp" ] || { echo "$tmp exists; look at it first"; exit 1; }
  install -d -m 755 "$tmp"
  install -m 644 "$snapshot/manifest.json" "$snapshot/servers.jsonl.gz" "$tmp/"
  rc=0
  docker exec -w /app $c python -m histor lineage import-predecessor-servers --snapshot /data/predecessor-20261220 \
    --log-did "$log_did" ${DRY_RUN:+--dry-run} | tee "$D/import${DRY_RUN:+-dry}.json" || rc=$?
  rm -f "$tmp/manifest.json" "$tmp/servers.jsonl.gz"; rmdir "$tmp"
  exit $rc ;;
xcheck)
  # histor-peers loads the cross-check from the host (HISTOR_PEERS_DIGEST_MODULE): the next run uses the new module.
  cp -p "$xcheck_module" "$D/digest_xcheck.py.before"
  install -m 644 "$D/payload/histor/digest_xcheck.py" "$xcheck_module"
  sha256sum "$xcheck_module" ;;
rollback-xcheck)
  install -m 644 "$D/digest_xcheck.py.before" "$xcheck_module"; sha256sum "$xcheck_module" ;;
*) echo "usage: v2.sh build|switch|import|xcheck|rollback|rollback-xcheck"; exit 2 ;;
esac
