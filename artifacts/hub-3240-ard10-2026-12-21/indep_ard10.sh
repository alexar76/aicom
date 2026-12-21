#!/usr/bin/env bash
# indep_ard10.sh [build|rollback] — independentai-hub.service onto a copy of its running venv (hub-poolleak-20261221,
# 3.23.3) with six files of main f0a120e1a (hub 3.24.0: ARD 1.0).
# The venv comes from a drop-in that sorts after zzzzzzzzzzzzz-hub-poolleak-20261221.conf (earlier drop-ins keep
# setting AIMARKET_MARKET_OWN_SELLERS); rollback removes the drop-in.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-poolleak-20261221
NEWV=/opt/independentai/venvs/hub-ard10-20261221
DROP=/etc/systemd/system/$U.d/zzzzzzzzzzzzzz-hub-ard10-20261221.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
# file  sha256 the running file must have  sha256 of the new file
FILES="ard.py b5ef8cee17ccdd56d45e164d8fae8c17701e9666f5d5a08388441cb45d4d7ffb c378f935ab41473b275a198c62290f0f182cc4a2ceaca23e15ff26249581f23b
hub_routes/ard.py 8659b84ba673bc9b9fae6d4688a6fb96b981212219d4cf04ecf5abf7ac63e5e2 0aeb521281e07fc948e5930f8fea272ddf37af21e51544eeeb758c43a270748f
ai_catalog.py 07020dbdca7611b584a5c79a9a2254acd98342333a37fbc54d1071ea7cfd327f fe6fe57211628567519e5e6d3b29b83892c5a98e7e5aad17d7241519e84ebd51
api.py c200e283f0c2f15b1cc86632abce8782c57bfabee7c36ffab539b7f23994a28b e844cbeba8ec1b5dc84a83cd455cfe06134e06cf6e4b2bada1de0ebd0612752d
static/ai-catalog/profiles/did-web-eddsa-v1.md a8374373979347a156062b8b86d69c122704384655b5ae787d0e56c132880906 0334e94c12618a70ffe1ab2491cc2c41dc4d400eeed2323c76090eee0f446aeb
__init__.py baac4ffc142e4a2eba55c25e847b93b5ab4dba43579cbd63be47b272715bc121 2d9b20382966b3efd339ba6cdab87959b9ea33434373fd9cdd137e4de85d9d9a"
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
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = 6 ] || { log "the venvs differ in other than the six files"; diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | head -5; exit 1; }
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
