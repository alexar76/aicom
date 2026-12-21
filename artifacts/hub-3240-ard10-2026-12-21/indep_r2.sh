#!/usr/bin/env bash
# indep_r2.sh [build|rollback] — independentai-hub.service onto a copy of its running venv (hub-ard10-20261221) with
# ard.py and ai_catalog.py of main d0e602dfd (the hub's own resources keep their 3.18.0 identifiers). The venv comes
# from a drop-in that sorts after zzzzzzzzzzzzzz-hub-ard10-20261221.conf; rollback removes the drop-in.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-ard10-20261221
NEWV=/opt/independentai/venvs/hub-ard10b-20261221
DROP=/etc/systemd/system/$U.d/zzzzzzzzzzzzzzz-hub-ard10b-20261221.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
# file  sha256 the running file must have  sha256 of the new file
FILES="ard.py c378f935ab41473b275a198c62290f0f182cc4a2ceaca23e15ff26249581f23b 3feef8c87e7e292c05fee242b69564bb96c0476d7b07d61008758053a61847ac
ai_catalog.py fe6fe57211628567519e5e6d3b29b83892c5a98e7e5aad17d7241519e84ebd51 1308c8e7d549f04083e9457486e6c267e379412a79c41939d52d9d4b9ebf0a76"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
if [ "${1:-}" = rollback ]; then rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK to $OLD" || log "ROLLBACK: health did not answer"; exit; fi
pid="$(systemctl show $U -p MainPID --value)"
[ "$(tr '\0' ' ' < /proc/$pid/cmdline | cut -d' ' -f1)" = "$OLD/bin/python" ] || { log "the service does not run $OLD; not switching"; exit 1; }
while read -r f pre new; do
  [ "$(sha256sum "$OLD/$SP/$f" | cut -c1-64)" = "$pre" ] || { log "$f is not the version the change was made from"; exit 1; }
  [ "$(sha256sum "$D/r2/tree/app/aimarket_hub/$f" | cut -c1-64)" = "$new" ] || { log "the kit's $f is not the expected file"; exit 1; }
done <<< "$FILES"
if [ ! -d "$NEWV" ]; then
  cp -a "$OLD" "$NEWV"
  ! grep -rl "$OLD" "$NEWV"/lib/python3.12/site-packages/*.pth "$NEWV"/pyvenv.cfg 2>/dev/null | grep -q . || { log "the venv copy still points at the old venv (.pth or pyvenv.cfg)"; exit 1; }
  while read -r f pre new; do
    install -m 644 -o "$(stat -c %u "$OLD/$SP/$f")" -g "$(stat -c %g "$OLD/$SP/$f")" "$D/r2/tree/app/aimarket_hub/$f" "$NEWV/$SP/$f"
  done <<< "$FILES"
fi
while read -r f pre new; do
  [ "$(sha256sum "$NEWV/$SP/$f" | cut -c1-64)" = "$new" ] || { log "the new venv does not hold the new $f"; exit 1; }
done <<< "$FILES"
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = 2 ] || { log "the venvs differ in other than the two files"; diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | head -5; exit 1; }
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
