// node services/podcast-catalogue/test.cjs — the page against canned answers of the feed service. No network.
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const benchmark = require('../../modelmarket-blog/posts/what-would-it-cost-to-transcribe-the-top-100-podcasts/whisper-benchmark-2026-12-22.json');
const path = require('node:path');
const origin = 'https://modelmarket.dev', route = '/services/podcast-catalogue';
const show = {id: 1434243584, name: 'Lex Fridman Podcast', artist: 'Lex Fridman', artwork: '', episodes: 506, with_length: 500,
  pages: 3, duplicates: 2, missing: 6, first: '2018-08-26', last: '2026-12-01', checked: '2026-12-19', seconds: 4783798, hours: 1328.8,
  x402_usd: 161.97, card_usd: 159.46, longest_minutes: 636, average_minutes: 158,
  recent: [{title:'Recent episode',seconds:601,url:'https://example.org/audio.mp3?ref=public'},
           {title:'Earlier episode',seconds:420,url:'https://example.org/older.mp3'}]};
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage({permissions: ['clipboard-read', 'clipboard-write']});
    const errors = [], events = [], asked = [];
    page.on('pageerror', e => errors.push(String(e)));
    await page.route('**/*', async r => {
      const u = new URL(r.request().url());
      if (u.origin !== origin) return r.abort();
      if (u.pathname === route + '/event') { events.push(Object.fromEntries(u.searchParams)); return r.fulfill({status: 204}); }
      if (u.pathname === route + '/search') {
        asked.push(u.searchParams.get('q'));
        if (u.searchParams.get('q') === 'nothing') return r.fulfill({json: {results: []}});
        return r.fulfill({json: {results: [{id: show.id, name: show.name, artist: show.artist, episodes: 506, artwork: ''}]}});
      }
      if (u.pathname === route + '/feed') {
        if (u.searchParams.get('id') === '9') return r.fulfill({status: 422, json: {error: 'unknown podcast'}});
        return r.fulfill({json: show});
      }
      const file = {[route]: 'index.html', [route + '/style.css']: 'style.css', [route + '/app.js']: 'app.js',
        '/services/portal.js': '../guides/portal.js'}[u.pathname];
      return file ? r.fulfill({path: path.join(__dirname, file)}) : r.abort();
    });
    for (const width of [1280, 390, 320]) {
      await page.setViewportSize({width, height: 900});
      await page.goto(origin + route + '?from=youtube');
      assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), width);
    }
    await page.fill('#q', 'nothing');
    await page.click('#go');
    await page.waitForFunction(() => document.getElementById('status').textContent.startsWith('No podcast'));
    await page.fill('#q', 'lex fridman');
    await page.click('#go');
    await page.click('#results button');
    await page.waitForSelector('#result:not([hidden])');
    assert.equal(await page.textContent('#total'), '$159.46');
    assert.match(await page.textContent('#line'), /500 of 506 episodes · 1,329 hours/);
    assert.equal(await page.evaluate(() => document.documentElement.scrollWidth), 320);
    assert.equal(Number(await page.inputValue('#whisperSpeed')), Number(benchmark.summary['base.en'].median.toFixed(1)));
    const baseTime = await page.textContent('#whisperTime');
    await page.selectOption('#whisperModel', 'small.en');
    assert.equal(Number(await page.inputValue('#whisperSpeed')), Number(benchmark.summary['small.en'].median.toFixed(1)));
    assert.notEqual(await page.textContent('#whisperTime'), baseTime);
    await page.fill('#whisperSpeed', '10');
    assert.equal(await page.inputValue('#whisperModel'), 'custom');
    assert.equal(await page.textContent('#whisperTime'), '132.9 h · 5.5 days nonstop');
    await page.locator('.electricity summary').click();
    await page.fill('#whisperPower', '50');
    await page.fill('#whisperTariff', '0.2');
    assert.equal(await page.textContent('#whisperEnergy'), '6.644 kWh · $1.33 estimated electricity');
    await page.fill('#whisperTariff', '');
    assert.match(await page.textContent('#whisperEnergy'), /Enter your power/);
    await page.fill('#whisperSpeed', '0');
    assert.equal(await page.textContent('#whisperTime'), 'Enter a valid speed');
    await page.selectOption('#whisperModel', 'base.en');
    assert.equal(await page.textContent('#whisperTime'), baseTime);
    assert.match(await page.textContent('#facts'), /\$161\.97 in USDC/);
    assert.match(await page.textContent('#facts'), /3 pages · 2 duplicates skipped/);
    assert.match(await page.textContent('#facts'), /6 episodes, not counted/);
    assert.equal(new URL(page.url()).searchParams.get('id'), String(show.id));
    assert.equal(new URL(page.url()).searchParams.get('from'), 'youtube');
    assert.ok(await page.isVisible('#episodeOptions'));
    await page.selectOption('#episode','1');
    const episodeTarget = new URL(await page.getAttribute('#episodeQuote','href'));
    assert.equal(episodeTarget.searchParams.get('ch'),'youtube');
    assert.equal(new URLSearchParams(episodeTarget.hash.slice(1)).get('duration'),'420');
    assert.equal(new URLSearchParams(episodeTarget.hash.slice(1)).get('media'),'https://example.org/older.mp3');
    await page.locator('#episodeQuote').evaluate(a => a.addEventListener('click', e => e.preventDefault()));
    await page.click('#episodeQuote');
    // No system share sheet in this browser: the text and link go to the clipboard, and the card can be downloaded.
    await page.evaluate(() => { delete Navigator.prototype.share; delete Navigator.prototype.canShare; });
    await page.click('#share');
    await page.waitForFunction(() => document.getElementById('shareStatus').textContent === 'Link copied');
    assert.match(await page.evaluate(() => navigator.clipboard.readText()), /cost \$159\.46 with Speech is Cheap\. What would yours cost\? https:\/\/modelmarket\.dev\/services\/podcast-catalogue\?id=1434243584&from=share$/);
    assert.ok(await page.isVisible('#download'));
    const out = page.locator('[data-out="pricing"]');
    await out.evaluate(a => a.addEventListener('click', e => e.preventDefault()));
    await out.click();
    await page.waitForTimeout(100);
    assert.deepEqual(events.map(e => e.action + ':' + e.kind), ['search:name', 'search:name', 'result:catalogue', 'episode:quote', 'share:card', 'outbound:pricing']);
    assert.ok(events.every(e => e.from === 'youtube'));
    assert.ok(!JSON.stringify(events).includes('lex'), 'what was typed never reaches the event log');
    // A shared link opens the result directly; an unknown show says so.
    await page.goto(origin + route + '?id=1434243584&from=share');
    await page.waitForSelector('#result:not([hidden])');
    await page.goto(origin + route + '?id=9');
    await page.waitForFunction(() => document.getElementById('status').textContent === 'unknown podcast');
    assert.deepEqual(asked, ['nothing', 'lex fridman']);
    assert.deepEqual(errors, []);
    console.log('PASS layout, search, result, share fallback, events, shared link and errors');
  } finally { await browser.close(); }
})().catch(err => { console.error(err); process.exitCode = 1; });
