#!/usr/bin/env bash
# indep_r9.sh [build|rollback] — independentai-hub.service onto a copy of its running venv (hub-3263-20261221) with two files of
# hub 3.26.4 (reads with keyword-like literals release their PostgreSQL connection). Drop-in sorts after the 3.26.3 one; rollback removes it.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-3263-20261221
NEWV=/opt/independentai/venvs/hub-3264-20261221
DROP=/etc/systemd/system/$U.d/zzzzzzzzzzzzzzzzzzzzzzzz-hub-3264-20261221.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
# file  sha256 the running file must have  sha256 of the new file
FILES="__init__.py ec0f5e01d0476fe17488ee29d8e439229625890edd91afa06f3d61f94e49d51f a98089ed048ca397f2ee10b0525ae8c9fd61d4d3c348f52b4a683715db6c5eae
db_backend.py f71ccac6c4a2c89507155ea7321156d05e1580ce7d1253c74da477cfacc0f90a d32b43a4421d04b7b14ff4f5a35350273aaeb3fa475d746aa5694906fca23ebf"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
if [ "${1:-}" = rollback ]; then rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK to $OLD" || log "ROLLBACK: health did not answer"; exit; fi
pid="$(systemctl show $U -p MainPID --value)"
[ "$(tr '\0' ' ' < /proc/$pid/cmdline | cut -d' ' -f1)" = "$OLD/bin/python" ] || { log "the service does not run $OLD; not switching"; exit 1; }
while read -r f pre new; do
  [ "$(sha256sum "$OLD/$SP/$f" | cut -c1-64)" = "$pre" ] || { log "$f is not the version the change was made from"; exit 1; }
  [ "$(sha256sum "$D/r9/tree/app/aimarket_hub/$f" | cut -c1-64)" = "$new" ] || { log "the kit's $f is not the expected file"; exit 1; }
done <<< "$FILES"
if [ ! -d "$NEWV" ]; then
  cp -a "$OLD" "$NEWV"
  ! grep -rl "$OLD" "$NEWV"/lib/python3.12/site-packages/*.pth "$NEWV"/pyvenv.cfg 2>/dev/null | grep -q . || { log "the venv copy still points at the old venv (.pth or pyvenv.cfg)"; exit 1; }
  while read -r f pre new; do
    install -m 644 -o "$(stat -c %u "$OLD/$SP/$f")" -g "$(stat -c %g "$OLD/$SP/$f")" "$D/r9/tree/app/aimarket_hub/$f" "$NEWV/$SP/$f"
  done <<< "$FILES"
fi
while read -r f pre new; do
  [ "$(sha256sum "$NEWV/$SP/$f" | cut -c1-64)" = "$new" ] || { log "the new venv does not hold the new $f"; exit 1; }
done <<< "$FILES"
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = 2 ] || { log "the venvs differ in other than the two files"; diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | head -5; exit 1; }
(cd /tmp && env -i PATH=/usr/bin:/bin "$NEWV/bin/python" "$D/smoke_r9.py") > "$D/indep-smoke.txt" 2>&1 || { log "smoke failed in the new venv"; tail -3 "$D/indep-smoke.txt"; exit 1; }
log "smoke: $(tail -1 "$D/indep-smoke.txt")"
(cd /tmp && env -i PATH=/usr/bin:/bin "$OLD/bin/python" "$D/smoke_r9.py") > "$D/indep-smoke-old.txt" 2>&1 && { log "the smoke passes on the old venv too: it proves nothing"; exit 1; } || log "old venv fails the smoke, as it must: $(tail -1 "$D/indep-smoke-old.txt")"
[ "${1:-}" = build ] && exit 0
printf '[Service]\nEnvironment="AIMARKET_DID_WEB_AT_ORIGIN=1"\nExecStart=\nExecStart=%s/bin/python -m aimarket_hub serve\n' "$NEWV" > "$DROP"
systemctl daemon-reload; log "restart"; systemctl restart $U
if wait_health; then
  pid="$(systemctl show $U -p MainPID --value)"
  log "SWITCH-OK pid=$pid exe=$(tr '\0' ' ' < /proc/$pid/cmdline | cut -c1-90) health=$(curl -s -m 5 $H | cut -c1-120)"
else
  log "health did not answer; rolling back"; rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1
fi
