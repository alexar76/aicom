#!/bin/bash
# Raise HISTOR_CRAWL_WORKERS 12 -> 24 (remote batch 24 -> 48) on the same image, recreated at an idle moment.
# Restores the old .env and recreates again if health or a newer head does not follow within three minutes.
set -u
K=/root/histor-0145-20261213; cd /opt/histor
cp -p .env $K/env.before-workers
grep -q "^HISTOR_CRAWL_WORKERS=" .env && sed -i "s/^HISTOR_CRAWL_WORKERS=.*/HISTOR_CRAWL_WORKERS=24/" .env || echo HISTOR_CRAWL_WORKERS=24 >> .env
grep -q '^HISTOR_CRAWL_WORKERS=24$' .env || { echo "workers line not found"; cp -p $K/env.before-workers .env; exit 2; }
img=$(docker inspect -f '{{.Image}}' histor-histor-1)
compose=(docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml)
for i in $(seq 1 1200); do
  active=$(docker exec histor-histor-postgres-1 sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT kind FROM runs WHERE finished_at IS NULL"')
  if [ -z "$active" ] && ! systemctl is-active -q histor-witness-push.service histor-peers.service histor-backup.service histor-offhost-backup.service; then break; fi
  sleep 1
done
first=$(curl -s localhost:9490/api/v1/log/sth | python3 -c 'import sys,json;print(json.load(sys.stdin)["treeSize"])')
echo "recreate at $(date -u +%FT%TZ), head $first"
"${compose[@]}" up -d --no-deps --no-build --pull never histor
ok=0
for i in $(seq 1 36); do
  sleep 5
  h=$(docker inspect -f '{{.State.Health.Status}}' histor-histor-1)
  size=$(curl -s localhost:9490/api/v1/log/sth | python3 -c 'import sys,json;print(json.load(sys.stdin)["treeSize"])' 2>/dev/null || echo 0)
  if [ "$h" = healthy ] && [ "$size" -gt "$first" ] && [ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$img" ]; then ok=1; break; fi
done
if [ $ok = 1 ]; then
  echo "LIVE workers=$(docker exec histor-histor-1 printenv HISTOR_CRAWL_WORKERS) head $first -> $size"
else
  echo "FAILED; restoring the old .env"; cp -p $K/env.before-workers .env; "${compose[@]}" up -d --no-deps --no-build --pull never histor; exit 1
fi
