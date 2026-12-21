#!/usr/bin/env bash
# indep_r4.sh [build|rollback] — independentai-hub.service onto a copy of its running venv (hub-ard10c-20261221) with
# twelve files of main 22eb3d6b1 (hub 3.25.0). The venv comes from a drop-in that sorts after
# zzzzzzzzzzzzzzzz-hub-ard10c-20261221.conf; rollback removes the drop-in. Migration 081 runs at start.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-ard10c-20261221
NEWV=/opt/independentai/venvs/hub-3250-20261221
DROP=/etc/systemd/system/$U.d/zzzzzzzzzzzzzzzzz-hub-3250-20261221.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
# file  sha256 the running file must have  sha256 of the new file
FILES="__init__.py 2d9b20382966b3efd339ba6cdab87959b9ea33434373fd9cdd137e4de85d9d9a 12c11096e82fe5533381da3c46c5005f11458b24912cb1303a87470c3506d87f
models.py fb5d77c440437478d9e5ee7d13939eda1cc4f3c258919ec6d285f066383b9ed0 2a3a0e4584411645097ce2b7f7118581a7f81c6552d2d5a303cf2d4a77bf7f17
migrations.py 160059961d89e262cb09bd99b4713af93b161f8088030321b288b01566ed7c10 836fe4e8ccb8a6e187151626994592733f00fed6778a3113ea7c43c152b93d2e
database.py f2f045aaeb3d7cd12c910b2de0f5b5d110933b4fbc697ec539407e78bec1055f d8382029e8650b34e75e21c541af559d0a7586762b27cadc270418121191daaa
publish.py 790300a660b50b8d7ee97c12a68766543dae023620142c647cfbec70b12a5871 a38df31917064c9228a48175d0714e7286545100f7759fd367ef7e4064c97d0e
crawler.py 74c6f1775d8f80b3dd5a52c9dcba98fc410c83ec4de1d1741eb4d3f6a2203ad3 e8db8b17393b21d4ff50cb8327d596d11272f63246d581b10974a682abdd9050
hub_routes/catalog.py 1039d1d7e502352d2ad64daf62ea3ffefee2e5b91e1be4290ef339d71cf23b6a 7fb89bc4707d73eccd2eea594d77d74064568f39e15a540d2d1222176356bf7c
ard.py 06fe438a11ef57ff7c07596cf636d504c2d774a6341ca07fd14338064df00456 553e438ff2e08496231e3869c9c97f9ee8bca295e69e80f3d2d2075bb1593a93
ai_catalog.py 42370b5749eca7b0df17becd6b87ea70a7be93ea7878ec104e853f84e97899ef aae4a5cb0249e78638c593bf0a62e4c68dd29ae782dedfa0b2e05f2b5ffad09b
hub_routes/ai_catalog.py 83a93196e30bc42f285efd8a930b623958dc3aa3569f5c9b873e9f54f3c642e6 40601ce90c87ba0deaf103ca87862fe7e012d436e03ec0d0941c83e5509b90a4
tutu_esim.py 0648139a2878e95d39fecd7ec1d590462ec42eb98e4fb8f27eef24b8475a0add 613390d4524aafc785bcf50a6dc35a6425178b64d2fce6eff6f29ab1040fb7ca
atli_esim.py 5ec88389499459ea64c429f3667d0f7bb5821a3d515b43bebf61da642887f2b0 477819728fd9d74403a171024e4866abf7ed45544d1c6e5c5e1f3f4dcb56df30"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
if [ "${1:-}" = rollback ]; then rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK to $OLD" || log "ROLLBACK: health did not answer"; exit; fi
pid="$(systemctl show $U -p MainPID --value)"
[ "$(tr '\0' ' ' < /proc/$pid/cmdline | cut -d' ' -f1)" = "$OLD/bin/python" ] || { log "the service does not run $OLD; not switching"; exit 1; }
while read -r f pre new; do
  [ "$(sha256sum "$OLD/$SP/$f" | cut -c1-64)" = "$pre" ] || { log "$f is not the version the change was made from"; exit 1; }
  [ "$(sha256sum "$D/r4/tree/app/aimarket_hub/$f" | cut -c1-64)" = "$new" ] || { log "the kit's $f is not the expected file"; exit 1; }
done <<< "$FILES"
if [ ! -d "$NEWV" ]; then
  cp -a "$OLD" "$NEWV"
  ! grep -rl "$OLD" "$NEWV"/lib/python3.12/site-packages/*.pth "$NEWV"/pyvenv.cfg 2>/dev/null | grep -q . || { log "the venv copy still points at the old venv (.pth or pyvenv.cfg)"; exit 1; }
  while read -r f pre new; do
    install -m 644 -o "$(stat -c %u "$OLD/$SP/$f")" -g "$(stat -c %g "$OLD/$SP/$f")" "$D/r4/tree/app/aimarket_hub/$f" "$NEWV/$SP/$f"
  done <<< "$FILES"
fi
while read -r f pre new; do
  [ "$(sha256sum "$NEWV/$SP/$f" | cut -c1-64)" = "$new" ] || { log "the new venv does not hold the new $f"; exit 1; }
done <<< "$FILES"
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = 12 ] || { log "the venvs differ in other than the twelve files"; diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | head -5; exit 1; }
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
