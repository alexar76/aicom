const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const output = process.argv[2];
const host = 'https://modelmarket.dev';
const landing = '/services/esim/japan';
const id = '59dff4c7-c8fa-4a2e-a393-54cfb5ba8063';
const base = { country: 'JP', data_gb: 1, validity_days: 7, currency: 'USD' };
const tutu = {...base, seller: 'Tutu eSIM', price: '3.49', plan_id: 'JP-1-7', quote_id: 'aabbccddeeff1234',
  checkout_url: 'https://tutuesim.com/en/esim/japan/?src=aimarket&plan=JP-1-7&mmq=aabbccddeeff1234'};
const atli = {...base, seller: 'Atli', price: '4.99', plan_id: id,
  checkout_url: 'https://app.heyatli.com/explore/jp/' + id + '?referral=MODELMARKET'};

// plans.json as services/guides/prices.py writes it (2026-12-19), with one bad link that the page must drop with all.
const offer = (provider, cents, code) => ({cents, url: provider === 'tutu' ?
  'https://tutuesim.com/en/esim/japan/?src=aimarket&plan=' + code : 'https://app.heyatli.com/explore/jp/' + code + '?referral=MODELMARKET'});
const plansFixture = {checked: new Date().toISOString().slice(0, 16).replace('T', ' ') + ' UTC', networks: ['Docomo'], plans: [
  {gb: 1, days: 7, tutu: offer('tutu', 189, 'JC063'), atli: offer('atli', 499, 'a1')},
  {gb: 3, days: 30, tutu: offer('tutu', 419, 'P2'), atli: offer('atli', 799, 'a3')},
  {gb: 5, days: 30, tutu: offer('tutu', 609, 'JC065')},
  {gb: 20, days: 30, tutu: offer('tutu', 1469, 'HUB'), atli: offer('atli', 2499, 'a20')}]};

(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({permissions: ['clipboard-read', 'clipboard-write']});
    const events = [], errors = [], requests = [];
    let quotes = {tutu, atli};
    page.on('pageerror', err => errors.push(err));
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      assert.equal(url.origin, host);
      const p = url.pathname;
      if (p === landing + '/event') {
        events.push(Object.fromEntries(url.searchParams));
        return route.fulfill({status: 204});
      }
      if (p.endsWith('/quote')) {
        requests.push(Object.fromEntries(url.searchParams));
        const quote = quotes[p.split('/')[4].split('-')[0]];
        if (!quote) return route.fulfill({status: 503});
        return route.fulfill({json: {fetched_at: new Date().toISOString(),
          expires_at: new Date(Date.now()+86400000).toISOString(), ...quote}});
      }
      if (p === landing + '/plans.json') return route.fulfill({json: plansFixture});
      if (p === '/services/event') {
        events.push(Object.fromEntries(url.searchParams));
        return route.fulfill({status: 204});
      }
      return route.fulfill({path: path.join(__dirname, p === landing ? 'index.html' : p === '/services/portal.js' ? '../guides/portal.js' : p === '/services/art/travel.svg' ? '../guides/art/travel.svg' : path.basename(p))});
    });
    const check = async (label, lower) => {
      await page.waitForSelector('#refresh:enabled', {timeout: 5000});
      assert.equal(await page.textContent('#summary'), label);
      assert.deepEqual(await page.locator('.lower').evaluateAll(nodes => nodes.map(n => n.id)), lower ? [lower] : []);
      assert.equal(await page.locator('.badge:visible').count(), lower ? 1 : 0);
    };
    const reload = async (a, b, label, lower) => {
      quotes = {tutu: a, atli: b};
      await page.click('#refresh');
      await check(label, lower);
    };
    await page.goto(host + landing + '?from=blog-kit');
    await check('Tutu costs $1.50 less', 'tutu');
    for (const width of [1440, 850, 740, 390, 320]) {
      await page.setViewportSize({width, height: 900});
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
      if (output) {
        await page.screenshot({path: path.join(output, width + '.png')});
        if (width === 1440) await page.locator('.hero').screenshot({path: path.join(output, 'preview.png')});
      }
    }
    // More data or a longer trip: every plan, and the cheapest that covers the trip (7 × 150 + 250 MB → 3 GB / 30 days).
    await page.waitForSelector('#plans:not([hidden])', {timeout: 5000});
    assert.equal(await page.locator('#plans tbody tr').count(), 4);
    assert.match(await page.textContent('#pick'), /fits · \$4\.19 · Tutu 3 GB \/ 30 days/);
    assert.equal(await page.getAttribute('#plans tr[data-gb="5"] td[data-provider="atli"]', 'data-provider'), 'atli');
    assert.equal(await page.textContent('#plans tr[data-gb="5"] td[data-provider="atli"]'), '—');
    const best = page.locator('#open-plan');
    assert.equal(await best.getAttribute('href'),plansFixture.plans[1].tutu.url);
    await best.evaluate(a=>a.addEventListener('click',e=>e.preventDefault()));
    await Promise.all([page.waitForRequest(r=>r.url().includes('placement=recommendation')),best.click()]);
    assert.equal(events.at(-1).provider,'tutu');
    await page.fill('#extra','');
    assert.equal(await best.count(),0);
    await page.fill('#extra','250');
    await page.fill('#days', '40');
    assert.equal(await best.count(),0);
    assert.match(await page.textContent('#pick'), /No single plan/);
    await page.fill('#days', '10');
    await page.fill('#daily', '1500');
    assert.match(await page.textContent('#pick'), /\$14\.69 · Tutu 20 GB/);
    const planLink = page.locator('#plans tr[data-gb="20"] td[data-provider="atli"] a');
    assert.equal(await planLink.getAttribute('href'), 'https://app.heyatli.com/explore/jp/a20?referral=MODELMARKET');
    await planLink.evaluate(a => a.addEventListener('click', e => e.preventDefault()));
    const planClick = page.waitForRequest(r => r.url().includes('action=outbound&provider=atli'));
    await planLink.click();
    await planClick;
    events.length = 0;
    assert.equal(await page.textContent('#tutu .rate span'), '≈ $0.50 per day');
    assert.equal(await page.textContent('#atli .rate span'), '≈ $0.71 per day');
    assert.match(await page.getAttribute('#atli a', 'rel'), /sponsored/);
    for (const [provider, quote] of Object.entries(quotes)) {
      const cta = page.locator('#' + provider + ' a');
      assert.equal(await cta.getAttribute('href'), quote.checkout_url);
      await cta.evaluate(a => a.addEventListener('click', e => e.preventDefault()));
      const seen = page.waitForRequest(r => r.url().includes('action=outbound&provider=' + provider));
      await cta.click();
      await seen;
    }
    await reload({...tutu, price: '5.01'}, atli, 'Atli costs $0.02 less', 'atli');
    assert.deepEqual(requests[2], {via:'japan', from:'blog-kit', mode:'refresh'});
    assert.equal(events.filter(e => e.action === 'outbound' && e.from === 'blog-kit').length, 2);
    await reload({...tutu, price: '4.99'}, atli, 'Both plans cost $4.99');
    for (const invalid of [null, {...tutu, country:'KR'}, {...tutu, price:'-1'}, {...tutu, quote_id:'0000000000000000'},
      {...tutu, fetched_at:'2020-01-01T00:00:00Z'}]) {
      await reload(invalid, atli, 'One price available');
      assert.equal(await page.getAttribute('#tutu a','href'), null);
      assert.equal(await page.getAttribute('#atli a','href'), atli.checkout_url);
    }
    await reload(tutu, {...atli, expires_at:'2020-01-01T00:00:00Z'}, 'One price available');
    await reload(null, {...atli, checkout_url:'https://example.org/'}, 'Prices unavailable');
    assert.equal(await page.locator('.cta[href]').count(), 0);
    quotes = {tutu, atli};
    // The entry channel stays in our own requests and links. Seller links never get it.
    await page.goto(host + landing + '?from=travel&ch=pinterest');
    await check('Tutu costs $1.50 less','tutu');
    assert.deepEqual(requests.at(-1), {via:'japan', from:'travel', mode:'auto', ch:'pinterest'});
    assert.equal(events.at(-1).ch, 'pinterest');
    assert.equal(await page.getAttribute('#tutu a','href'), tutu.checkout_url);
    assert.equal(await page.getAttribute('a[hreflang=ru]','href'), '/services/ru/esim/japan');
    await page.keyboard.press('Shift');
    assert.match(await page.getAttribute('a[hreflang=ru]','href'), /japan[?]from=pinterest&ch=pinterest$/);
    await page.goto(host + landing + '?from=random-value');
    await check('Tutu costs $1.50 less','tutu');
    assert.equal(requests.at(-1).from, 'other');
    await page.evaluate(() => {
      const now = Date.now();
      Date.now = () => now + 16 * 60000;
      document.dispatchEvent(new Event('visibilitychange'));
    });
    await check('One price available');
    assert.equal(await page.getAttribute('#tutu a','href'), null);
    // The trip plan travels in the link: whoever opens it sees the same plan (2026-12-19).
    await page.goto(host + landing + '?from=blog-kit');
    await page.waitForSelector('#plans:not([hidden])', {timeout: 5000});
    await page.fill('#days', '10');
    await page.fill('#daily', '1500');
    await page.evaluate(() => { delete Navigator.prototype.share; delete Navigator.prototype.canShare; });
    await page.click('#shareTrip');
    await page.waitForFunction(() => document.getElementById('shareTripStatus').textContent === 'Link copied');
    const shared = (await page.evaluate(() => navigator.clipboard.readText())).split(' ').pop();
    assert.equal(new URL(shared).search, '?days=10&daily=1500&extra=250&from=share');
    assert.deepEqual(events.at(-1), {page: 'japan', action: 'share-trip', from: 'blog-kit'});
    await page.goto(shared);
    await page.waitForSelector('#plans:not([hidden])', {timeout: 5000});
    assert.equal(await page.inputValue('#daily'), '1500');
    assert.match(await page.textContent('#pick'), /Tutu 20 GB/);
    assert.equal(await best.getAttribute('href'),plansFixture.plans[3].tutu.url);
    await page.evaluate(()=>{ const now=Date.now(); Date.now=()=>now+49*3600000;
      document.dispatchEvent(new Event('visibilitychange')); });
    assert.equal(await best.count(),0);
    assert.deepEqual(errors, []);
    console.log('Passed price, expiry, failure, link, attribution and layout checks');
  } finally { await browser.close(); }
})().catch(err => {console.error(err); process.exitCode = 1;});
