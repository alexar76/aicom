import fs from 'node:fs';
import { linkFacets } from '/app/dist/keryx/bluesky.js';
const cfg=JSON.parse(fs.readFileSync(0,'utf8'));
const account='alexar76.bsky.social';
const collection='app.bsky.feed.post';
const service='https://bsky.social';
const seg=[...new Intl.Segmenter('en',{granularity:'grapheme'}).segment(cfg.text)];
const facets=linkFacets(cfg.text);
if(!/^[234567abcdefghij][234567abcdefghijklmnopqrstuvwxyz]{12}$/.test(cfg.rkey)||
   !Number.isFinite(Date.parse(cfg.at))||facets.length!==1||seg.length>300||
   !facets[0].features[0].uri.startsWith('https://modelmarket.dev/services/')||
   !cfg.alt||Buffer.from(cfg.image,'base64').length>1000000) throw Error('Invalid scheduled post');
if(process.argv.includes('--dry-run')){
 console.log(JSON.stringify({rkey:cfg.rkey,graphemes:seg.length,when:cfg.at,link:facets[0].features[0].uri}));
 process.exit(0);
}
if(Date.now()<Date.parse(cfg.at)||process.env.BLUESKY_IDENTIFIER!==account||!process.env.BLUESKY_APP_PASSWORD)
 throw Error('Publication time or account mismatch');
async function req(method,area,body,token,contentType='application/json'){
 const headers={};
 if(token) headers.Authorization='Bearer '+token;
 if(body!==null) headers['Content-Type']=contentType;
 return fetch(service+'/xrpc/'+area,{method,headers,body,signal:AbortSignal.timeout(18000)});
}
async function ok(r,step){
 if(!r.ok)throw Error(step+' HTTP '+r.status);
 return r.json();
}
const session=await ok(await req('POST','com.atproto.server.createSession',
 JSON.stringify({identifier:account,password:process.env.BLUESKY_APP_PASSWORD}),null),'Sign in');
if(session.handle!==account||session.did!=='did:plc:u63726gke7rdfrsrtuz3hqzd')throw Error('Incorrect AT Protocol account');
const token=session.accessJwt,repo=session.did;
const query=new URLSearchParams({repo,collection,rkey:cfg.rkey});
const canonical='https://bsky.app/profile/'+account+'/post/'+cfg.rkey;
async function get(){
 const q=await req('GET','com.atproto.repo.getRecord?'+query,null,token);
 if(q.ok)return q.json();
 const body=await q.json().catch(()=>({}));
 if((q.status===400||q.status===404)&&body.error==='RecordNotFound')return null;
 throw Error('Lookup HTTP '+q.status);
}
let current=await get();
if(current){
 if(current.value?.text!==cfg.text)throw Error('Record key in use for different text');
 console.log(JSON.stringify({alreadyPublished:true,url:canonical,cid:current.cid}));
 process.exit(0);
}
const preview=await fetch(facets[0].features[0].uri,{method:'HEAD',signal:AbortSignal.timeout(12000)});
if(!preview.ok)throw Error('Landing HTTP '+preview.status);
const {blob}=await ok(await req('POST','com.atproto.repo.uploadBlob',Buffer.from(cfg.image,'base64'),token,'image/png'),'Image upload');
const record={$type:collection,text:cfg.text,createdAt:new Date().toISOString(),langs:['en'],facets,
 embed:{$type:'app.bsky.embed.images',images:[{image:blob,alt:cfg.alt,aspectRatio:{width:1640,height:1360}}]}};
const written=await ok(await req('POST','com.atproto.repo.createRecord',JSON.stringify({repo,collection,rkey:cfg.rkey,record}),token),'Publish');
current=await get();
if(current?.cid!==written.cid||current.value?.text!==cfg.text)throw Error('Read-back has not confirmed the scheduled post');
console.log(JSON.stringify({published:true,url:canonical,cid:written.cid}));
