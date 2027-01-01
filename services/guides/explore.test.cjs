// Run after build.py. Only the local run produces Open Graph cards.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const path=require('node:path');
const fs=require('node:fs');
const out=path.resolve(process.argv[2]);
const live=process.argv.includes('--live');
const root='https://modelmarket.dev/services/';
const saasCityBadge='https://saascity.io/badges/featured-light.svg';
const urls=[...fs.readFileSync(path.join(out,'sitemap.xml'),'utf8').matchAll(/<loc>(.*?)<\/loc>/g)].map(m=>m[1]);
const pages=urls.filter(u=>u!==root+'esim/japan' && u!==root+'esim/pay-with-usdt' && (u===root+'esim'||/^(esim\/|audio\/(srt|podcast)|documents\/(remove|image)|research\/(compare|clean))/.test(u.slice(root.length))));
assert.equal(new Set(urls).size,296);
assert.equal(pages.length,44);
(async()=>{
 const browser=await chromium.launch();
 try {
  const page=await browser.newPage({permissions:['clipboard-write','clipboard-read']});
  page.setDefaultTimeout(10000);
  const errors=[], events=[];
  page.on('pageerror',err=>errors.push(err.message));
  page.on('response',res=>{if(res.status()>=400) errors.push(res.url())});

  await page.route('**/*',async r=>{
    const req=r.request(), u=new URL(req.url());
    if (u.protocol==='blob:') return r.continue();
    if (u.href===saasCityBadge && req.method()==='GET') {
      if (live) return r.continue();
      return r.fulfill({
        contentType:'image/svg+xml',
        body:'<svg xmlns="http://www.w3.org/2000/svg" width="150" height="54"></svg>',
      });
    }
    if (!u.href.startsWith(root)||req.method()!=='GET') throw Error(u.href);
    if(u.pathname==='/services/event'){
      assert.match(u.search,/^\?page=[a-z-]+&action=(download|copy|tutu|atli|share-trip|estimate)(&placement=(table|recommendation))?(&from=shop-home)?$/);
      events.push(u.search);
      return r.fulfill({status:204});
    }
    if(u.search) assert.ok(['/services/esim','/services/esim/france','/services/research/compare-text'].includes(u.pathname));
    u.search='';
    assert.ok(pages.includes(u.href)||/\.(css|js|svg)$/.test(u.href),u.href);
    if(live) return r.continue();
    return r.fulfill({path:path.join(out,u.href.slice(root.length)+(pages.includes(u.href)?'.html':''))});
  });
  const val=id=>page.textContent('#'+id);
  for(const url of pages){
    const key=url.slice(root.length);
    await page.setViewportSize({width:1280,height:840});
    if (!live && key.startsWith('esim/')) {
      // Country fixtures were captured on different days. Evaluate each at its own publication time.
      const timestamp=fs.readFileSync(path.join(out,key+'.html'),'utf8').match(/<time datetime="([^"]+)"/)[1];
      await page.clock.setFixedTime(new Date(timestamp));
    }
    const res=await page.goto(url);
    assert.equal(res.status(),200,key);
    assert.equal(await page.getAttribute('link[rel=canonical]','href'),url);
    assert.ok(!/noindex/i.test(res.headers()['x-robots-tag']||''));
    if (key==='esim') {
      const badge=page.getByRole('img',{name:'Featured on SaaSCity'});
      assert.ok(await badge.isVisible(), 'SaaSCity badge is visible');
      assert.equal(await badge.locator('..').getAttribute('href'),'https://saascity.io');
      assert.ok(await badge.evaluate(img=>img.complete && img.naturalWidth>0), 'SaaSCity badge loaded');
    }
    const links=await page.locator('a[href^="/services"]').evaluateAll(els=>els.map(a=>a.href.split(/[?#]/)[0]));
    for(const href of links) assert.ok(urls.includes(href),href);
    if(!live){
      const dest=path.join(out,key,'preview.png');
      fs.mkdirSync(path.dirname(dest),{recursive:true});
      await page.addStyleTag({content:'main>:not(.hero),footer{display:none}.hero{height:455px;margin:29px auto}.hero h1{font-size:60px}'});
      await page.screenshot({path:dest,clip:{x:40,y:0,width:1200,height:630}});
      await page.reload();
    }
    for(const width of [1280,768,390,320]){
      await page.setViewportSize({width,height:860});
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width,key+' '+width);
      if (['esim/france','audio/podcast-transcription-cost','esim'].includes(key) && [1280,390].includes(width))
        await page.screenshot({path:path.join(path.dirname(out),key.split('/').pop()+width+'.png')});
    }
    if(key.startsWith('esim/')){
      assert.equal(await page.locator('.countries a').count(),38);
      assert.ok(await page.locator('td.match').count(),key);
      await page.fill('#days','8'); await page.fill('#daily','5'); await page.fill('#extra','0');
      assert.match(await val('pick'),/30 days/);
      const cheapest=await page.locator('tr[data-days="30"] td[data-cents]').evaluateAll(cs=>Math.min(...cs.map(c=>+c.dataset.cents)));
      assert.equal(+(await page.locator('.match').first().getAttribute('data-cents')),cheapest);
      assert.deepEqual(await page.locator('#open-plans a').evaluateAll(as=>as.map(a=>a.href)),
                       await page.locator('td.match a').evaluateAll(as=>as.map(a=>a.href)));
      const plan = page.locator('#open-plans a').first();
      await plan.evaluate(a=>a.addEventListener('click',e=>e.preventDefault()));
      await Promise.all([page.waitForRequest(r=>r.url().includes('placement=recommendation')),plan.click()]);
      await page.fill('#days','31'); assert.equal(await page.locator('#open-plans a').count(),0); assert.match(await val('pick'),/No single/);
      await page.fill('#days','0'); assert.match(await val('pick'),/whole/);
      await page.evaluate(()=>document.querySelector('a[data-action=tutu]').addEventListener('click',e=>e.preventDefault()));
      await page.locator('a[data-action=tutu]').first().click();
    } else if(key.endsWith('srt-to-text')){
      await page.setInputFiles('#subtitles',{name:'clip.vtt',mimeType:'text/vtt',buffer:Buffer.from('WEBVTT\n\nNOTE test\n\n00:01.000 --> 00:02.500\n<v Alex><i>Private</i>')});
      await page.waitForFunction(()=>document.getElementById('output').textContent==='Alex: Private');
      await page.click('#copy');
      await page.waitForFunction(()=>document.getElementById('status').textContent==='Copied.');
      await page.click('#clear'); assert.equal(await val('output'),'');
    } else if(key.endsWith('podcast-transcription-cost')){
      assert.match(await val('output'),/0.42 USDC/);
      await page.fill('#input','05:01\n0:00:06'); assert.match(await val('output'),/0.03 USDC/);
      assert.match(await page.getAttribute('#episode','href'),/podcast-quote#duration=301$/);
      await page.fill('#input','24:00:01'); assert.ok(await page.isHidden('#episode'));
    } else if(key.endsWith('remove-line-breaks')){
      await page.check('#hyphens'); assert.match(await val('output'),/2046\n\nPlease confirm your interview/);
    } else if(key.endsWith('clean-tracking-links')){
      await page.fill('#input','https://example.org/a?utm_source=x&foo=a%20b&gclid=y#ref');
      assert.equal(await val('output'),'https://example.org/a?foo=a%20b#ref');
      await page.fill('#input','javascript:alert(0)'); assert.equal(await val('output'),'');
    } else if(key.endsWith('compare-text')){
      assert.equal(await page.locator('del').first().textContent(),'1');
      await page.fill('#second','<img>'); assert.equal(await page.locator('#output img').count(),0);
      await page.fill('#second','a '.repeat(601)); assert.ok(await page.isHidden('#output'));
    } else if(key.endsWith('image-to-pdf')){
      const png=await page.evaluate(()=>{const c=document.createElement('canvas');c.getContext('2d').fillRect(5,5,50,50);return c.toDataURL().split(',')[1]});
      await page.setInputFiles('#photo',{name:'private.png',mimeType:'image/png',buffer:Buffer.from(png,'base64')});
      await page.selectOption('#paper','US Letter');
      const [dl]=await Promise.all([page.waitForEvent('download'),page.click('#download')]);
      const binary=fs.readFileSync(await dl.path()).toString('latin1');
      assert.ok(binary.startsWith('%PDF-1.4')&&binary.includes('/MediaBox [0 0 612 792]'));
      assert.equal(binary.indexOf('xref\n'),+binary.match(/startxref\n(\d+)/)[1]);
      await page.click('#clear'); assert.ok(await page.isDisabled('#download'));
    }
  }
  await page.goto(root+'esim?from=shop-home');
  assert.ok(!(await page.locator('.countries a[href*="/france"]').getAttribute('href')).includes('?'));
  await page.keyboard.press('Shift');
  const france=page.locator('.countries a[href*="/france"]');
  assert.match(await france.getAttribute('href'),/france[?]from=shop-home&ch=shop-home$/);
  assert.match(await page.getAttribute('.countries a[href*="/japan"]','href'),/japan[?]from=destinations&ch=shop-home$/);
  await france.click();
  const offer=page.locator('a[data-action=atli]').first();
  assert.ok(!(await offer.getAttribute('href')).includes('shop-home'));
  await offer.evaluate(a=>a.addEventListener('click',e=>e.preventDefault()));
  const hit=page.waitForRequest(r=>r.url().endsWith('page=france&action=atli&placement=table&from=shop-home'));
  await offer.click();
  await hit;
  // A free tool outside the travel section reports the channel too.
  await page.goto(root+'research/compare-text?from=shop-home');
  await page.fill('#input','one');await page.fill('#second','two');
  const copied=page.waitForRequest(r=>r.url().endsWith('page=compare-text&action=copy&from=shop-home'));
  await page.click('#copy');
  await copied;
  await page.goto(root+'esim/france?from=shop-home&from=private');
  assert.ok(!(await page.getAttribute('.countries a[href*="/germany"]','href')).includes('?'));
  assert.ok(events.some(e=>e.endsWith('=download')));
  assert.ok(events.some(e=>e.includes('action=tutu&placement=table')));
  assert.ok(events.some(e=>e.endsWith('=estimate')));
  assert.deepEqual(errors,[]);
  console.log('PASS',pages.length,'pages, four widths, canonical URLs, prices, six tools, file privacy and events');
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
