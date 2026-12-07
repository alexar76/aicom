#!/usr/bin/env bash
# indep_provcode.sh [build|rollback] — independentai-hub.service onto a copy of its running venv with the 2026-12-06
# provider error code change: aimarket_hub/provider_errors.py (new) and the two invoke parts (the running files plus
# the two-line change; same files as the container hubs other than the apex).
# The venv is selected by a drop-in that sorts after zzzzz-notahub-20261206.conf; rollback removes the drop-in.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-notahub-20261206
NEWV=/opt/independentai/venvs/hub-provcode-20261206
DROP=/etc/systemd/system/$U.d/zzzzzz-provcode-20261206.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
# kit file  path under SP  sha256 the running file must have (absent = must not exist)  sha256 of the new file
FILES="local_delivery.py hub_routes/invoke_parts/local_delivery.py 7ed4393dedf25e6c1be3f5237e392c6e29ed48740ff64fa22cd4cf11e7d95a0a c4f221ca7fa4956d0fa0924ec4b662d52d07b529eb864f40bbb24a9a0c5b26f0
federated_delivery.py hub_routes/invoke_parts/federated_delivery.py cf31bc74950a0dd2fb2cdd1591a155afdd1cafdf4916f884fee2e6cfac596476 6156d181444fd1cf44166337014672b880004a31092a3055dc7d390e09420004
provider_errors.py provider_errors.py absent 4eecd7c8cd12190222f1e686e0003aef1e2a5cedac01db64456c2bd595e6a307"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
if [ "${1:-}" = rollback ]; then rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK to $OLD" || log "ROLLBACK: health did not answer"; exit; fi
pid="$(systemctl show $U -p MainPID --value)"
[ "$(tr '\0' ' ' < /proc/$pid/cmdline | cut -d' ' -f1)" = "$OLD/bin/python" ] || { log "the service does not run $OLD; not switching"; exit 1; }
while read -r k p pre new; do
  if [ "$pre" = absent ]; then [ ! -e "$OLD/$SP/$p" ] || { log "$p already exists in $OLD"; exit 1; }
  else [ "$(sha256sum "$OLD/$SP/$p" | cut -c1-64)" = "$pre" ] || { log "$p is not the version the change was made from"; exit 1; }; fi
  [ "$(sha256sum "$D/$k" | cut -c1-64)" = "$new" ] || { log "the kit's $k is not the expected file"; exit 1; }
done <<< "$FILES"
if [ ! -d "$NEWV" ]; then
  cp -a "$OLD" "$NEWV"
  ! grep -rl "$OLD" "$NEWV"/lib/python3.12/site-packages/*.pth "$NEWV"/pyvenv.cfg 2>/dev/null | grep -q . || { log "the venv copy still points at the old venv (.pth or pyvenv.cfg)"; exit 1; }
  while read -r k p pre new; do
    install -m 644 -o "$(stat -c %u "$OLD/$SP/__init__.py")" -g "$(stat -c %g "$OLD/$SP/__init__.py")" "$D/$k" "$NEWV/$SP/$p"
  done <<< "$FILES"
fi
while read -r k p pre new; do
  [ "$(sha256sum "$NEWV/$SP/$p" | cut -c1-64)" = "$new" ] || { log "the new venv does not hold the new $p"; exit 1; }
done <<< "$FILES"
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = 3 ] || { log "the venvs differ in other than the two files and the new one"; diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | head -5; exit 1; }
(cd /tmp && env -i PATH=/usr/bin:/bin "$NEWV/bin/python" "$D/smoke.py") > "$D/indep-smoke.txt" 2>&1 || { log "smoke failed in the new venv"; tail -3 "$D/indep-smoke.txt"; exit 1; }
log "smoke: $(tail -1 "$D/indep-smoke.txt")"
(cd /tmp && env -i PATH=/usr/bin:/bin "$OLD/bin/python" "$D/smoke.py") > "$D/indep-smoke-old.txt" 2>&1 && { log "the smoke passes on the old venv too: it proves nothing"; exit 1; } || log "old venv fails the smoke, as it must: $(tail -1 "$D/indep-smoke-old.txt")"
[ "${1:-}" = build ] && exit 0
printf '[Service]\nExecStart=\nExecStart=%s/bin/python -m aimarket_hub serve\n' "$NEWV" > "$DROP"
systemctl daemon-reload; log "restart"; systemctl restart $U
if wait_health; then
  pid="$(systemctl show $U -p MainPID --value)"
  log "SWITCH-OK pid=$pid exe=$(tr '\0' ' ' < /proc/$pid/cmdline | cut -c1-90) health=$(curl -s -m 5 $H | cut -c1-120)"
else
  log "health did not answer; rolling back"; rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1
fi
