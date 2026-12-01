#!/usr/bin/env bash
# roll_apex.sh NEW_TAG — back up the DB, then swap modelmarket-hub right after a publisher payout run, THEMIS the only
# borrower. Env is carried over from the running container (AIMARKET_A2A_FEATURED_SKILLS included); nothing is --set.
set -uo pipefail
NEW="$1"; U=modelmarket-publisher-payout.service; D="$(cd "$(dirname "$0")" && pwd)"; C=modelmarket-hub
prev="$(systemctl show "$U" -p ExecMainExitTimestampMonotonic --value)"
ok=0
for i in $(seq 1 180); do
  cur="$(systemctl show "$U" -p ExecMainExitTimestampMonotonic --value)"
  st="$(systemctl show "$U" -p ActiveState --value)"
  if [ "$cur" != "$prev" ] && [ "$st" = inactive ]; then ok=1; break; fi
  sleep 1
done
[ "$ok" = 1 ] || { echo "no payout run seen in 180 s; not rolling"; exit 5; }
date -u +"payout run finished, seen %FT%TZ"
HID="$(docker inspect -f "{{.Id}}" $C)"
B="$(docker ps -q | xargs docker inspect -f "{{.Name}} {{.HostConfig.NetworkMode}}" | grep -E "container:($HID|$C)$" | cut -d" " -f1 | tr "\n" " ")"
[ "$B" = "/themis " ] || { echo "borrowers are not themis alone: $B; not rolling"; exit 6; }
T="$(date -u +%Y%m%dT%H%M%SZ)"; mkdir -p /root/hub-backups; chmod 700 /root/hub-backups
SRC="$(docker exec $C printenv AIMARKET_DB_PATH)"; BK="/root/hub-backups/$C-pre-ocrcheck-$T.db"
docker exec $C python3 -c "import sqlite3,sys; s=sqlite3.connect('file:'+sys.argv[1]+'?mode=ro', uri=True); d=sqlite3.connect('/tmp/ocrcheck-backup.db'); s.backup(d); d.close()" "$SRC" \
  && docker cp "$C:/tmp/ocrcheck-backup.db" "$BK" && docker exec -u 0 $C rm -f /tmp/ocrcheck-backup.db && chmod 600 "$BK" \
  || { echo "backup failed; not rolling"; exit 7; }
echo "backup $BK $(du -h "$BK" | cut -f1)"
echo "previous image $(docker inspect -f '{{.Image}}' $C)"
cd "$D" && python3 rollout_container.py $C --image "$NEW" --health http://127.0.0.1:9083/ai-market/v2/health --health http://127.0.0.1:9460/health
docker ps --format '{{.Names}}\t{{.Image}}\t{{.Status}}' | grep -E "^$C\b|themis" || true
