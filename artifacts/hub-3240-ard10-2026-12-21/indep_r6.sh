#!/usr/bin/env bash
# indep_r6.sh [build|rollback] — independentai-hub.service onto a copy of its running venv (hub-toxic-flow-6b51c1728, another session's roll of 6b51c1728) with
# four files of hub 3.26.1 (aimarket node sample requests, pipeline.run and dynamis.chat.pack listings). Drop-in
# sorts after the 3.26.0 one; rollback removes it.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-toxic-flow-6b51c1728
NEWV=/opt/independentai/venvs/hub-3261-20261221
DROP=/etc/systemd/system/$U.d/zzzzzzzzzzzzzzzzzzzzz-hub-3261-20261221.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
# file  sha256 the running file must have  sha256 of the new file
FILES="__init__.py 2d98b9a24405f26d0df564731265bd07f99a6ed1166da670da29abe5a352ada1 4164a5be5fa6bfd7af09d7ca51bba0d9c38a67ec157fe7a9de5e789f1b82e84a
node.py 993e5ca86de9649f84496c2b6b254a37a51513844b2832395e5691206cabfd43 d8939a1996ca65518a3e2029cffd92193e8c315b837790dc660a308c444173a7
pipeline_provider.py 2e54a6f7dc86d29722e2ac1c19be8598bd0678b12315a72dd725bf7d04b5aaff 90385562008867fe75a5d37bc0968f04f5c2d745ce2a2b76093731506a55bedd
hub_routes/dynamis_billing.py 2873db5e7cf2219a52dd28484d48c233f02ea9f202da575c69d981cc722c99f2 0282d1a0244b5dead3ae6fc9355f814319f031e7c1bcf7debcdefd52063cb976"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
if [ "${1:-}" = rollback ]; then rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK to $OLD" || log "ROLLBACK: health did not answer"; exit; fi
pid="$(systemctl show $U -p MainPID --value)"
[ "$(tr '\0' ' ' < /proc/$pid/cmdline | cut -d' ' -f1)" = "$OLD/bin/python" ] || { log "the service does not run $OLD; not switching"; exit 1; }
while read -r f pre new; do
  [ "$(sha256sum "$OLD/$SP/$f" | cut -c1-64)" = "$pre" ] || { log "$f is not the version the change was made from"; exit 1; }
  [ "$(sha256sum "$D/r6/tree/app/aimarket_hub/$f" | cut -c1-64)" = "$new" ] || { log "the kit's $f is not the expected file"; exit 1; }
done <<< "$FILES"
if [ ! -d "$NEWV" ]; then
  cp -a "$OLD" "$NEWV"
  ! grep -rl "$OLD" "$NEWV"/lib/python3.12/site-packages/*.pth "$NEWV"/pyvenv.cfg 2>/dev/null | grep -q . || { log "the venv copy still points at the old venv (.pth or pyvenv.cfg)"; exit 1; }
  while read -r f pre new; do
    install -m 644 -o "$(stat -c %u "$OLD/$SP/$f")" -g "$(stat -c %g "$OLD/$SP/$f")" "$D/r6/tree/app/aimarket_hub/$f" "$NEWV/$SP/$f"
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
printf '[Service]\nEnvironment="AIMARKET_DID_WEB_AT_ORIGIN=1"\nExecStart=\nExecStart=%s/bin/python -m aimarket_hub serve\n' "$NEWV" > "$DROP"
systemctl daemon-reload; log "restart"; systemctl restart $U
if wait_health; then
  pid="$(systemctl show $U -p MainPID --value)"
  log "SWITCH-OK pid=$pid exe=$(tr '\0' ' ' < /proc/$pid/cmdline | cut -c1-90) health=$(curl -s -m 5 $H | cut -c1-120)"
else
  log "health did not answer; rolling back"; rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1
fi
