// node transcription-landing/test.cjs [screenshot directory]. No network or provider charges.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const origin = 'https://modelmarket.dev', route = '/services/transcription';
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({permissions:['clipboard-read','clipboard-write']});
    const errors = [], events = [], calls = [];
    let mode = 'ok';
    page.on('pageerror', e => errors.push(String(e)));
    await page.route('**/*', async r => {
      const u = new URL(r.request().url());
      if (u.origin !== origin) return r.abort();
      if (u.pathname === route + '/event') {
        events.push(u.search);
        return r.fulfill({status:204});
      }
      if (u.pathname === '/tools/mcp/x402') {
        const body = r.request().postDataJSON();
        calls.push({query:u.search,body});
        if (mode === 'limit') return r.fulfill({status:429,json:{}});
        if (mode === 'error') return r.fulfill({json:{result:{isError:true}}});
        const data = {provider:'Speech is Cheap',price:{usd:0.01,asset:'USDC',network:'eip155:8453 (Base)',
          quoted_at:new Date().toISOString(),valid_for_seconds:mode === 'expire' ? 1 : 300},
          pay_and_run:{method:'POST',url:'https://api.speechischeap.com/v2/x402/jobs/?purchase_id=example',body:body.params.arguments}};
        return r.fulfill({json:{result:{structuredContent:data}}});
      }
      const file = {[route]:'index.html',[route+'/style.css']:'style.css',[route+'/app.js']:'app.js','/services/portal.js':'../services/guides/portal.js'}[u.pathname];
      return file ? r.fulfill({path:path.join(__dirname,file)}) : r.abort();
    });
    for (const width of [1440,390,320]) {
      await page.setViewportSize({width,height:900});
      await page.goto(origin+route+'?from=blog-buyers');
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
      if (process.argv[2]) await page.screenshot({path:path.join(process.argv[2],width+'.png'),fullPage:true});
      assert.equal(await page.textContent('#cost'),'0.06 USDC');
      await page.click('#sample');
      await page.click('#submit');
      await page.waitForSelector('#offer');
      assert.match(await page.textContent('#confirmed'),/0.01 USDC/);
      assert.equal(calls.at(-1).body.params.arguments.input_duration,11);
      assert.match(calls.at(-1).query,/from=blog-buyers&kind=sample/);
      await page.click('#offer summary');
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
      await page.click('[data-sec="60"]');
      assert.ok(await page.isHidden('#offer'));
    }
    for (const [sec, price] of [[5,'—'],[6,'0.01 USDC'],[300,'0.01 USDC'],[301,'0.02 USDC'],[3600,'0.12 USDC'],[86400,'2.88 USDC'],[86401,'—']]) {
      await page.fill('#seconds',String(sec));
      assert.equal(await page.textContent('#cost'),price);
    }
    await page.click('#submit');
    await page.fill('#seconds','11');
    await page.fill('#url','https://user:pass@example.com/clip.mp3');
    await page.click('#submit');
    assert.equal(calls.length,3);
    await page.fill('#url','https://example.com/myfile.mp3');
    for (mode of ['limit','error','expire']) {
      await page.click('#submit');
      if (mode === 'expire') {
        await page.waitForSelector('#offer');
        await page.waitForSelector('#offer',{state:'hidden',timeout:4000});
      }
      await page.waitForSelector('#error');
      assert.ok(await page.isHidden('#offer'));
    }
    assert.equal(calls.length,6);
    assert.ok(events.includes('?from=blog-buyers&action=quoted&kind=custom'));
    assert.ok(events.concat(calls.map(c=>c.query)).every(q=>!q.includes('myfile')));
    await page.click('[data-mode="curl"]');
    await page.click('[data-copy="example"]');
    assert.match(await page.evaluate(()=>navigator.clipboard.readText()),/transcribe_audio/);
    for (const tag of ['devto-transcript','devto-buyers','devto-survey','devto-sellers','x','speechischeap','bluesky','untrusted']) {
      await page.goto(origin+route+'?from='+tag);
      await page.click('#sample');
      const sent = page.waitForRequest(r=>r.url().includes('action=quoted'));
      await page.click('#submit');
      const safe = tag === 'untrusted' ? 'other' : tag;
      assert.equal(new URL((await sent).url()).searchParams.get('from'),safe);
      assert.equal(new URLSearchParams(calls.at(-1).query).get('from'),safe);
    }
    // The entry channel arrives in ch from the calculator and is logged with the request, the quote and the copy.
    for (const [ch, kept] of [['pinterest','pinterest'],['untrusted',null],['pinterest&ch=youtube',null]]) {
      await page.goto(origin+route+'?from=interview&ch='+ch+'#duration=3600');
      assert.equal(await page.inputValue('#seconds'),'3600');
      await page.click('#sample');
      const sent = page.waitForRequest(r=>r.url().includes('action=quoted'));
      await page.click('#submit');
      const quoted = new URL((await sent).url()).searchParams, asked = new URLSearchParams(calls.at(-1).query);
      await page.waitForSelector('#offer');
      await page.click('#offer summary');
      const copied = page.waitForRequest(r=>r.url().includes('action=copy'));
      await page.click('[data-copy="payload"]');
      for (const q of [asked, quoted, new URL((await copied).url()).searchParams]) {
        assert.equal(q.get('from'),'interview');
        assert.equal(q.get('ch'),kept);
      }
      assert.ok(!JSON.stringify(calls.at(-1).body).includes('pinterest'));
      // Links back to the portal keep the channel. A link inside the page stays a plain anchor.
      assert.equal(new URL(await page.getAttribute('footer a[href*="/services/audio"]','href'),origin).searchParams.get('ch'),kept);
      assert.equal(await page.locator('a[href="#integration"]').count(),1);
    }
    // The provider's own pages for a person: fixed addresses, no label of ours in them, the click is counted.
    const episodeMedia = 'https://example.org/public.mp3?chapter=2';
    const episodeHash = new URLSearchParams({duration:'420',media:episodeMedia});
    const beforeEpisode = calls.length;
    await page.setViewportSize({width:375,height:812});
    await page.goto(origin+route+'?from=podcast-quote#duration=420');
    await page.waitForFunction(()=>document.activeElement?.classList.contains('quote-intro'),null,{timeout:3000});
    assert.equal(await page.inputValue('#url'),'');
    assert.equal(await page.inputValue('#seconds'),'420');
    assert.match(await page.textContent('.quote-intro'),/Paste/);
    assert.equal(await page.getByText('Only use public links.', {exact: false}).count(),1);
    assert.ok(await page.locator('#submit').evaluate(b=>b.previousElementSibling.textContent.includes('Only use public links.') &&
      !b.parentElement.textContent.includes('\\n')));
    assert.ok(await page.locator('#submit').evaluate(b=>b.getBoundingClientRect().bottom<=innerHeight));
    await page.goto(origin+route+'?from=podcast&ch=youtube#'+episodeHash);
    await page.waitForFunction(()=>document.activeElement?.classList.contains('quote-intro'),null,{timeout:3000});
    assert.ok(await page.locator('#submit').evaluate(b=>b.getBoundingClientRect().bottom<=innerHeight));
    assert.equal(await page.inputValue('#url'),episodeMedia);
    assert.equal(await page.inputValue('#seconds'),'420');
    assert.equal(calls.length,beforeEpisode,'opening the form must not send a quote');
    await page.click('#submit');
    await page.waitForSelector('#offer');
    assert.equal(calls.at(-1).body.params.arguments.input_url,episodeMedia);
    assert.equal(calls.at(-1).body.params.arguments.input_duration,420);
    assert.match(calls.at(-1).query,/from=podcast&kind=custom&ch=youtube/);
    await page.goto(origin+route+'?from=podcast#duration=420&media='+encodeURIComponent('https://user:pass@example.org/mp3'));
    assert.equal(await page.inputValue('#url'),'');
    await page.goto(origin+route+'?from=interview&ch=pinterest');
    for (const [kind, href] of [['free','https://speechischeap.com/free-transcription/'],['pricing','https://speechischeap.com/pricing/']]) {
      const link = page.locator('[data-out="'+kind+'"]');
      assert.equal(await link.getAttribute('href'),href);
      await link.evaluate(a=>a.addEventListener('click',e=>e.preventDefault()));
      const sent = page.waitForRequest(r=>r.url().includes('action=outbound'));
      await link.click();
      assert.equal(new URL((await sent).url()).search,'?from=interview&action=outbound&kind='+kind+'&ch=pinterest');
      assert.equal(await link.getAttribute('href'),href);
    }
    // Share this page: the link handed out names the share channel, and the click is counted (2026-12-19).
    await page.goto(origin+route+'?from=interview&ch=pinterest');
    await page.evaluate(()=>{ delete Navigator.prototype.share; });
    const shared = page.waitForRequest(r=>r.url().includes('action=share'));
    await page.click('#share');
    assert.equal(new URL((await shared).url()).search,'?from=interview&action=share&kind=page&ch=pinterest');
    await page.waitForFunction(()=>document.getElementById('shareStatus').textContent==='Link copied');
    assert.equal(await page.evaluate(()=>navigator.clipboard.readText()),origin+route+'?from=share');
    await page.goto(origin+route+'?from=share');
    await page.click('#sample');
    const viaShare = page.waitForRequest(r=>r.url().includes('action=quoted'));
    await page.click('#submit');
    assert.equal(new URL((await viaShare).url()).searchParams.get('from'),'share');
    assert.equal(await page.getAttribute('meta[name=referrer]','content'),'no-referrer');
    assert.deepEqual(errors,[]);
    console.log('PASS desktop/mobile, quotes, expiry, rates, input, errors, source labels, entry channel and clipboard');
  } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
