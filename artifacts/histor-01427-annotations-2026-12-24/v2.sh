#!/usr/bin/env bash
# HISTOR log v2 to 0.14.27: the baseline carries a digest of each server's tool annotations.
# Built on 0.14.26 (01426-20261223).
#   ./v2.sh build | switch | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd /opt/histor-log-v2
old_tag=histor-log-v2:01426-20261223; old=sha256:47c30920434295699e2a911ea363f99ef97c4194c49bba83fc9a5b41c4480413
new_tag=histor-log-v2:01427-20261224; c=histor-log-v2-log-1
files="histor/__init__.py histor/baseline.py histor/extras.py pyproject.toml"
newfiles="$files"
compose=(docker compose -p histor-log-v2 -f compose.yml)
case "${1:-}" in
build)
  test "$(docker inspect -f '{{.Image}}' $c)" = "$old" || { echo "v2 does not run $old"; exit 1; }
  docker exec $c sh -c "cd /app && sha256sum $files" | sort -k2 | diff -u "$D/live.sha" -
  (cd "$D/payload" && sha256sum -c --quiet "$D/new.sha")
  docker build --pull=false --network=none -q -t "$new_tag" -f - "$D/payload" <<DOCKERFILE >/dev/null
FROM $old_tag
COPY histor/ /app/histor/
COPY pyproject.toml /app/pyproject.toml
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.27"; from histor.app import create_app; from histor.baseline import ANNOTATIONS; from histor.extras import annotations_digest'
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
*) echo "usage: v2.sh build|switch|rollback"; exit 2 ;;
esac
