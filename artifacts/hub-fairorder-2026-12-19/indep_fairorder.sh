#!/usr/bin/env bash
# indep_fairorder.sh [build|rollback] — independentai-hub.service onto a copy of its running 3.23.0 venv with four files
# of main 7da8b61a2 (hub 3.23.1, 2026-12-19): the catalogue lists outside sellers first and sellers take turns; the
# setting AIMARKET_MARKET_OWN_SELLERS. The venv and the setting come from a drop-in that sorts after
# zzzzzzzzzzz-hub-llms-acex-20261218.conf; rollback removes the drop-in.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-llms-acex-20261218
NEWV=/opt/independentai/venvs/hub-fairorder-20261219
DROP=/etc/systemd/system/$U.d/zzzzzzzzzzzz-hub-fairorder-20261219.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
OWN="modelmarket.dev independentai.network attestedmemory.net magic-ai-factory.com"
# file  sha256 the running file must have  sha256 of the new file
FILES="hub_routes/pages.py 12172ebebbbe710006c3688b028fb22da1961279b9b708498f7af6e71bfd4d25 41336739dd3503e64f1b0cd4d989372cbfbac34d319e453a9f766faeb3b5e796
config.py 22600efe90b3e736da5098d7cdcfc32f356f912a948ddb28305cbe031e768081 088efe819adcaa3b82afe327ac4cbe83b737aaf0074fa781d9a70d8e16758280
__init__.py 67f089586f97525b2f52fea657c862340bfd38026621075f9740bec0e3ecad1f b10e0a10b2c79d26028bbdf7c62bdfb513a03c700cead4f94a79ea93f8dbe1d9
static/ui/terminal-home.html 0d485545e82d7d960f8a18cc6de00a4587adb546f4061ca0646fe6b7cd5da830 b814ba271df6570f37b1e6bfa4c01e01eb717b320ee68cb0ff0bd5e8f413aad9"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
if [ "${1:-}" = rollback ]; then rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK to $OLD" || log "ROLLBACK: health did not answer"; exit; fi
pid="$(systemctl show $U -p MainPID --value)"
[ "$(tr '\0' ' ' < /proc/$pid/cmdline | cut -d' ' -f1)" = "$OLD/bin/python" ] || { log "the service does not run $OLD; not switching"; exit 1; }
while read -r f pre new; do
  [ "$(sha256sum "$OLD/$SP/$f" | cut -c1-64)" = "$pre" ] || { log "$f is not the version the change was made from"; exit 1; }
  [ "$(sha256sum "$D/files/${f//\//_}" | cut -c1-64)" = "$new" ] || { log "the kit's $f is not the expected file"; exit 1; }
done <<< "$FILES"
if [ ! -d "$NEWV" ]; then
  cp -a "$OLD" "$NEWV"
  ! grep -rl "$OLD" "$NEWV"/lib/python3.12/site-packages/*.pth "$NEWV"/pyvenv.cfg 2>/dev/null | grep -q . || { log "the venv copy still points at the old venv (.pth or pyvenv.cfg)"; exit 1; }
  while read -r f pre new; do
    install -m 644 -o "$(stat -c %u "$OLD/$SP/$f")" -g "$(stat -c %g "$OLD/$SP/$f")" "$D/files/${f//\//_}" "$NEWV/$SP/$f"
  done <<< "$FILES"
fi
while read -r f pre new; do
  [ "$(sha256sum "$NEWV/$SP/$f" | cut -c1-64)" = "$new" ] || { log "the new venv does not hold the new $f"; exit 1; }
done <<< "$FILES"
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = 4 ] || { log "the venvs differ in other than the four files"; diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | head -5; exit 1; }
(cd /tmp && env -i PATH=/usr/bin:/bin "$NEWV/bin/python" "$D/smoke.py") > "$D/indep-smoke.txt" 2>&1 || { log "smoke failed in the new venv"; tail -3 "$D/indep-smoke.txt"; exit 1; }
log "smoke: $(tail -1 "$D/indep-smoke.txt")"
(cd /tmp && env -i PATH=/usr/bin:/bin "$OLD/bin/python" "$D/smoke.py") > "$D/indep-smoke-old.txt" 2>&1 && { log "the smoke passes on the old venv too: it proves nothing"; exit 1; } || log "old venv fails the smoke, as it must: $(tail -1 "$D/indep-smoke-old.txt")"
[ "${1:-}" = build ] && exit 0
printf '[Service]\nEnvironment="AIMARKET_MARKET_OWN_SELLERS=%s"\nExecStart=\nExecStart=%s/bin/python -m aimarket_hub serve\n' "$OWN" "$NEWV" > "$DROP"
systemctl daemon-reload; log "restart"; systemctl restart $U
if wait_health; then
  pid="$(systemctl show $U -p MainPID --value)"
  log "SWITCH-OK pid=$pid exe=$(tr '\0' ' ' < /proc/$pid/cmdline | cut -c1-90) health=$(curl -s -m 5 $H | cut -c1-120)"
else
  log "health did not answer; rolling back"; rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1
fi
