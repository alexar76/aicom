#!/usr/bin/env bash
# indep.sh [build|rollback] — independentai-hub.service onto a copy of its running venv (hub-3264en-20261222) with
# hub 3.26.5's pages.py and __init__.py. The drop-in sorts after the pages one (26 z); rollback removes it.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-3264en-20261222
NEWV=/opt/independentai/venvs/hub-3265-20261222
DROP=/etc/systemd/system/$U.d/zzzzzzzzzzzzzzzzzzzzzzzzzz-hub-3265-20261222.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
read -r _ P_OLD P_NEW < <(grep "^pages " "$D/expect.txt"); read -r _ I_OLD I_NEW < <(grep "^init " "$D/expect.txt")
FILES="hub_routes/pages.py $P_OLD $P_NEW tree/app/aimarket_hub/hub_routes/pages.py
__init__.py $I_OLD $I_NEW tree/app/aimarket_hub/__init__.py"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
if [ "${1:-}" = rollback ]; then rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK to $OLD" || log "ROLLBACK: health did not answer"; exit; fi
pid="$(systemctl show $U -p MainPID --value)"
[ "$(tr '\0' ' ' < /proc/$pid/cmdline | cut -d' ' -f1)" = "$OLD/bin/python" ] || { log "the service does not run $OLD; not switching"; exit 1; }
while read -r f pre new src; do
  [ "$(sha256sum "$OLD/$SP/$f" | cut -c1-64)" = "$pre" ] || { log "$f is not the version the change was made from"; exit 1; }
  [ "$(sha256sum "$D/$src" | cut -c1-64)" = "$new" ] || { log "the kit's $src is not the expected file"; exit 1; }
done <<< "$FILES"
if [ ! -d "$NEWV" ]; then
  cp -a "$OLD" "$NEWV"
  ! grep -rl "$OLD" "$NEWV"/lib/python3.12/site-packages/*.pth "$NEWV"/pyvenv.cfg 2>/dev/null | grep -q . || { log "the venv copy still points at the old venv"; exit 1; }
  while read -r f pre new src; do
    install -m 644 -o "$(stat -c %u "$OLD/$SP/$f")" -g "$(stat -c %g "$OLD/$SP/$f")" "$D/$src" "$NEWV/$SP/$f"
  done <<< "$FILES"
fi
while read -r f pre new src; do
  [ "$(sha256sum "$NEWV/$SP/$f" | cut -c1-64)" = "$new" ] || { log "the new venv does not hold the new $f"; exit 1; }
done <<< "$FILES"
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = 2 ] || { log "the venvs differ in other than the two files"; exit 1; }
out="$(cd /tmp && env -i PATH=/usr/bin:/bin "$NEWV/bin/python" -c 'import aimarket_hub; from aimarket_hub.hub_routes import pages; s=open(pages.__file__).read(); assert "invoke_get" in s and "/customers" in s; print("OK", aimarket_hub.__version__, aimarket_hub.__file__)' 2>&1 | tail -1)"
[[ "$out" == "OK 3.26.5 $NEWV/"* ]] || { log "check failed: $out"; exit 1; }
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
