#!/usr/bin/env bash
# HISTOR log v2 (logs.modelmarket.dev/log/v2) to HISTOR 0.14.10: one shared TLS client context.
#   ./v2.sh build | switch | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd /opt/histor-log-v2
old_tag=histor-log-v2:0149-20261213; old=sha256:3c6f74b50efe202c34f27d2b99c5848b8d557b271051f5f3cb3fe69f99eb12cd
new_tag=histor-log-v2:01410-20261214; c=histor-log-v2-log-1
compose=(docker compose -p histor-log-v2 -f compose.yml)
case "${1:-}" in
build)
  test "$(docker inspect -f "{{.Image}}" $c)" = "$old"; test "$(docker image inspect -f "{{.Id}}" $old_tag)" = "$old"
  docker exec $c sh -c 'cd /app && sha256sum histor/__init__.py histor/cards.py histor/declared.py histor/mcpclient.py histor/robots.py histor/signed_revisions.py' | sort -k2 | diff -u - "$D/live.sha"
  docker build --pull=false --network=none -q -t "$new_tag" -f - "$D/histor" <<DOCKERFILE >/dev/null
FROM $old_tag
COPY __init__.py tls.py cards.py declared.py mcpclient.py robots.py signed_revisions.py /app/histor/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.10"; from histor.app import create_app; from histor.tls import client_context; c = client_context(); assert c is client_context() and c.cert_store_stats()["x509_ca"] > 0; from histor.mcpclient import McpReader; r = McpReader(timeout=5)._client(); assert r._transport._pool._ssl_context is c; r.close(); import histor.cards, histor.robots, histor.declared, histor.signed_revisions; from histor.lineage import record'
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
