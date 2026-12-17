#!/bin/bash
# Run `histor.sh switch` at the first moment HISTOR is idle (the script refuses with 75 while a crawl is unfinished).
# It checks the result itself and restores the previous image on failure.
cd /root/warden-0435-histor-20261217
echo "WAITING since $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> switch.log
for i in $(seq 1 3600); do
  out=$(./histor.sh switch 2>&1); rc=$?
  if [ $rc -eq 0 ]; then printf '%s\n' "$out" >> switch.log; echo "SWITCHED $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> switch.log; exit 0; fi
  if [ $rc -ne 75 ]; then printf '%s\n' "$out" >> switch.log; echo "SWITCH_FAILED rc=$rc $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> switch.log; exit $rc; fi
  [ $((i % 200)) -eq 1 ] && echo "$(date -u +%H:%M:%SZ) $out" >> switch.log
  sleep 3
done
echo "GAVE_UP $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> switch.log
exit 75
