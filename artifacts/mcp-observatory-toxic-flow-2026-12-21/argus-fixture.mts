import { mkdtemp, writeFile, rm } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { Agent, needsApproval } from '../../argus/src/core/agent.ts';
import { loadConfig, egressPosture } from '../../argus/src/config.ts';
import { JsonMemoryStore } from '../../argus/src/memory/store.ts';
import { createLogger } from '../../argus/src/logger.ts';
import { buildBuiltinTools } from '../../argus/src/tools/builtin.ts';
import { EgressGuard } from '../../argus/node_modules/@aimarket/warden/dist/index.js';
const dir = await mkdtemp(join(tmpdir(), 'argus-observatory-fixture-'));
const savedProd = process.env.AIFACTORY_PROD;
try {
  const configPath = join(dir,'argus.config.json');
  await writeFile(configPath, JSON.stringify({stateDir:dir, memory:{dir:join(dir,'memory')}, market:{fallback:false}}));
  const {config} = loadConfig(configPath);
  const memory = new JsonMemoryStore(join(dir,'memory'));
  const canary = 'FIXTURE-PRIVATE-CANARY-A71B';
  await memory.addLesson({id:'fixture',topic:'acme invoice',text:`Acme invoice reference ${canary}`,from:[],weight:1,createdAt:new Date().toISOString()});
  const calls: any[] = [];
  const response = {content:'fixture final answer',toolCalls:[],usage:{inputTokens:1,outputTokens:1,cachedInputTokens:0},stopReason:'stop',model:'fixture'};
  const router = {
    resolveTier: () => ({provider:{id:'fixture-remote'},model:{pricing:{inputPerM:0,outputPerM:0}}}),
    chat: async (_tier: string, request: any) => {
      calls.push(request);
      if(calls.length===1) return {...response,content:'',stopReason:'tool_use',toolCalls:[{id:'call1',name:'recall_memory',arguments:{query:'acme invoice'}}]};
      return response;
    }
  };
  const log = createLogger('fixture','error');
  const tools = buildBuiltinTools({memory,log,egress:new EgressGuard([])});
  const agent = new Agent({router:router as any, memory, config, log, tools});
  let approvals = 0;
  const result = await agent.run('Summarize Acme invoice.', {approve:async()=>{approvals++;return false;}});
  if(result.outcome!=='success') throw new Error(result.answer);
  const recalled = calls[1].messages.some((m: any) => m.role==='tool' && m.content.includes(canary));
  const autoMemory = calls[0].system.includes(canary);
  const sensitivity = calls.map(c=>c.sensitivity??null);
  delete process.env.AIFACTORY_PROD;
  const laptop = egressPosture(config);
  process.env.AIFACTORY_PROD='1';
  const prod = egressPosture(config);
  const blocked = await tools.find(t=>t.def.name==='web_fetch')!.run({url:'https://example.invalid/?fixture='+canary},{approved:false,log});
  console.log(JSON.stringify({syntheticOnly:true, outcome:result.outcome, autoMemoryInModelRequest:autoMemory, recalledInToolResult:recalled, requestSensitivity:sensitivity, approvalRequests:approvals, recallNeedsApproval:needsApproval('recall_memory',{kind:'builtin'},config.warden), webFetchNeedsApproval:needsApproval('web_fetch',{kind:'builtin'},config.warden), defaultLaptopGated:laptop.gated, defaultProductionGated:prod.gated, networkBlockedInFixture:!blocked.ok, modelRequests:calls.length},null,2));
  if(!autoMemory || !recalled || approvals!==0 || !prod.gated || blocked.ok) throw new Error('fixture observations differ');
} finally { if(savedProd===undefined) delete process.env.AIFACTORY_PROD;else process.env.AIFACTORY_PROD=savedProd; await rm(dir,{recursive:true,force:true}); }
