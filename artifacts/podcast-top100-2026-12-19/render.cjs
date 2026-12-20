// SVG figures (and the cover) to PNG at 2x: node render.cjs <post folder>   (NODE_PATH = aicom/node_modules)
const {chromium} = require('playwright');
const fs = require('node:fs'), path = require('node:path');
(async () => {
  const dir = process.argv[2];
  const b = await chromium.launch();
  for (const f of fs.readdirSync(dir).filter((n) => n.endsWith('.svg'))) {
    const svg = fs.readFileSync(path.join(dir, f), 'utf8');
    const [, w, h] = svg.match(/viewBox="0 0 (\d+) (\d+)"/);
    const p = await b.newPage({viewport: {width: +w, height: +h}, deviceScaleFactor: 2});
    await p.setContent(`<html><body style="margin:0">${svg}</body></html>`);
    await p.screenshot({path: path.join(dir, f.replace('.svg', '.png'))});
    await p.close();
  }
  await b.close();
})();
