#!/usr/bin/env bash
# HISTOR log v2 (logs.modelmarket.dev/log/v2) to HISTOR 0.14.7 code, before any crawl or witness push is enabled on it.
# The successor ran histor-log-v2:529254141 (= the approved e4d7fb83 build + cosign_cli.py), i.e. 0.14.4 without the
# 12-13 fixes: the WAL gate on the flush LSN, the 2 s retry, the prefix batch choice, re-read before mismatch. Same
# seven files of main as the main HISTOR runs. Only the `log` service is recreated; db, WAL standby and guard stay.
#   ./v2.sh build | switch | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd /opt/histor-log-v2
old_tag=histor-log-v2:529254141; old=sha256:d6bc9b9707d385a9818a1993a6da768bb121506e266f562d706205dd7a4f502c
new_tag=histor-log-v2:0147-20261213; c=histor-log-v2-log-1
compose=(docker compose -p histor-log-v2 -f compose.yml)
case "${1:-}" in
build)
  test "$(docker inspect -f "{{.Image}}" $c)" = "$old"; test "$(docker image inspect -f "{{.Id}}" $old_tag)" = "$old"
  docker exec $c sh -c 'cd /app && sha256sum histor/__init__.py histor/config.py histor/crawler.py histor/logbook.py histor/pages.py histor/remote_schedule.py histor/service.py' | sort -k2 | diff -u - "$D/live.sha"
  docker build --pull=false --network=none -q -t "$new_tag" -f - "$D/histor" <<DOCKERFILE >/dev/null
FROM $old_tag
COPY __init__.py config.py crawler.py logbook.py pages.py remote_schedule.py service.py /app/histor/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.7"; from histor.app import create_app; import inspect, histor.logbook as lb; assert "pg_current_wal_flush_lsn" in inspect.getsource(lb.require_durable_wal); import histor.service as s; assert s.WAL_RETRY_WAIT_S == 2.0; import histor.cosign_cli as cc; assert hasattr(cc, "RequestBudget")'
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
