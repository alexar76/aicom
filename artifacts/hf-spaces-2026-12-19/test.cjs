// Each Space works from its own files with no server: node test.cjs (NODE_PATH = aicom/node_modules)
const {chromium} = require('playwright');
const path = require('node:path');
const cases = {
  'srt-to-text': {input: '1\n00:00:01,000 --> 00:00:02,000\nHello there.\n\n2\n00:00:03,000 --> 00:00:04,000\nGeneral Kenobi.', expect: /Hello there\.[\s\S]*General Kenobi\./},
  'remove-line-breaks': {input: 'A line that was\nbroken by a PDF\nexport.', expect: /^A line that was broken by a PDF export\.$/},
  'clean-tracking-links': {input: 'https://example.com/a?utm_source=x&id=7&fbclid=abc', expect: /^https:\/\/example\.com\/a\?id=7$/},
  'compare-text': {input: 'the quick fox', second: 'the slow fox', expect: /quick[\s\S]*slow|slow[\s\S]*quick/},
};
(async () => {
  const browser = await chromium.launch();
  let failed = 0;
  for (const name of ['srt-to-text', 'remove-line-breaks', 'clean-tracking-links', 'compare-text', 'image-to-pdf']) {
    const page = await browser.newPage({viewport: {width: 390, height: 844}});
    const errors = [];
    page.on('pageerror', e => errors.push(String(e)));
    page.on('console', m => { if (m.type() === 'error' && !/services\/event|ERR_FILE_NOT_FOUND|net::/.test(m.text())) errors.push(m.text()); });
    await page.goto('file://' + path.join(__dirname, 'spaces', name, 'index.html'));
    await page.waitForLoadState('load');
    let out = '';
    const c = cases[name];
    if (c) {
      if (c.second) await page.fill('#second', c.second);
      await page.fill('#input', c.input);
      out = (await page.textContent('#output')).trim();
    } else {
      out = await page.evaluate(() => !!document.querySelector('input[type=file]') && document.styleSheets.length >= 3 ? 'ready' : '');
    }
    const width = await page.evaluate(() => document.documentElement.scrollWidth);
    const ok = (c ? c.expect.test(out) : out === 'ready') && !errors.length && width <= 390;
    if (!ok) failed++;
    console.log(ok ? 'PASS' : 'FAIL', name, JSON.stringify(out.slice(0, 70)), errors.slice(0, 2), 'width', width);
  }
  await browser.close();
  process.exitCode = failed ? 1 : 0;
})();
