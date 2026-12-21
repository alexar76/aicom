'use strict';
// Interactive quote, attribution and status checks. All network calls are fixtures.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const out = path.resolve(process.argv[2]);
const host = 'https://modelmarket.dev';

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({viewport:{width:390,height:900}});
    await page.clock.setFixedTime(new Date('2026-12-21T06:00:00Z'));
    const requests = [], events = [], errors = [];
    let behavior = 'valid', verified = false;
    page.on('pageerror', error => errors.push(String(error)));
    await page.route('**/*', async route => {
      const request = route.request(), url = new URL(request.url());
      assert.equal(url.origin, host);
      if (url.pathname === '/tools/mcp/x402') {
        const body = request.postDataJSON();
        requests.push(body);
        assert.equal(body.params.name,'check_carrier');
        const carrier = body.params.arguments;
        const key = Object.keys(carrier)[0];
        if (behavior === 'failure') return route.fulfill({status:503});
        return route.fulfill({json:{result:{structuredContent:{
          status:'ok', provider:'Ni Biashara', carrier,
          price:{sku:'carrier-authority-check-03', amount_atomic:behavior === 'mismatch' ? '40000':'30000',
            usd:0.03, asset:'USDC',network:'eip155:8453 (Base)',
            pay_to:'0x403b72e2EdbC9dB738e09D3064a6A54f8A027055',valid_for_seconds:300},
          pay_and_run:{method:'GET',url:'https://agents.nibiashara.biz/shelf/carrier-authority-check-03?'+key+'='+carrier[key],
            headers:{'X-ModelMarket-Pilot':'1'}}
        }}}});
      }
      if (url.pathname === '/services/event') {
        events.push(Object.fromEntries(url.searchParams));
        return route.fulfill({status:204});
      }
      if (url.pathname === '/services/carrier-status.json' && verified) {
        return route.fulfill({json:{status:'verified',pilot_end:'2027-01-04T00:00:00Z',
          verified_at:'2026-12-21T05:30:00Z',transaction:'0x'+'a'.repeat(64)}});
      }
      const relative = url.pathname.replace(/^\/services\/?/,'');
      const file = path.join(out,relative+(path.extname(relative)?'':'.html'));
      assert.ok(fs.existsSync(file),file);
      return route.fulfill({path:file});
    });
    const open = lang => page.goto(host + '/services/' + (lang === 'en' ? '' : lang + '/') +
      'freight/carrier-authority-check?from=partner');
    for (const lang of ['en','ru','es','fr','zh']) {
      await open(lang);
      assert.equal(await page.locator('html').getAttribute('lang'),lang);
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),390);
      assert.equal(await page.locator('#pilotState').getAttribute('class'),'carrier-state');
      await page.fill('#carrierCount','37');
      assert.equal(await page.textContent('#carrierBudget'),'1.11 USDC');
      await page.fill('#carrierNumber','0');
      assert.equal(await page.isDisabled('#carrierQuote'),true);
      await page.fill('#carrierNumber','44110');
      assert.equal(await page.isEnabled('#carrierQuote'),true);
      assert.match(await page.getAttribute('#carrierOfficial','href'),/query_param=USDOT&query_string=44110/);
      await page.click('#carrierQuote');
      await page.locator('#carrierOffer').waitFor({state:'visible'});
      assert.equal(await page.textContent('#carrierAmount'),'0.03 USDC · Base');
      assert.equal(await page.isHidden('#carrierPayCopy'),true);
      assert.deepEqual(requests.at(-1).params.arguments,{dot:'44110'});
    }
    await page.selectOption('#carrierType','mc');
    await page.fill('#carrierNumber','1515');
    assert.match(await page.getAttribute('#carrierOfficial','href'),/query_param=MC_MX&query_string=1515/);
    await page.click('#carrierQuote');
    await page.locator('#carrierOffer').waitFor({state:'visible'});
    assert.deepEqual(requests.at(-1).params.arguments,{mc:'1515'});
    for (const mode of ['failure','mismatch']) {
      behavior = mode;
      await page.click('#carrierQuote');
      await page.waitForFunction(()=>document.querySelector('#carrierMessage').textContent===document.querySelector('#carrierMessage').dataset.error);
      assert.equal(await page.isHidden('#carrierOffer'),true);
    }
    assert.equal(events.filter(x=>x.action==='carrier-quoted').length,6);
    assert.equal(events.filter(x=>x.action==='carrier-unavailable').length,2);
    assert.ok(events.every(x=>x.from==='partner' && x.page==='carrier-authority-check' &&
      Object.keys(x).sort().join(',')==='action,from,page'));
    verified = true;
    await open('en');
    await page.locator('#pilotState.verified').waitFor();
    behavior = 'valid';
    await page.click('#carrierQuote');
    await page.locator('#carrierPayCopy').waitFor({state:'visible'});
    assert.ok(await page.locator('#carrierOfficial').isVisible());
    verified = false;
    await open('en');
    for (const width of [390,1280]) {
      await page.setViewportSize({width,height:960});
      assert.equal(await page.evaluate(()=>document.documentElement.scrollWidth),width);
      await page.screenshot({path:path.join(out,'..','carrier-'+width+'.png'),fullPage:true});
    }
    assert.deepEqual(errors,[]);
    console.log('Carrier landing: five languages, valid and failed quotes, MC/USDOT, status, events and mobile/desktop passed.');
  } finally { await browser.close(); }
})().catch(error=>{console.error(error);process.exit(1);});
