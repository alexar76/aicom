set -eu
# ARGUS on attested: DeepSeek takes a model step that DYNAMIS cannot (main 167297208). Overlay FROM the running image:
# providers/router.js + providers/model-fallback.js from main, and the running core/agent.js with one meter line.
cd /root/argus
release=/root/argus/releases/deepseek-fallback-1672972
old=argus-private:pack-credit-994f5047d
new=argus-private:deepseek-fallback-1672972
stamp=$(date -u +%Y%m%dT%H%M%SZ)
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
cp -p argus.config.json "$release/argus.config.previous.json"
cp -p argus.config.json "argus.config.json.before-deepseek-fallback-$stamp"
python3 - "$old" "$new" <<'PY'
import json,os,re,sys
from pathlib import Path
def replace(p, text):
    tmp=p.with_name(p.name+".fallback-pending")
    with tmp.open("x") as out: out.write(text)
    st=p.stat(); os.chown(tmp,st.st_uid,st.st_gid); tmp.chmod(st.st_mode & 0o777); tmp.replace(p)
p=Path("docker-compose.roster.yml")
text,n=re.subn(r"(?m)^([ \t]+image:[ \t]*)"+re.escape(sys.argv[1])+r"(?=[ \t]*(?:#|$))",lambda m:m[1]+sys.argv[2],p.read_text())
assert n==1
replace(p,text)
c=Path("argus.config.json"); cfg=json.loads(c.read_text())
assert not any(x.get("id")=="deepseek" for x in cfg["providers"])
cfg["providers"].append({"id":"deepseek","kind":"openai","baseUrl":"https://api.deepseek.com/v1","apiKeyEnv":"DEEPSEEK_API_KEY"})
# DeepSeek deepseek-flash peak prices, api-docs.deepseek.com 2026-12-14 (off-peak is half).
fb={"ref":"deepseek/deepseek-flash","pricing":{"inputPerM":0.3,"cachedInputPerM":0.006,"outputPerM":1.2}}
for tier in ("triage","core","heavy"):
    assert cfg["models"][tier]["ref"]=="dynamis-trusted/auto"
    cfg["models"][tier]["fallback"]=fb
replace(c,json.dumps(cfg,indent=2,ensure_ascii=False)+"\n")
PY
compose() { docker compose -f docker-compose.yml -f docker-compose.roster.yml "$@"; }
verify() {
  test "$(docker inspect --format '{{.Config.Image}}' argus)" = "$new" || return
  docker exec -i argus node --input-type=module <<'JS'
import assert from "node:assert/strict";
import {loadConfig} from "/app/dist/config.js";
import {ProviderRouter} from "/app/dist/providers/router.js";
const {config}=loadConfig();
for (const t of ["triage","core","heavy"]) assert.equal(config.models[t].fallback?.ref,"deepseek/deepseek-flash");
const quiet={debug(){},info(){},warn(){},error(){}};
assert(new ProviderRouter(config,quiet).list().includes("deepseek"),"deepseek provider not ready");
const h=await fetch(`http://127.0.0.1:${process.env.ARGUS_HTTP_PORT||8787}/health`,{signal:AbortSignal.timeout(6000)});
const doc=await h.json();
assert(h.ok && doc.model==="dynamis-trusted/auto" && doc.mcp.connected===1 && doc.mcp.blocked===0 && doc.mcp.failed===0);
console.log(JSON.stringify({model:doc.model,mcp:doc.mcp,fallback:config.models.core.fallback.ref}));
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
cp -p "$release/argus.config.previous.json" argus.config.json
compose up -d --force-recreate --no-deps --no-build argus
exit 1
