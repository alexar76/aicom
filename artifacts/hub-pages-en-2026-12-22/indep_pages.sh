#!/usr/bin/env bash
# indep_pages.sh [build|rollback] — independentai-hub.service onto a copy of its running 3.26.4 venv with the home page
# (static/ui/terminal-home.html, the b814 variant with only the language hunk) and static/start.html in English by
# default. Drop-in sorts after the 3.26.4 one; rollback removes it.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-3264-20261221
NEWV=/opt/independentai/venvs/hub-3264en-20261222
DROP=/etc/systemd/system/$U.d/zzzzzzzzzzzzzzzzzzzzzzzzz-hub-3264en-20261222.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
read -r _ TH_OLD TH_NEW < <(grep "^b814 " "$D/expect.txt"); read -r _ ST_OLD ST_NEW < <(grep "^start " "$D/expect.txt")
FILES="static/ui/terminal-home.html $TH_OLD $TH_NEW tree-b814/app/terminal-home.html
static/start.html $ST_OLD $ST_NEW tree-b814/app/aimarket_hub/static/start.html"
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
out="$(cd /tmp && env -i PATH=/usr/bin:/bin "$NEWV/bin/python" -c 'import aimarket_hub, os; from aimarket_hub.ui_assets import ui_asset_path; p=ui_asset_path("terminal-home.html"); s=open(p).read()+open(os.path.join(os.path.dirname(aimarket_hub.__file__),"static","start.html")).read(); assert "navigator.language" not in s, p; print("PAGES-OK", aimarket_hub.__version__, p)' 2>&1 | tail -1)"
[[ "$out" == "PAGES-OK 3.26.4 $NEWV/"* ]] || { log "check failed: $out"; exit 1; }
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
