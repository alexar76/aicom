import fs from 'node:fs';
import { linkFacets } from '/app/dist/keryx/bluesky.js';
const cfg=JSON.parse(fs.readFileSync(0,'utf8'));
const account='alexar76.bsky.social',collection='app.bsky.feed.post';
const expectedDid='did:plc:u63726gke7rdfrsrtuz3hqzd';
const service='https://bsky.social';
const facets=linkFacets(cfg.text);
const allowed=['https://modelmarket.dev/services/podcast-catalogue?from=bluesky','https://histor.modelmarket.dev/watch?from=bluesky'];
if(!/^[234567abcdefghij][234567abcdefghijklmnopqrstuvwxyz]{12}$/.test(cfg.rkey) || !Number.isFinite(Date.parse(cfg.at)) ||
   [...new Intl.Segmenter('en',{granularity:'grapheme'}).segment(cfg.text)].length>300 ||
   facets.length!==1||!allowed.includes(facets[0].features[0].uri)) throw Error('Invalid campaign record');
if(process.argv.includes('--dry-run')){
 console.log(JSON.stringify({rkey:cfg.rkey,at:cfg.at,uri:facets[0].features[0].uri}));process.exit(0);
}
if(Date.now()<Date.parse(cfg.at)||process.env.BLUESKY_IDENTIFIER!==account||!process.env.BLUESKY_APP_PASSWORD)throw Error('Timing or identity check failed');
const send=async(method,area,body,token)=>{
 const headers={};if(body!==null)headers['Content-Type']='application/json';
 if(token)headers.Authorization='Bearer '+token;
 return fetch(service+'/xrpc/'+area,{method,headers,body,signal:AbortSignal.timeout(16000)});
};
async function ok(r,step){if(!r.ok)throw Error(step+' HTTP '+r.status);return r.json();}
const sess=await ok(await send('POST','com.atproto.server.createSession',JSON.stringify({identifier:account,password:process.env.BLUESKY_APP_PASSWORD}),null),'Session');
if(sess.did!==expectedDid||sess.handle!==account)throw Error('Account mismatch');
const get=async()=>{
 const q=new URLSearchParams({repo:sess.did,collection,rkey:cfg.rkey});
 const r=await send('GET','com.atproto.repo.getRecord?'+q,null,sess.accessJwt);
 if(r.ok)return r.json();
 const body=await r.json().catch(()=>({}));
 if((r.status===400||r.status===404)&&body.error==='RecordNotFound')return null;
 throw Error('Lookup failed '+r.status);
};
const canonical='https://bsky.app/profile/'+account+'/post/';
const verify=(record)=>{
 if(record.value?.text!==cfg.text)throw Error('Record text mismatch');
 console.log(JSON.stringify({url:canonical+record.uri.split('/').pop(),cid:record.cid}));
};
const existing=await get();
if(existing){verify(existing);process.exit(0);}
const list=await ok(await send('GET','com.atproto.repo.listRecords?'+new URLSearchParams({repo:sess.did,collection,limit:'50'}),null,sess.accessJwt),'List prior posts');
const exact=list.records.find(r=>r.value?.text===cfg.text);
if(exact){verify(exact);process.exit(0);}
const link=await fetch(facets[0].features[0].uri,{method:'HEAD',signal:AbortSignal.timeout(15000)});
if(!link.ok)throw Error('Landing HTTP '+link.status);
const record={$type:collection,text:cfg.text,createdAt:new Date().toISOString(),langs:['en'],facets};
const answer=await ok(await send('POST','com.atproto.repo.createRecord',JSON.stringify({repo:sess.did,collection,rkey:cfg.rkey,record}),sess.accessJwt),'Publish');
const committed=await get();
if(!committed||committed.cid!==answer.cid)throw Error('Publication not verified; check before retry');
verify(committed);
