#!/usr/bin/env bash
set -euo pipefail
umask 077
cd /root/argus
release=releases/personal-search-20261202
before=aicom-model-usage:argus-attested-20261122-v1
after=argus-private:search-system-20261202
test "$(docker inspect -f '{{.Config.Image}}' argus)" = "$before"
test "$(docker inspect -f '{{.State.Health.Status}}' argus)" = healthy
docker exec -i -w /app argus node --input-type=module - <<'NODE'
import { join } from "node:path";
import { loadConfig } from "./dist/config.js";
import { readPrivateCheckoutFile } from "./dist/checkout/itch-purchase.js";
const dir = loadConfig().config.stateDir;
const finished = { "hudson-link-purchase.json": ["delivered"], "itch-icon-purchase.json": ["delivered", "manual_delivered"] };
for (const [file, done] of Object.entries(finished)) {
  try {
    const row = JSON.parse(readPrivateCheckoutFile(join(dir, file), 4096));
    if (row.v !== 1 || !done.includes(row.stage)) throw new Error(`${file}: purchase in progress (${row.stage}); not switching.`);
  } catch (error) { if (error.code !== "ENOENT") throw error; }
}
NODE

base=docker-compose.yml
roster=docker-compose.roster.yml
previous="$release/roster-before.yaml"
if [[ -f "$previous" ]]; then cmp -s "$roster" "$previous"; else cp -p "$roster" "$previous"; fi
chmod 600 "$previous"
printf 'services:\n  argus:\n    image: %s\n' "$before" > "$release/previous-image.yaml"
compose=(docker compose --project-directory "$PWD" -f "$base" -f "$roster")
rollback() {
  cp -p "$previous" "$roster"
  "${compose[@]}" -f "$release/previous-image.yaml" up -d --no-build --no-deps argus
}
python3 - "$roster" "aicom-security:argus-0.6.2-20261121" "$after" <<'PYTHON'
import os,re,sys,yaml
from pathlib import Path
p=Path(sys.argv[1])
s=p.read_text()
a=yaml.safe_load(s)
assert list(a['services'])==['argus']
assert a['services']['argus']['image']==sys.argv[2]
assert 'search-private' not in a['networks']
s,n=re.subn(r'(?m)^(    image: )'+re.escape(sys.argv[2])+r'(?=\s|$)',lambda m:m[1]+sys.argv[3],s)
assert n==1
for key,line in [('environment','      ARGUS_METIS_SEARCH_URL: http://metis-search:8789/search'),('networks','      search-private: {}')]:
 s,n=re.subn('(?m)^    '+key+': *$',lambda m:m[0]+'\n'+line,s,count=1)
 assert n==1
s=s.replace('\nnetworks:', """
  metis-search:
    image: argus-web-public:metis-hardened-20261202
    networks: [search-private, search-egress]
    read_only: true
    cap_drop: [ALL]
    security_opt: [no-new-privileges:true]
    init: true
    mem_limit: 192m
    restart: unless-stopped

networks:
  search-private:
    internal: true
  search-egress: {}""",1)
new=yaml.safe_load(s)
assert 'metis-search' in new['services']
assert new['services']['argus']['environment']['ARGUS_METIS_SEARCH_URL'].endswith('/search')
tmp=p.with_suffix('.search-candidate')
tmp.write_text(s);tmp.chmod(p.stat().st_mode & 0o777);os.replace(tmp,p)
PYTHON
trap rollback ERR
"${compose[@]}" config --quiet
"${compose[@]}" up -d --no-build --no-deps metis-search
"${compose[@]}" up -d --no-build --no-deps --wait --wait-timeout 90 argus
docker exec argus node --input-type=module -e '
import { buildMetisSearch } from "./dist/tools/metis-search.js";
import { Runtime } from "./dist/runtime.js";
import { loadConfig } from "./dist/config.js";
import { createLogger } from "./dist/logger.js";
const log=createLogger("verify","error");
if(!process.env.ARGUS_TELEGRAM_OWNER_ID || !process.env.ARGUS_TELEGRAM_TOKEN)throw Error("Telegram pin not configured");
const runtime=await Runtime.create(loadConfig().config,log);
const tool=runtime.assistantTools().find(t=>t.def.name==="web_search");
if(!tool)throw Error("Search missing");
const result=await tool.run({query:"Hudson Link bus schedule H07 Tarrytown"},{log});
if(!result.ok || !result.data?.sources?.length)throw Error("No search sources");
console.log(JSON.stringify({registered:tool.def.name,sources:result.data.sources.length,ownerPinned:true}));
process.exit(0);'
docker exec argus node -e 'if(require("ws/package.json").version!=="8.23.0")process.exit(1)'
trap - ERR
