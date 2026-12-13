#!/usr/bin/env bash
# HISTOR log v2 (logs.modelmarket.dev/log/v2) to HISTOR 0.14.8: lineage leaves (histor-tlog/2 §3.4).
#   ./v2.sh build | switch | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd /opt/histor-log-v2
old_tag=histor-log-v2:0147-20261213; old=sha256:b7ada7f76d75143477d0e321c2917ead2d877a9794026e13f9d65f16ce7436ea
new_tag=histor-log-v2:0148-20261213; c=histor-log-v2-log-1
compose=(docker compose -p histor-log-v2 -f compose.yml)
case "${1:-}" in
build)
  test "$(docker inspect -f "{{.Image}}" $c)" = "$old"; test "$(docker image inspect -f "{{.Id}}" $old_tag)" = "$old"
  docker exec $c sh -c 'cd /app && sha256sum histor/__init__.py histor/__main__.py histor/labels.py histor/logbook.py' | sort -k2 | diff -u - "$D/live.sha"
  docker build --pull=false --network=none -q -t "$new_tag" -f - "$D/histor" <<DOCKERFILE >/dev/null
FROM $old_tag
COPY __init__.py __main__.py labels.py logbook.py lineage.py /app/histor/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.8"; from histor.app import create_app; from histor.logbook import LogFrozen; from histor.lineage import record, verify_checkpoint; import histor.labels as l; assert l.SHORT["urn:histor:tlog:2:method:predecessor-log"] == "predecessor"; from histor.__main__ import main'
DOCKERFILE
  docker image inspect -f '{{.Id}}' "$new_tag" | tee "$D/image-id" ;;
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
