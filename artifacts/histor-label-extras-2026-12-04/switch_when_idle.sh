#!/usr/bin/env bash
# Run switch.sh once the evening crawl, a witness push or the peer checks are not running (switch.sh refuses then).
# Started as a transient unit: systemd-run --unit histor-label-extras-switch /root/histor-label-extras-20261204/switch_when_idle.sh
# Gives up after 18 hours. Stop: systemctl stop histor-label-extras-switch
D=/root/histor-label-extras-20261204
busy() {
  [ "$(docker exec -i histor-histor-postgres-1 sh -c 'psql -U ${POSTGRES_USER:-histor} -d ${POSTGRES_DB:-histor} -At' \
       <<< "SELECT count(*) FROM runs WHERE kind='crawl' AND finished_at IS NULL;")" != 0 ] \
    || systemctl is-active -q histor-witness-push.service || systemctl is-active -q histor-peers.service
}
for i in $(seq 1 540); do
  if busy; then sleep 120; continue; fi
  "$D/switch.sh"; rc=$?
  [ "$rc" = 0 ] && exit 0
  last="$(tail -1 "$D/switch.log")"
  case "$last" in
    *"a crawl is running"*|*"a witness push is running"*|*"the peer checks are running"*) sleep 120 ;;
    *) echo "switch.sh stopped: $last"; exit "$rc" ;;
  esac
done
echo "gave up waiting"; exit 1
