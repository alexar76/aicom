#!/usr/bin/env bash
# indep.sh [build|rollback] — independentai-hub.service onto a copy of its running venv (hub-dns502-20261226) with
# hub 3.27.0's 13 files (11 differ there). The drop-in sorts after the slow-DNS one (31 z); rollback removes it.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-dns502-20261226
NEWV=/opt/independentai/venvs/hub-3270-20261226
DROP=/etc/systemd/system/$U.d/zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz-hub-3270-20261226.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
if [ "${1:-}" = rollback ]; then rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK to $OLD" || log "ROLLBACK: health did not answer"; exit; fi
pid="$(systemctl show $U -p MainPID --value)"
[ "$(tr '\0' ' ' < /proc/$pid/cmdline | cut -d' ' -f1)" = "$OLD/bin/python" ] || { log "the service does not run $OLD; not switching"; exit 1; }
sums() { (cd "$1/$SP/.." && sha256sum $(sed 's#^app/##; s# .*##' "$D/expect.txt") 2>/dev/null || true); }
python3 "$D/check_files.py" before "$D/expect.txt" <(sums "$OLD") || { log "the running files are not the ones the change was made from"; exit 1; }
# Files that really change in this venv: those whose running copy is not yet main's.
N="$(sums "$OLD" | python3 -c "
import sys
have={l.split(None,1)[1].strip().split('aimarket_hub/',1)[-1]: l.split()[0] for l in sys.stdin if l.strip()}
print(sum(1 for r in map(str.split, open(sys.argv[1])) if have.get(r[0].split('aimarket_hub/',1)[-1], 'absent') != r[2]))
" "$D/expect.txt")"
if [ ! -d "$NEWV" ]; then
  cp -a "$OLD" "$NEWV"
  ! grep -rl "$OLD" "$NEWV"/lib/python3.12/site-packages/*.pth "$NEWV"/pyvenv.cfg 2>/dev/null | grep -q . || { log "the venv copy still points at the old venv"; exit 1; }
  awk '{print $1}' "$D/expect.txt" | while read -r p; do
    f="${p#app/aimarket_hub/}"
    install -m 644 -o "$(stat -c %u "$OLD/$SP/__init__.py")" -g "$(stat -c %g "$OLD/$SP/__init__.py")" "$D/tree/$p" "$NEWV/$SP/$f"
  done
fi
python3 "$D/check_files.py" after "$D/expect.txt" <(sums "$NEWV") || { log "the new venv does not hold the new files"; exit 1; }
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = "$N" ] || { log "the venvs differ in other than the $N files"; exit 1; }
smoke() { (cd /tmp && env -i PATH=/usr/bin:/bin PYTHONDONTWRITEBYTECODE=1 "$1/bin/python" - < "$D/smoke.py" 2>&1 | tail -1); }
out="$(smoke "$NEWV" || true)"; [[ "$out" == "SMOKE-OK 3.27.0 binding-v3" ]] || { log "smoke failed: $out"; exit 1; }
[[ "$(smoke "$OLD" || true)" != SMOKE-OK* ]] || { log "smoke passes on the old venv too"; exit 1; }
log "check: $out"
[ "${1:-}" = build ] && exit 0
printf '[Service]\nEnvironment="AIMARKET_DID_WEB_AT_ORIGIN=1"\nExecStart=\nExecStart=%s/bin/python -m aimarket_hub serve\n' "$NEWV" > "$DROP"
systemctl daemon-reload; log "restart"; systemctl restart $U
if wait_health; then
  pid="$(systemctl show $U -p MainPID --value)"
  log "SWITCH-OK pid=$pid exe=$(tr '\0' ' ' < /proc/$pid/cmdline | cut -c1-90) health=$(curl -s -m 5 $H | cut -c1-120)"
else
  log "health did not answer; rolling back"; rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1
fi
