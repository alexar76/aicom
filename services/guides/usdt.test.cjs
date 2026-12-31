'use strict';
// node usdt.test.cjs <built folder> [folder for pictures]. The browser's sums must equal usdt.py's.
const {chromium} = require('playwright'), assert = require('node:assert/strict'), fs = require('node:fs'), path = require('node:path');
const {execFileSync} = require('node:child_process');
const out = path.resolve(process.argv[2]), shots = process.argv[3], host = 'https://modelmarket.dev';
const policy = "default-src 'none'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self'; frame-ancestors 'none'; form-action 'none'; base-uri 'none'";
const expected = JSON.parse(execFileSync('python3', ['-B', '-c', `
import json, usdt
d = json.loads(usdt.SNAPSHOT.read_text())
out = []
for s in usdt.COUNTRY:
    for shop in usdt.SHOPS:
        for gb, days in ((1, 7), (3, 10), (5, 7), (20, 30)):
            for n in ('any', *usdt.NETWORKS):
                q = usdt.quote(d, shop, s, gb, days, n)
                out.append([shop, s, gb, days, n, q if isinstance(q, str) else [round(q[0], 3), q[1], q[3]]])
print(json.dumps(out))`], {cwd: __dirname, maxBuffer: 1 << 26}));

(async () => {
  const browser = await chromium.launch();
  try {
    const errors = [], events = [];
    for (const [width, height] of [[360, 800], [1280, 900]]) {
      const page = await browser.newPage({viewport: {width, height}});
      page.on('pageerror', e => errors.push(String(e)));
      page.on('console', m => { if (m.type() === 'error') errors.push(m.text()); });
      await page.route('**/*', route => {
        const url = new URL(route.request().url());
        if (url.origin !== host) return route.abort();
        if (url.pathname === '/services/event') { events.push(url.searchParams.get('action')); return route.fulfill({status: 204}); }
        const file = path.join(out, url.pathname.replace(/^\/services\/?/, '')), html = !path.extname(file);
        return route.fulfill({path: html ? file + '.html' : file, headers: html ? {'Content-Security-Policy': policy} : {}});
      });
      for (const lang of ['en', 'ru', 'es', 'fr', 'zh']) {
        await page.goto(host + '/services/' + (lang === 'en' ? '' : lang + '/') + 'esim/pay-with-usdt');
        assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width, lang);
        assert.equal(await page.locator('#usdtList li').count(), 6, lang);
        assert.match(await page.textContent('#usdtTotal'), /^\$\d+[.,]\d\d · \w/);
        assert.ok(await page.isVisible('#usdtCards'));
        if (shots) await page.screenshot({path: path.join(shots, lang + '-' + width + '.png'), fullPage: true});
      }
      if (width === 360) { await page.close(); continue; }
      await page.goto(host + '/services/esim/pay-with-usdt#japan');
      assert.equal(await page.inputValue('#usdtCountry'), 'japan');
      const got = await page.evaluate(rows => rows.map(([shop, s, gb, days, n]) => {
        const q = usdtQuote(shop, s, gb, days, n, 0);
        return typeof q === 'string' ? q : [Math.round(q.total * 1000) / 1000, q.pay, q.net];
      }), expected);
      expected.forEach((row, i) => {
        const want = row[5];
        if (typeof want === 'string') return assert.equal(got[i], want, row.join());
        assert.ok(Math.abs(got[i][0] - want[0]) < .01, row.join() + ' ' + got[i]);
        assert.deepEqual(got[i].slice(1), want.slice(1), row.join());
      });
      // An exchange: one fee for every network, and every shop with a plan is on the list.
      await page.selectOption('#usdtNet', 'exchange');
      await page.fill('#usdtFee', '2.5');
      assert.match(await page.textContent('#usdtWhy'), /\+ \$2\.50/);
      await page.fill('#usdtFee', '');
      assert.equal(await page.textContent('#usdtTotal'), '—');
      await page.selectOption('#usdtNet', 'polygon');
      assert.equal(await page.locator('#usdtList li.off').count(), 4);
      await page.selectOption('#usdtNet', 'any');
      await page.fill('#usdtDays', '0');
      assert.equal(await page.textContent('#usdtTotal'), '—');
      await page.fill('#usdtDays', '7');
      await page.evaluate(() => { document.addEventListener('click', e => e.preventDefault()); });
      await page.selectOption('#usdtCountry', 'turkey');
      await page.locator('.usdt-foot a').first().click({timeout: 5000});
      await page.locator('#usdtCards a').first().click({timeout: 5000});
      await page.locator('a[data-country=thailand]').evaluate(a => { location.hash = a.hash; });
      await page.waitForFunction(() => document.getElementById('usdtCountry').value === 'thailand');
      for (const a of await page.locator('.usdt-foot a').evaluateAll(l => l.map(a => a.href))) assert.match(a, /^https:\/\/[a-z.]+\//);
      await page.close();
    }
    assert.deepEqual(errors, []);
    assert.ok(events.includes('estimate') && events.some(e => e.startsWith('usdt-')) && events.includes('tutu'), events.join());
    console.log('PASS pay-with-usdt: 5 languages, 2 widths,', expected.length, 'sums equal usdt.py');
  } finally { await browser.close(); }
})().catch(e => { console.error(e); process.exit(1); });
