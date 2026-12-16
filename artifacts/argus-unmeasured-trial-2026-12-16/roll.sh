set -eu
# ARGUS on attested: an offer refused only on a guessed speed gets a first try when nothing else qualifies
# (main 670f7f84d). Overlay FROM the running image; no config change.
cd /root/argus
release=/root/argus/releases/unmeasured-trial-670f7f8
old=argus-private:deepseek-fallback-1672972
new=argus-private:unmeasured-trial-670f7f8
test "$(docker inspect --format '{{.Config.Image}}' argus)" = "$old"
docker exec -i argus sha256sum -c - < "$release/previous.sha"
docker build -q -t "$new" "$release"
docker exec -i argus node --input-type=module <<'JS'
import assert from "node:assert/strict";
import {join} from "node:path";
import {loadConfig} from "/app/dist/config.js";
import {readPrivateCheckoutFile} from "/app/dist/checkout/itch-purchase.js";
const {config}=loadConfig();
for(const [file,terminal] of [["hudson-link-purchase.json",["delivered"]],["itch-icon-purchase.json",["delivered","manual_delivered"]]]) {
  let record;
  try { record=JSON.parse(readPrivateCheckoutFile(join(config.stateDir,file),4096)); }
  catch(error) { if(error.code==="ENOENT") continue; throw error; }
  assert(terminal.includes(record.stage),"checkout active");
}
JS
cp -p docker-compose.roster.yml "$release/docker-compose.previous.yml"
python3 - "$old" "$new" <<'PY'
import os,re,sys
from pathlib import Path
p=Path("docker-compose.roster.yml")
text,n=re.subn(r"(?m)^([ \t]+image:[ \t]*)"+re.escape(sys.argv[1])+r"(?=[ \t]*(?:#|$))",lambda m:m[1]+sys.argv[2],p.read_text())
assert n==1
tmp=p.with_name(p.name+".trial-pending")
with tmp.open("x") as out: out.write(text)
st=p.stat(); os.chown(tmp,st.st_uid,st.st_gid); tmp.chmod(st.st_mode & 0o777); tmp.replace(p)
PY
compose() { docker compose -f docker-compose.yml -f docker-compose.roster.yml "$@"; }
verify() {
  test "$(docker inspect --format '{{.Config.Image}}' argus)" = "$new" || return
  docker exec -i argus node --input-type=module <<'JS'
import assert from "node:assert/strict";
import {loadConfig} from "/app/dist/config.js";
import {speedUnmeasured} from "/app/dist/providers/market-selector.js";
const {config}=loadConfig();
assert.equal(typeof speedUnmeasured,"function");
for (const t of ["triage","core","heavy"]) assert.equal(config.models[t].fallback?.ref,"deepseek/deepseek-flash");
const h=await fetch(`http://127.0.0.1:${process.env.ARGUS_HTTP_PORT||8787}/health`,{signal:AbortSignal.timeout(6000)});
const doc=await h.json();
assert(h.ok && doc.model==="dynamis-trusted/auto" && doc.mcp.connected===1 && doc.mcp.blocked===0 && doc.mcp.failed===0);
console.log(JSON.stringify({model:doc.model,mcp:doc.mcp}));
JS
}
if compose config --quiet && compose up -d --force-recreate --no-deps --no-build argus; then
  for delay in 2 2 3 4 5 5 8; do
    if verify; then echo "rolled $new at $(date -u +%H:%M:%SZ)"; exit 0; fi
    sleep "$delay"
  done
fi
echo "verify failed: rolling back" >&2
cp -p "$release/docker-compose.previous.yml" docker-compose.roster.yml
compose up -d --force-recreate --no-deps --no-build argus
exit 1
