#!/usr/bin/env bash
# indep_bindpay.sh [build|rollback] — independentai-hub.service onto a copy of its running 3.22.9 venv with the seven
# files of hub 3.23.0 (receipt binding version 2 names the buyer's x402 payment, spec §7.3.9, 2026-12-14). The venv
# is selected by a drop-in that sorts after zzzzzzzzz-wallet-kova.conf; rollback removes the drop-in.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-3229-d6371264a-20261213
NEWV=/opt/independentai/venvs/hub-3230-bindpay-20261214
DROP=/etc/systemd/system/$U.d/zzzzzzzzzz-hub3230-bindpay-20261214.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
# file  sha256 the running file must have  sha256 of the new file
FILES="receipt_binding.py e09ffac2d4fa763ac76cf7d7932737b45e04edccf3460ef93b9c3d9df53b4817 ee90954c269af62d1323e382b66a5e1856ff80c7122bf33cb5dd5c6c7e7e4fdc
hub_routes/invoke.py 40cb335dd46dd4d9cb68a9731f9261dd99e9bf8fbf796d07dba4233f9c5c648a 4141cd8313cc25fbce81db647ab5f419e3e648134ee31a6f218240a2687b8155
hub_routes/invoke_parts/local_admission.py f5691e90da2bed25833e2700150174bdcf70ff991e58455c90563b333373b5e0 82d2d01594ccdee1efdb2777963b9ddd3b9cc674f76b1bdc8d1c694bf3ca9443
hub_routes/invoke_parts/federated_admission.py 61649103e2399b791d121bf1ae33276242d9fc27f23247200193ed658d8f13c8 10ee166a5cce3f4b57c59869db0f0af1f5f1ab9411c9bafc5c131bb1620963bf
api_models.py 603b2420e7400fe5a96370bec26f9c8da431c9c844e893d9bc40f65af0b82a33 b6179f119c0ad8083e69859a831e9a9bc4f7636d9e0f8211c4fbcdd3264c7c9d
hub_routes/verification.py 38bf355f5b992d56538e7f0e2dab69e126499cfdc927346e960f56a640884ef5 9eed492014d290429412d38858c0c4cff20c4f8d0960a22c4d4988c591f5d01b
__init__.py 69ef66b69352e1237f68dfac789e676604f314e5b60e0e5cecba27f12f52876c 67f089586f97525b2f52fea657c862340bfd38026621075f9740bec0e3ecad1f"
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
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = 7 ] || { log "the venvs differ in other than the seven files"; diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | head -5; exit 1; }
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
