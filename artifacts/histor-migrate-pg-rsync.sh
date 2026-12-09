#!/bin/bash
# One-shot: consistent PG+data volume copy old→new, then restart OLD for DNS rollback.
set -euo pipefail
exec > >(tee /tmp/histor-pg-rsync.log) 2>&1
echo "BEGIN $(date -u +%Y-%m-%dT%H:%M:%SZ)"
RSH='ssh -o BatchMode=yes -o IdentitiesOnly=yes -i /root/.ssh/histor-migration-20261110 -o ServerAliveInterval=30 -o ServerAliveCountMax=120 -o StrictHostKeyChecking=accept-new'
NEW=root@151.243.171.216
COMPOSE=(docker compose -p histor --env-file /opt/histor/.env -f /opt/histor/docker-compose.yml -f /opt/histor/docker-compose.postgres.yml)

docker update --restart=no histor-histor-postgres-1 histor-histor-1 2>/dev/null || true
"${COMPOSE[@]}" stop || true
docker ps -a --filter name=histor --format '{{.Names}} {{.Status}}'

SRC_PG=$(docker volume inspect histor_histor-pg --format '{{.Mountpoint}}')
SRC_DATA=$(docker volume inspect histor_histor-data --format '{{.Mountpoint}}')
DST_PG=$($RSH "$NEW" "docker volume inspect histor_histor-pg --format '{{.Mountpoint}}'")
DST_DATA=$($RSH "$NEW" "docker volume inspect histor_histor-data --format '{{.Mountpoint}}'")
echo "PG $SRC_PG -> $DST_PG"
echo "DATA $SRC_DATA -> $DST_DATA"

rsync -aH --delete -e "$RSH" "$SRC_DATA"/ "${NEW}:${DST_DATA}/"
echo DATA_DONE

rsync -aH --delete --info=stats2 -e "$RSH" "$SRC_PG"/ "${NEW}:${DST_PG}/"
echo PG_RSYNC_OK

docker update --restart=unless-stopped histor-histor-postgres-1 histor-histor-1 2>/dev/null || true
"${COMPOSE[@]}" start
for i in $(seq 1 90); do
  if curl -sf --max-time 3 http://127.0.0.1:9490/health >/dev/null; then
    echo OLD_UP
    curl -sS -m 5 http://127.0.0.1:9490/health
    echo
    exit 0
  fi
  sleep 2
done
echo OLD_START_TIMEOUT
"${COMPOSE[@]}" ps || true
exit 1
