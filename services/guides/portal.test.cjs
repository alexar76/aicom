// Test every canonical page and language. Never request live quotes, including on Japan.
const {chromium}=require('playwright'),fs=require('fs'),path=require('path'),assert=require('node:assert/strict');
const out=path.resolve(process.argv[2]),live=process.argv.includes('--live'),host='https://modelmarket.dev',base=host+'/services';
const urls=Array.from(fs.readFileSync(out+'/sitemap.xml','utf8').matchAll(/<loc>(.*?)<\/loc>/g),m=>m[1]);
assert.equal(urls.length,296);
(async()=>{
 const browser=await chromium.launch();
 try{
 const p=await browser.newPage({viewport:{width:360,height:800}});
 const errors=[];
 let address;
 p.setDefaultTimeout(10000);
 p.on('pageerror',e=>errors.push([address,String(e)]));
 p.on('console',m=>{if(m.type()==='error')errors.push([address,m.text().slice(0,200)])});
 await p.route('**/*',async r=>{
  const u=new URL(r.request().url()),k=u.pathname.slice('/services/'.length);
  if(u.pathname.endsWith('/event'))return r.fulfill({status:204});
  if(u.pathname.includes('/quote'))return r.fulfill({json:{}});
  if(u.pathname==='/tools/mcp/x402')return r.fulfill({json:{result:{}}});
  // The Japan plan table (services/guides/prices.py writes it on the host); the page must work without it too.
  if(u.pathname==='/services/esim/japan/plans.json')return r.fulfill({json:{checked:new Date().toISOString().slice(0,16).replace('T',' ')+' UTC',networks:[],plans:[
    {gb:1,days:7,tutu:{cents:189,url:'https://tutuesim.com/en/esim/japan/?src=aimarket&plan=JC063'},atli:{cents:499,url:'https://app.heyatli.com/explore/jp/a1?referral=MODELMARKET'}},
    {gb:5,days:30,tutu:{cents:609,url:'https://tutuesim.com/en/esim/japan/?src=aimarket&plan=JC065'}}]}});
  if(u.href==='https://saascity.io/badges/featured-light.svg'&&!live)return r.fulfill({contentType:'image/svg+xml',body:'<svg xmlns="http://www.w3.org/2000/svg" width="150" height="54"/>'});
  if(u.origin!==host || r.request().method()!=='GET')throw Error('Unexpected request '+u.origin+u.pathname);
  if(live)return r.continue();
  let file=path.join(out,k||'index');
  for(const [route,src] of [['esim/japan','../japan-esim'],['transcription','../../transcription-landing'],['podcast-catalogue','../podcast-catalogue']]){
    if(k===route||k.startsWith(route+'/'))file=path.resolve(__dirname,src,k.slice(route.length+1)||'index.html');
  }
  if(!path.extname(file)) file+='.html';
  if(!fs.existsSync(file))throw Error(file);
  const headers=file.endsWith('.mjs')?{'Content-Type':'application/javascript'}:{};
  if(file.endsWith('.html')&&!file.includes('landing')&&!file.includes('japan-esim'))headers['Content-Security-Policy']="default-src 'none'; script-src 'self' 'wasm-unsafe-eval'; worker-src 'self'; style-src 'self'; img-src 'self' blob: data:; connect-src 'self'; media-src blob: https://cdn.jsdelivr.net; frame-src 'self'; form-action 'none'; base-uri 'none'";
  // Only the English eSIM index permits this image in service-guides.conf.
  if(k==='esim')headers['Content-Security-Policy']="default-src 'none'; script-src 'self'; style-src 'self'; media-src blob:; connect-src 'self'; img-src 'self' https://saascity.io/badges/featured-light.svg; frame-ancestors 'none'; form-action 'none'; base-uri 'none'";
  return r.fulfill({path:file,headers});
 });
 // A visitor's first key press or touch is what puts the channel label on the links.
 async function go(url,act=true){
  address=url;
  const res=await p.goto(url);
  assert.equal(res.status(),200,url);
  if(act)await p.keyboard.press('Shift');
 }
 for(const url of urls){
  await go(url);
  const data=await p.evaluate(()=>({
   lang:document.documentElement.lang,canonical:document.querySelector('[rel=canonical]')?.href,
   alt:[...document.querySelectorAll('link[hreflang]')].map(a=>a.href),
   width:document.documentElement.scrollWidth,
   links:[...document.querySelectorAll('a[href^="/services"]')].map(a=>a.origin+a.pathname)
  }));
  assert.equal(data.canonical,url,url);
  assert.equal(data.lang,url.match(/services\/(ru|es|fr|zh)(?:\/|$)/)?.[1]||'en',url);
  // The podcast catalogue is English only so far: its own page and x-default.
  assert.equal(data.alt.length,url.endsWith('/podcast-catalogue')?2:6,url);
  for(const a of [...data.alt,...data.links])if(!a.includes('sample.pdf'))assert.ok(urls.includes(a),url+' → '+a);
  if(data.width>360)errors.push([url,data.width]);
  const prefix=base+(data.lang==='en'?'':'/'+data.lang);
  if(url.endsWith('/esim/japan')){
   await p.waitForSelector('#open-plan');
   assert.equal(await p.getAttribute('#open-plan','href'),await p.getAttribute('td.fits a','href'));
   if(data.lang!=='en')assert.doesNotMatch(await p.textContent('#open-plan'),/View plan on/);
   assert.ok(await p.locator('#trip-planner').isVisible(),url);
   assert.equal(await p.locator('#trip-planner').evaluate(a=>a.href),prefix+'/travel');
  }
  if(url.endsWith('/transcription')){
   assert.ok(await p.locator('#podcast-calculator').isVisible(),url);
   assert.equal(await p.locator('#podcast-calculator').evaluate(a=>a.href),prefix+'/audio/podcast-transcription-cost');
  }
  if(url.endsWith('/esim/netherlands'))assert.equal(await p.locator('td[data-cents] a').count(),10);
  if(url.endsWith('scan-to-text')||url.endsWith('pdf-info')){
    await p.click('#tryLocal');
    await p.waitForFunction(()=>document.querySelector('#facts:not([hidden]),#copyText:enabled'),null,{timeout:live?145000:35000}).catch(async e=>{throw Error(url+' '+await p.textContent('#fileStatus')+JSON.stringify(errors.slice(-4)))});
    if(url.endsWith('scan-to-text'))assert.match(await p.inputValue('#recognised'),/24[.,]50/);
    await p.click('#resetFile');
  }
  if(url.endsWith('prepaid-budget')){await p.click('#two');assert.match(await p.textContent('#fareResult'),/0.50/)}
  if(url.endsWith('web-search')){await p.fill('#site','example.org');assert.match(await p.getAttribute('#searchWeb','href'),/example.org/)}
  if(url.endsWith('interview-transcription'))assert.match(await p.getAttribute('#quote','href'),/duration=3600/);
  if(url.endsWith('/widgets')){
    await p.locator('iframe').last().scrollIntoViewIfNeeded();
    const frame=p.frameLocator('iframe').last();
    await frame.locator('input').fill('61');
    assert.match(await frame.locator('a').getAttribute('href'),/#duration=3660/);
    const first=p.frameLocator('iframe').first();
    await first.locator('select').selectOption({index:14});  // Italy in the alphabetical list of 38 destinations
    assert.equal(await first.locator('a.widget-go:visible').count(),1);
    assert.match(await first.locator('a.widget-go:visible').getAttribute('href'),/italy\?from=widget/);
  }
  if(url===base||url===base+'/ru'){
    await p.fill('#find',url===base?'Japan':'Япония');
    assert.equal(await p.locator('.countries a:visible').count(),1);
    await p.fill('#find','');
    for(const width of [390,1360]){
      await p.setViewportSize({width,height:960});
      await p.screenshot({path:out+'/../'+data.lang+width+'.png'});
    }
    await p.setViewportSize({width:360,height:800});
  }
 }
 // The external Japan embed picks a fixed local link. Only a trusted gesture attaches the channel.
 await go(base+'/embed/esim?country=japan&from=widget-not-so-innocents-japan',false);
 const japanWidget=p.locator('a.widget-go:visible');
 assert.equal(await p.locator('#widget-country option:checked').getAttribute('data-country'),'japan');
 assert.equal(await japanWidget.getAttribute('href'),'/services/esim/japan?from=widget');
 await p.keyboard.press('Shift');
 const japanLink=new URL(await japanWidget.getAttribute('href'),host);
 assert.equal(japanLink.href,base+'/esim/japan?from=widget&ch=widget-not-so-innocents-japan');
 const quoteSent=p.waitForRequest(r=>new URL(r.url()).pathname.endsWith('/tutu-esim/quote'));
 await go(japanLink.href);
 assert.equal(new URL((await quoteSent).url()).searchParams.get('ch'),'widget-not-so-innocents-japan');
 await p.waitForSelector('#plans:not([hidden])');
 const estimateSent=p.waitForRequest(r=>new URL(r.url()).searchParams.get('action')==='estimate');
 await p.fill('#days','8');
 assert.equal(new URL((await estimateSent).url()).searchParams.get('ch'),'widget-not-so-innocents-japan');
 const tutu=p.locator('#plans td[data-provider=tutu] a').first();
 assert.equal(await tutu.getAttribute('href'),'https://tutuesim.com/en/esim/japan/?src=aimarket&plan=JC063');
 await tutu.evaluate(a=>a.addEventListener('click',event=>event.preventDefault()));
 const handoffSent=p.waitForRequest(r=>new URL(r.url()).searchParams.get('action')==='outbound');
 await tutu.click();
 assert.equal(new URL((await handoffSent).url()).searchParams.get('ch'),'widget-not-so-innocents-japan');
 for(const lang of ['ru','es','fr','zh']){
  await go(base+'/'+lang+'/transcription?from=interview#duration=3600');
  assert.doesNotMatch(await p.textContent('.quote-intro'),/Duration filled/);
  assert.ok(await p.locator('#submit').evaluate(b=>b.getBoundingClientRect().bottom<=innerHeight),lang);
  assert.equal(await p.inputValue('#seconds'),'3600');
  for(const [kind,href] of [['free','https://speechischeap.com/free-transcription/'],['pricing','https://speechischeap.com/pricing/']]){
   const link=p.locator('[data-out="'+kind+'"]');
   assert.equal(await link.getAttribute('href'),href);
   await link.evaluate(a=>a.addEventListener('click',e=>e.preventDefault()));
   const sent=p.waitForRequest(r=>r.url().includes('action=outbound&kind='+kind));
   await link.click();
   await sent;
  }
  await p.click('#sample');
  assert.equal(await p.inputValue('#seconds'),'11');
  await go(base+'/'+lang+'?from=free-tools');
  assert.match(await p.getAttribute('.countries a','href'),/from=free-tools/);
 }
 // The entry channel survives the calculator's own link to the price page, and a language switch there.
 for(const lang of ['','ru/','es/','fr/','zh/']){
  // A reader that only loads the page and runs its scripts sees the links without the label.
  await go(base+'/'+lang+'audio/interview-transcription?from=pinterest',false);
  assert.equal(await p.evaluate(()=>window.mmPlacement),'pinterest');
  assert.equal(await p.evaluate(()=>[...document.links].filter(a=>a.search.includes('pinterest')).length),0);
  assert.equal(new URL(await p.getAttribute('#quote','href'),host).search,'?from=interview');
  // A script that fakes the visitor's key press or click does not get it either.
  const here=new URL(p.url()).pathname,left=p.waitForURL(u=>u.pathname!==here);
  await p.evaluate(()=>{dispatchEvent(new KeyboardEvent('keydown',{key:'Shift',bubbles:true}));document.querySelector('.langs a:not([aria-current])').dispatchEvent(new MouseEvent('click',{bubbles:true,cancelable:true}))});
  await left;
  assert.ok(!p.url().includes('pinterest'),p.url());
  await go(base+'/'+lang+'audio/interview-transcription?from=pinterest');
  const quote=new URL(await p.getAttribute('#quote','href'),host);
  assert.equal(quote.pathname,'/services/'+lang+'transcription');
  assert.equal(quote.search,'?from=interview&ch=pinterest');
  assert.equal(quote.hash,'#duration=3600');
  await go(quote.href);
  assert.equal(await p.inputValue('#seconds'),'3600');
  const other=new URL(await p.getAttribute('.langs a:not([aria-current])','href'),host);
  assert.equal(other.search,'?from=pinterest&ch=pinterest');
  await go(base+'/'+lang+'esim?from=interview&ch=pinterest');
  assert.match(await p.getAttribute('.countries a[href*="/japan"]','href'),/japan[?]from=destinations&ch=pinterest$/);
  await go(base+'/'+lang+'audio?ch=pinterest&ch=youtube');
  assert.ok(!(await p.getAttribute('#quote','href')).includes('ch='));
  await go(base+'/'+lang+'travel');
  const comparison=new URL(await p.getAttribute('a[href*="from=japan-guide"]','href'),host);
  assert.equal(comparison.pathname,'/services/'+lang+'esim/japan');
  assert.equal(comparison.search,'?from=japan-guide');
  await go(comparison.href);
  assert.equal(new URL(await p.getAttribute('.langs a:not([aria-current])','href'),host).search,
    '?from=japan-guide&ch=japan-guide');
  await go(base+'/'+lang+'audio/podcast-transcription-cost?from=youtube');
  await p.fill('#input','31:01');
  const episode=new URL(await p.getAttribute('#episode','href'),host);
  assert.equal(episode.pathname,'/services/'+lang+'transcription');
  assert.equal(episode.search,'?from=podcast-quote&ch=youtube');
  assert.equal(episode.hash,'#duration=1861');
  await go(episode.href);
  assert.equal(await p.inputValue('#seconds'),'1861');
  assert.equal(new URL(await p.getAttribute('.langs a:not([aria-current])','href'),host).search,
    '?from=podcast-quote&ch=youtube');
  await p.fill('#url','https://example.org/episode.mp3');
  const [request]=await Promise.all([
    p.waitForRequest(r=>new URL(r.url()).pathname==='/tools/mcp/x402'),
    p.click('#submit')
  ]);
  const tags=new URL(request.url()).searchParams;
  assert.equal(tags.get('from'),'podcast-quote');
  assert.equal(tags.get('ch'),'youtube');
  assert.equal(tags.get('kind'),'custom');
 }
 assert.deepEqual(errors,[]);
 console.log('PASS',urls.length,'pages, alternate links, 10 widgets, local OCR and PDF, mobile, calculators, quote handoffs and the entry channel');
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
