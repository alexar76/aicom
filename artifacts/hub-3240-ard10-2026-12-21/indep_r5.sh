#!/usr/bin/env bash
# indep_r5.sh [build|rollback] — independentai-hub.service onto a copy of its running venv (hub-3250-20261221) with
# eleven files of main f09ecf0ed (hub 3.26.0), and AIMARKET_DID_WEB_AT_ORIGIN=1 (the origin's /.well-known/did.json is
# routed to the hub by nginx, see the README). Drop-in sorts after the 3.25.0 one; rollback removes it.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
U=independentai-hub.service
OLD=/opt/independentai/venvs/hub-3250-20261221
NEWV=/opt/independentai/venvs/hub-3260-20261221
DROP=/etc/systemd/system/$U.d/zzzzzzzzzzzzzzzzzz-hub-3260-20261221.conf
H=http://127.0.0.1:9083/ai-market/v2/health
SP="lib/python3.12/site-packages/aimarket_hub"
# file  sha256 the running file must have  sha256 of the new file
FILES="__init__.py 12c11096e82fe5533381da3c46c5005f11458b24912cb1303a87470c3506d87f 2d98b9a24405f26d0df564731265bd07f99a6ed1166da670da29abe5a352ada1
ai_catalog.py aae4a5cb0249e78638c593bf0a62e4c68dd29ae782dedfa0b2e05f2b5ffad09b 0d73db9008b567cabc315cb539846046306d1ff8991a459be4c74d8095254dbb
ard.py 553e438ff2e08496231e3869c9c97f9ee8bca295e69e80f3d2d2075bb1593a93 432463400e17a89cd39aa452a11eda556808b067ccbceb6f83fbb1d4ef62ed34
cli.py d1d96908960522547e730144791acb0bf3ec4835cc659539c717a813d245069b 4031e4e1743f9a26dd3425ba1b4b72a205040aa97bfc2af9c21a117c6fb1e8ef
crawler.py e8db8b17393b21d4ff50cb8327d596d11272f63246d581b10974a682abdd9050 20325ee30e163ae5b4cb374325896f119fa79c15812984bb126fa9020eb32d1b
database.py d8382029e8650b34e75e21c541af559d0a7586762b27cadc270418121191daaa 1b49d26d455f8d03db3d084104f3934cb8aa1095ecb3c1d224ee598e0a53ca9d
hub_routes/catalog.py 7fb89bc4707d73eccd2eea594d77d74064568f39e15a540d2d1222176356bf7c d9149f453832f2ff264a91e0a6f3526dc3e0bfe397703c357050d7c69ad8f041
hub_routes/supply.py 243f8a0f876c4d7cf0ac98f86fdc843302d59587b50c97db76db592beaf870ea 168a1fa2804adb60438163eedc79e4b0af8e2696e964a511c71797658fc5d5e3
migrations.py 836fe4e8ccb8a6e187151626994592733f00fed6778a3113ea7c43c152b93d2e 8d20e332ac9e8a437353b84a2ff2cd341e743edce1d3574baae683ce22ee62ed
models.py 2a3a0e4584411645097ce2b7f7118581a7f81c6552d2d5a303cf2d4a77bf7f17 5af4638dc9cd71fbe9160ccf6b2c3c326d9991bc3808fbcf5745b5f1878d9953
semantic_search.py 28be9de1d0047d15699767eced61a68a30afddb23a7753cc8fe5609f230ab3c1 277d3dccdf600af058f51bf2bf05c219418dbd63bfb1b02009091f6be214286a"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
if [ "${1:-}" = rollback ]; then rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK to $OLD" || log "ROLLBACK: health did not answer"; exit; fi
pid="$(systemctl show $U -p MainPID --value)"
[ "$(tr '\0' ' ' < /proc/$pid/cmdline | cut -d' ' -f1)" = "$OLD/bin/python" ] || { log "the service does not run $OLD; not switching"; exit 1; }
while read -r f pre new; do
  [ "$(sha256sum "$OLD/$SP/$f" | cut -c1-64)" = "$pre" ] || { log "$f is not the version the change was made from"; exit 1; }
  [ "$(sha256sum "$D/r5/tree/app/aimarket_hub/$f" | cut -c1-64)" = "$new" ] || { log "the kit's $f is not the expected file"; exit 1; }
done <<< "$FILES"
if [ ! -d "$NEWV" ]; then
  cp -a "$OLD" "$NEWV"
  ! grep -rl "$OLD" "$NEWV"/lib/python3.12/site-packages/*.pth "$NEWV"/pyvenv.cfg 2>/dev/null | grep -q . || { log "the venv copy still points at the old venv (.pth or pyvenv.cfg)"; exit 1; }
  while read -r f pre new; do
    install -m 644 -o "$(stat -c %u "$OLD/$SP/$f")" -g "$(stat -c %g "$OLD/$SP/$f")" "$D/r5/tree/app/aimarket_hub/$f" "$NEWV/$SP/$f"
  done <<< "$FILES"
fi
while read -r f pre new; do
  [ "$(sha256sum "$NEWV/$SP/$f" | cut -c1-64)" = "$new" ] || { log "the new venv does not hold the new $f"; exit 1; }
done <<< "$FILES"
[ "$(diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | wc -l)" = 11 ] || { log "the venvs differ in other than the eleven files"; diff -rq "$OLD/$SP" "$NEWV/$SP" -x __pycache__ | head -5; exit 1; }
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
