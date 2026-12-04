#!/usr/bin/env bash
# indep_audit2.sh [rollback] — independentai-hub.service onto a copy of its running venv with sandbox_trials.py of
# aicom main f613aa810 (security audit 2026-12-02: the stub-invoke flag is refused in production where it is read).
# The venv is selected by a drop-in that sorts after zz-audit-20261202.conf; rollback removes the drop-in.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-audit-20261202-1e74Dx
NEWV=/opt/independentai/venvs/hub-audit2-20261202
DROP=/etc/systemd/system/$U.d/zzz-audit2-20261202.conf
H=http://127.0.0.1:9083/ai-market/v2/health
PRE=daff8be0d2d7127e00ef92bb743cd6b690e6ddebccaa755c94f64a2a4bdcb44c
NEW=d67aceab8877d8429e585d65d446ec7e87d601e4a94e9c80eae037d72354425f
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
if [ "${1:-}" = rollback ]; then rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK to $OLD" || log "ROLLBACK: health did not answer"; exit; fi
pid="$(systemctl show $U -p MainPID --value)"
[ "$(readlink /proc/$pid/exe | xargs dirname | xargs dirname)" = "$OLD" ] || [ "$(tr '\0' ' ' < /proc/$pid/cmdline | cut -d' ' -f1)" = "$OLD/bin/python" ] || { log "the service does not run $OLD; not switching"; exit 1; }
SP="lib/python3.12/site-packages/aimarket_hub"
[ "$(sha256sum "$OLD/$SP/sandbox_trials.py" | cut -c1-64)" = "$PRE" ] || { log "sandbox_trials.py is not the version the change was made from"; exit 1; }
[ "$(sha256sum "$D/sandbox_trials.py" | cut -c1-64)" = "$NEW" ] || { log "the kit's sandbox_trials.py is not the expected file"; exit 1; }
if [ ! -d "$NEWV" ]; then
  cp -a "$OLD" "$NEWV"
  ! grep -rl "$OLD" "$NEWV"/lib/python3.12/site-packages/*.pth "$NEWV"/pyvenv.cfg 2>/dev/null | grep -q . || { log "the venv copy still points at the old venv (.pth or pyvenv.cfg)"; exit 1; }
  install -m 644 -o "$(stat -c %u "$OLD/$SP/sandbox_trials.py")" -g "$(stat -c %g "$OLD/$SP/sandbox_trials.py")" "$D/sandbox_trials.py" "$NEWV/$SP/sandbox_trials.py"
fi
[ "$(sha256sum "$NEWV/$SP/sandbox_trials.py" | cut -c1-64)" = "$NEW" ] || { log "the new venv does not hold the new file"; exit 1; }
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = 1 ] || { log "the venvs differ in more than the one file"; diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | head -5; exit 1; }
(cd /tmp && env -i PATH=/usr/bin:/bin "$NEWV/bin/python" "$D/flag_smoke.py") > "$D/indep-smoke.txt" 2>&1 || { log "smoke failed in the new venv"; tail -3 "$D/indep-smoke.txt"; exit 1; }
log "smoke: $(tail -1 "$D/indep-smoke.txt")"
(cd /tmp && env -i PATH=/usr/bin:/bin "$OLD/bin/python" "$D/flag_smoke.py") > "$D/indep-smoke-old.txt" 2>&1 && { log "the smoke passes on the old venv too: it proves nothing"; exit 1; } || log "old venv fails the smoke, as it must: $(tail -1 "$D/indep-smoke-old.txt")"
[ "${1:-}" = build ] && exit 0
printf '[Service]\nExecStart=\nExecStart=%s/bin/python -m aimarket_hub serve\n' "$NEWV" > "$DROP"
systemctl daemon-reload; log "restart"; systemctl restart $U
if wait_health; then
  pid="$(systemctl show $U -p MainPID --value)"
  log "SWITCH-OK pid=$pid exe=$(tr '\0' ' ' < /proc/$pid/cmdline | cut -c1-90) health=$(curl -s -m 5 $H | cut -c1-120)"
else
  log "health did not answer; rolling back"; rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1
fi
