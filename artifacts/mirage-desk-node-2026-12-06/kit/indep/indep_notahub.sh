#!/usr/bin/env bash
# indep_notahub.sh [build|rollback] — independentai-hub.service onto a copy of its running venv with the 2026-12-06
# not-a-hub change: aimarket_hub/federation_assay.py (fetch_failed_detail) and the unapproved-hub card line in
# aimarket_hub/static/ui/{terminal-home.html,hub-ui-i18n.json} (the venv serves static/ui; same files as uni's).
# The venv is selected by a drop-in that sorts after zzzz-compactsig-20261204.conf; rollback removes the drop-in.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-compactsig-20261204
NEWV=/opt/independentai/venvs/hub-notahub-20261206
DROP=/etc/systemd/system/$U.d/zzzzz-notahub-20261206.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
# kit file  path under SP  sha256 the running file must have  sha256 of the new file
FILES="federation_assay.py federation_assay.py fe9d9ca96e3c716d66f88cb37909404390c9daaa339c42a47ed2e45908944a60 2bd7ea0b7fcd0864e1fa9511ab4045ca6bb80c5921d9dab4fb371606e4df79e5
terminal-home.html static/ui/terminal-home.html a915a3afa17504f622377eb664443f1417234a851cfc57d80714928b2acd01b7 f2345e0a81382cbbb35039c540de90e4d3dda023885253ba5c6362a335586cc6
hub-ui-i18n.json static/ui/hub-ui-i18n.json 1f4ca8460375da30572cdc698324c11f4e26dae85c84d5de56bc20e2ee85bbb9 244d52b4c8e4bd2c7ff08b1fdbc00a081945f602c04ee01a002a3413a447a3a2"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
if [ "${1:-}" = rollback ]; then rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK to $OLD" || log "ROLLBACK: health did not answer"; exit; fi
pid="$(systemctl show $U -p MainPID --value)"
[ "$(tr '\0' ' ' < /proc/$pid/cmdline | cut -d' ' -f1)" = "$OLD/bin/python" ] || { log "the service does not run $OLD; not switching"; exit 1; }
while read -r k p pre new; do
  [ "$(sha256sum "$OLD/$SP/$p" | cut -c1-64)" = "$pre" ] || { log "$p is not the version the change was made from"; exit 1; }
  [ "$(sha256sum "$D/$k" | cut -c1-64)" = "$new" ] || { log "the kit's $k is not the expected file"; exit 1; }
done <<< "$FILES"
if [ ! -d "$NEWV" ]; then
  cp -a "$OLD" "$NEWV"
  ! grep -rl "$OLD" "$NEWV"/lib/python3.12/site-packages/*.pth "$NEWV"/pyvenv.cfg 2>/dev/null | grep -q . || { log "the venv copy still points at the old venv (.pth or pyvenv.cfg)"; exit 1; }
  while read -r k p pre new; do
    install -m 644 -o "$(stat -c %u "$OLD/$SP/$p")" -g "$(stat -c %g "$OLD/$SP/$p")" "$D/$k" "$NEWV/$SP/$p"
  done <<< "$FILES"
fi
while read -r k p pre new; do
  [ "$(sha256sum "$NEWV/$SP/$p" | cut -c1-64)" = "$new" ] || { log "the new venv does not hold the new $p"; exit 1; }
done <<< "$FILES"
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = 3 ] || { log "the venvs differ in other than the three files"; diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | head -5; exit 1; }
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
