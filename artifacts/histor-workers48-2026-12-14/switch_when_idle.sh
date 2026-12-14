#!/bin/bash
# Run `workers.sh switch` at the first idle moment (75 = busy); it checks itself and restores on failure.
cd /root/histor-workers48-20261214
echo "WAITING since $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> switch.log
for i in $(seq 1 3600); do
  out=$(./workers.sh switch 2>&1); rc=$?
  if [ $rc -eq 0 ]; then printf '%s\n' "$out" >> switch.log; echo "SWITCHED $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> switch.log; exit 0; fi
  if [ $rc -ne 75 ]; then printf '%s\n' "$out" >> switch.log; echo "SWITCH_FAILED rc=$rc $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> switch.log; exit $rc; fi
  [ $((i % 200)) -eq 1 ] && echo "$(date -u +%H:%M:%SZ) $out" >> switch.log
  sleep 3
done
echo "GAVE_UP $(date -u +%Y-%m-%dT%H:%M:%SZ)" >> switch.log; exit 75
