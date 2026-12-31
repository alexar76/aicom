// One product page per shop: prices in the JSON-LD of the HTML the server sent, against prices a person sees in the same load.
const {chromium}=require('playwright'),fs=require('fs');
const UA='Mozilla/5.0 (compatible; price-markup-check/1.0)';
function num(v){ if(typeof v==='number')return v; if(typeof v!=='string')return NaN; let s=v.replace(/[^\d.,]/g,''); if(!s)return NaN;
  const c=s.lastIndexOf(','),d=s.lastIndexOf('.'); 
  if(c>-1&&d>-1) s=c>d?s.replace(/\./g,'').replace(',','.'):s.replace(/,/g,'');
  else if(c>-1) s=(s.match(/,/g).length>1||/,\d{3}$/.test(s))?s.replace(/,/g,''):s.replace(',','.');
  else if(d>-1&&s.match(/\./g).length>1) s=s.replace(/\./g,'');
  return parseFloat(s);}
function offers(html){ const out=[]; let bad=0;
  const add=(o,k,cur)=>{ for(const f of ['price','lowPrice','highPrice']) if(o[f]!=null&&o[f]!==''){const n=num(o[f]); if(!isNaN(n)) out.push({kind:k,field:f,raw:String(o[f]).slice(0,30),value:n,currency:o.priceCurrency||cur||null})} };
  const offer=(o,cur)=>{ if(Array.isArray(o)) return o.forEach(x=>offer(x,cur)); if(!o||typeof o!=='object')return; cur=o.priceCurrency||cur; add(o,'offer',cur);
    for(const s of [].concat(o.priceSpecification||[])) if(s&&typeof s==='object') add(s,/ListPrice|StrikethroughPrice|SRP|MSRP/.test(String(s.priceType||''))?'list':'spec',cur); if(o.offers) offer(o.offers,cur)};
  const walk=(v,depth)=>{ if(Array.isArray(v)) return v.forEach(x=>walk(x,depth)); if(!v||typeof v!=='object')return;
    const t=[].concat(v['@type']||[]); if(t.includes('Product')||t.includes('ProductGroup')){ if(v.offers) offer(v.offers); if(v.hasVariant) walk(v.hasVariant,depth+1); return }
    if(depth<4) for(const k of ['@graph','mainEntity','itemListElement','item']) if(v[k]) walk(v[k],depth+1)};
  for(const m of html.matchAll(/<script[^>]*application\/ld\+json[^>]*>([\s\S]*?)<\/script>/gi)){ let t=m[1].trim().replace(/^<!--|-->$|^\/\/<!\[CDATA\[|\/\/\]\]>$/g,'');
    try{walk(JSON.parse(t),0)}catch{ try{walk(JSON.parse(t.replace(/[\u0000-\u001f]+/g,' ')),0)}catch{bad++} } }
  return {out,bad}}
function inPage(){ // every visible text run with a digit, open shadow roots included
  const CUR=/[$€£¥₽₴₹₺₩₫₪฿₱₦₸₾₮₡₲]|(?<!\p{L})(USD|EUR|EURO?S?|GBP|CHF|PLN|CZK|SEK|NOK|DKK|HUF|RON|BGN|TRY|UAH|RUB|KZT|INR|JPY|CNY|KRW|AUD|CAD|NZD|SGD|HKD|MXN|BRL|ARS|CLP|COP|PEN|ZAR|AED|SAR|ILS|THB|IDR|MYR|PHP|VND|TWD|EGP|MAD|DH|DHS|TND|DT|DZD|NGN|KES|KSH|PKR|BDT|LKR|NPR|RSD|MDL|GEL|AMD|BYN|XOF|XAF|F?CFA|QAR|KWD|KD|BHD|OMR|JOD|JD|GHS|UGX|TZS|IRT|IQD|BAM|KM|zł|Kč|kr|Ft|lei|лв|руб\p{L}*|р|грн|сум|сом|Rs|R\$|TL|RM|Rp|тг|ден|дин|din|NT|Bs|S\/|Lt)(?!\p{L})|[円元원บ]|đ|د\.|ر\.س|ریال|تومان|درهم|ج\.م/iu;
  const seen=[],text=[]; const vis=e=>{const r=e.getBoundingClientRect(),s=getComputedStyle(e);return r.width>0&&r.height>0&&s.visibility!=='hidden'&&+s.opacity>0.05};
  const roots=[document]; for(let i=0;i<roots.length;i++) for(const e of roots[i].querySelectorAll('*')) if(e.shadowRoot) roots.push(e.shadowRoot);
  for(const r of roots){ text.push(r===document?document.body.innerText:[...r.children].map(e=>e.innerText||'').join('\n'));
    for(const e of r.querySelectorAll('*')){ if(/^(SCRIPT|STYLE|NOSCRIPT|OPTION|TEMPLATE)$/.test(e.tagName))continue; let t=(e.innerText||'').replace(/\s+/g,' ').trim();
      if(t&&/\d/.test(t)&&CUR.test(t)&&[...e.querySelectorAll('*')].some(c=>{const x=c.innerText||'';return /\d/.test(x)&&CUR.test(x)})) t=[...e.childNodes].filter(n=>n.nodeType===3).map(n=>n.data).join(' ').replace(/\s+/g,' ').trim();
      if(!t||t.length>45||!/\d/.test(t)||!CUR.test(t)||!vis(e))continue; 
      let struck=false,p=e; for(let k=0;p&&k<4;k++,p=p.parentElement){ if(/^(DEL|S|STRIKE)$/.test(p.tagName)||/line-through/.test(getComputedStyle(p).textDecorationLine))struck=true }
      const b=e.getBoundingClientRect(); let fs=parseFloat(getComputedStyle(e).fontSize); for(const c of e.querySelectorAll('*')) if(/\d/.test(c.textContent)) fs=Math.max(fs,parseFloat(getComputedStyle(c).fontSize));
      seen.push({t,struck,size:fs,x:Math.round(b.x),y:Math.round(b.y+scrollY)}) } }
  for(const i of document.querySelectorAll('input,select')) if(vis(i)) text.push(i.tagName==='SELECT'?[...i.options].map(o=>o.text).join('\n'):i.value||'');
  const h=[...document.querySelectorAll('h1')].filter(vis)[0];
  return {seen:seen.slice(0,400),text:text.join('\n').slice(0,300000),h1:h?{t:h.innerText.slice(0,120),y:Math.round(h.getBoundingClientRect().y+scrollY)}:null,title:document.title,final:location.href,lang:document.documentElement.lang}}
function tokens(t){ const s=new Set(); for(const m of t.replace(/[\u00a0\u202f\u2009']/g,' ').matchAll(/\d[\d.,]*(?: \d{3}(?!\d)[\d.,]*)*(?:[\s,.]+\d{2}(?!\d))?/g)){ const w=m[0]; for(const p of [w,w.replace(/ /g,''),...w.split(' '),w.replace(/\s+(\d{2})$/,'.$1').replace(/ /g,'')]){ const n=num(p); if(!isNaN(n))s.add(n); const alt=parseFloat(p.replace(/[.,](?=\d{3}(\D|$))/g,'').replace(',','.')); if(!isNaN(alt))s.add(alt);
   if(/^\d{3,}$/.test(p)) s.add(+p/100)}} return s} // /100: cents set as superscript are glued to the units
const near=(a,b)=>Math.abs(a-b)<=Math.max(0.011,Math.min(a,b)*0.0015)||(Math.abs(a-b)<1&&(Math.round(a)===b||Math.floor(a)===b||Math.ceil(a)===b||Math.round(b)===a));
function judge(of,pg){ const T=[...tokens(pg.text)]; const vals=[...new Set(of.map(o=>o.value))]; const priced=pg.seen.filter(s=>[...tokens(s.t)].some(n=>n>0));
  const found=vals.filter(v=>T.some(n=>near(n,v)));
  // the price a person takes for the main one: biggest type, not struck through, close to the title
  const y=pg.h1?pg.h1.y:300; const c=priced.filter(s=>!s.struck&&s.y>=y-500&&s.y<=y+1100).sort((a,b)=>b.size-a.size||a.y-b.y); const main=c[0]||null;
  const mt=main?[...tokens(main.t)]:[]; const mainOk=main?vals.some(v=>mt.some(n=>near(n,v))):null;
  return {vals,found,visible:priced.length,main:main&&main.t,mainOk,verdict:!priced.length&&!found.some(v=>v>=10&&String(v).length>2)?'no visible price':!priced.length?'match':!found.length?'absent':mainOk?'match':'other'}}
module.exports={num,offers,inPage,tokens,near,judge,UA};
if(require.main===module)(async()=>{ const [,,src,out,from,to,conc='5']=process.argv; const L=JSON.parse(fs.readFileSync(src)).filter(x=>!x.pre||x.pre==='ok').slice(+from,+to);
  const b=await chromium.launch(); const res=[]; let i=0; const t0=Date.now();
  await Promise.all(Array.from({length:+conc},async()=>{ while(i<L.length){ const x=L[i++]; const r={...x,at:new Date().toISOString()}; let c;
    try{ c=await b.newContext({userAgent:UA,locale:'en-US',viewport:{width:1280,height:900}}); const p=await c.newPage(); p.setDefaultTimeout(9000); p.on('dialog',d=>d.dismiss().catch(()=>{}));
      await p.route('**/*',q=>/^(image|media|font)$/.test(q.request().resourceType())||/google-analytics|doubleclick|facebook\.(net|com)|hotjar|clarity\.ms|tiktok/.test(q.request().url())?q.abort():q.continue());
      const resp=await p.goto(x.final||x.url,{waitUntil:'domcontentloaded',timeout:22000}); r.status=resp.status(); const html=await resp.text(); const o=offers(html); r.offers=o.out.slice(0,200); r.badJson=o.bad;
      await p.waitForLoadState('load',{timeout:9000}).catch(()=>{}); await p.waitForTimeout(2500);
      await p.evaluate(()=>{const w=document.createTreeWalker(document.body,NodeFilter.SHOW_TEXT),D='۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩০১২৩৪৫৬৭৮৯';while(w.nextNode()){const n=w.currentNode;if(/[۰-۹٠-٩০-৯]/.test(n.data))n.data=n.data.replace(/[۰-۹٠-٩০-৯]/g,c=>D.indexOf(c)%10).replace(/٬|،/g,',').replace(/٫/g,'.')}}).catch(()=>{});
      const pg=await Promise.race([p.evaluate(inPage),new Promise((_,j)=>setTimeout(()=>j(Error('page too slow')),12000))]); for(const f of p.frames().slice(1,8)) pg.text+='\n'+await Promise.race([f.evaluate(()=>document.body?document.body.innerText.slice(0,20000):''),new Promise(z=>setTimeout(()=>z(''),1500))]).catch(()=>'');
      if(r.status!==200) r.verdict='http '+r.status; else if(!r.offers.length) r.verdict='no price in markup'; else Object.assign(r,judge(r.offers,pg)); r.page={...pg,text:pg.text.slice(0,12000),seen:pg.seen.slice(0,60)};
    }catch(e){ r.verdict='error'; r.error=String(e.message).split('\n')[0].slice(0,120)} if(c) await Promise.race([c.close(),new Promise(z=>setTimeout(z,4000))]).catch(()=>{}); res.push(r); if(res.length%10===0) fs.writeFileSync(out,JSON.stringify(res)) } }));
  fs.writeFileSync(out,JSON.stringify(res)); const n={}; for(const r of res) n[r.verdict]=(n[r.verdict]||0)+1; console.log(res.length,JSON.stringify(n),Math.round((Date.now()-t0)/1000)+' s'); process.exit(0)})();
