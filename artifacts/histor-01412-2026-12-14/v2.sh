#!/usr/bin/env bash
# HISTOR log v2 (logs.modelmarket.dev/log/v2) to HISTOR 0.14.12: a remote run keeps its read pool fed.
#   ./v2.sh build | switch | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd /opt/histor-log-v2
old_tag=histor-log-v2:01411-20261214; old=sha256:446e6253cdc0b15a72c8d4bd9fd6e7ce9a308e0506e4f9d679a6d7b273643fa8
new_tag=histor-log-v2:01412-20261214; c=histor-log-v2-log-1
compose=(docker compose -p histor-log-v2 -f compose.yml)
case "${1:-}" in
build)
  test "$(docker inspect -f "{{.Image}}" $c)" = "$old"; test "$(docker image inspect -f "{{.Id}}" $old_tag)" = "$old"
  docker exec $c sh -c 'cd /app && sha256sum histor/__init__.py histor/config.py histor/crawler.py' | sort -k2 | diff -u - "$D/live.sha"
  docker build --pull=false --network=none -q -t "$new_tag" -f - "$D/histor" <<DOCKERFILE >/dev/null
FROM $old_tag
COPY __init__.py config.py crawler.py /app/histor/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.12"; from histor.app import create_app; from histor.config import load_settings; from histor.crawler import Crawler; assert hasattr(Crawler, "_remote_feed") and hasattr(Crawler, "_due_remote"); from histor.tls import client_context; from histor.lineage import record'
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
