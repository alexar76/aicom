#!/usr/bin/env bash
# HISTOR log v2 (logs.modelmarket.dev/log/v2) to HISTOR 0.14.16, the same seven files as histor.sh.
#   ./v2.sh build | switch | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd /opt/histor-log-v2
old_tag=histor-log-v2:01414-20261216; old=sha256:eb3f68b81fe443be51c25466f690284148826f27d4dd
new_tag=histor-log-v2:01416-20261219; c=histor-log-v2-log-1
files="histor/__init__.py histor/config.py histor/lineage.py histor/mcpclient.py histor/netguard.py histor/remote_schedule.py histor/signed_revisions.py"
compose=(docker compose -p histor-log-v2 -f compose.yml)
case "${1:-}" in
build)
  case "$(docker inspect -f "{{.Image}}" $c)" in "$old"*) ;; *) echo "v2 does not run $old"; exit 1 ;; esac
  docker exec $c sh -c "cd /app && sha256sum $files" | sort -k2 | diff -u - "$D/live.sha"
  docker build --pull=false --network=none -q -t "$new_tag" -f - "$D/histor" <<DOCKERFILE >/dev/null
FROM $old_tag
COPY __init__.py config.py lineage.py mcpclient.py netguard.py remote_schedule.py signed_revisions.py /app/histor/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.16"; from histor.app import create_app; from histor.remote_schedule import RemoteSchedule; from histor.netguard import UnresolvedHost; assert RemoteSchedule.REFUSED == {"http-401", "robots-disallowed"}; import histor.signed_revisions, histor.lineage'
DOCKERFILE
  docker run --rm --network none --entrypoint sh "$new_tag" -c "cd /app && sha256sum $files" | sort -k2 | diff -u - "$D/new.sha"
  docker image inspect -f '{{.Id}}' "$new_tag" | tee "$D/image-id.v2" ;;
switch|rollback)
  if [ "$1" = switch ]; then want="$new_tag"; back="$old_tag"; else want="$old_tag"; back="$new_tag"; fi
  before="$(curl -s localhost:9491/log/v2/checkpoint)"
  cp -p .env "$D/env.before-$1"
  sed -i "s|^HISTOR_IMAGE=.*|HISTOR_IMAGE=$want|" .env
  "${compose[@]}" up -d --no-deps --no-build --pull never log
  for i in $(seq 1 60); do [ "$(docker inspect -f '{{.State.Health.Status}}' $c)" = healthy ] && break; sleep 2; done
  v="$(curl -s localhost:9491/health | python3 -c 'import sys,json;d=json.load(sys.stdin);print(d["version"], d["tree_size"], d["store"])')"
  after="$(curl -s localhost:9491/log/v2/checkpoint)"
  echo "health: $v"
  if [ "$(docker inspect -f '{{.State.Health.Status}}' $c)" = healthy ] && [ "$after" = "$before" ]; then
    echo "OK $1: $(docker inspect -f '{{.Config.Image}} {{.Image}}' $c); checkpoint unchanged"
  else
    echo "FAILED $1; restoring $back"; cp -p "$D/env.before-$1" .env; "${compose[@]}" up -d --no-deps --no-build --pull never log; exit 1
  fi ;;
*) echo "usage: v2.sh build|switch|rollback"; exit 2 ;;
esac
