#!/usr/bin/env bash
# Run enable.sh once the nightly crawl, a witness push and the peer checks are idle (enable.sh refuses otherwise).
# Started as a transient unit at 07:00 UTC; gives up after 10 hours. Stop: systemctl stop histor-witness-canari-enable
D=/root/histor-witness-canari-20261206
for i in $(seq 1 300); do
  "$D/enable.sh"; rc=$?
  [ "$rc" = 0 ] && exit 0
  last="$(tail -1 "$D/enable.log")"
  case "$last" in
    *"a crawl is running"*|*"a witness push is running"*|*"the peer checks are running"*) sleep 120 ;;
    *) echo "enable.sh stopped: $last"; exit "$rc" ;;
  esac
done
echo "gave up waiting"; exit 1
