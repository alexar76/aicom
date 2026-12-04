const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const path = require('node:path');
const fs = require('node:fs/promises');

(async () => {
  const site = process.env.ARGUS_TEST_SITE || 'https://argus.modelmarket.dev';
  const browser = await chromium.launch({channel:'chrome', args:['--use-angle=swiftshader','--enable-unsafe-swiftshader']});
  const checks = [];
  try {
    for (const [locale, width, height] of [['ru-RU',390,844],['en-US',1366,800]]) {
      const page = await browser.newPage({locale, viewport:{width,height}});
      const errors = [];
      page.on('pageerror', e => errors.push(e.message));
      await page.addInitScript(() => {
        window.blockedByPolicy = [];
        document.addEventListener('securitypolicyviolation', ev => window.blockedByPolicy.push(ev.violatedDirective));
      });
      await page.goto(site + '/?lang=' + locale.slice(0,2));
      await page.locator('#portrait').evaluate(e => e.decode());
      assert(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
      assert.equal(await page.locator('.firewall a').getAttribute('href'),'https://warden.modelmarket.dev/');
      assert(!(await page.evaluate(() => performance.getEntriesByType('resource').some(r => r.name.includes('model-viewer')))));
      await page.locator('#orbit').click();
      const model = page.locator('model-viewer');
      await page.waitForFunction(() => document.querySelector('model-viewer')?.loaded, undefined, {timeout:30000});
      assert.equal(await model.evaluate(el => el.availableAnimations[0]), 'Aperture cycle');
      await page.waitForFunction(() => getComputedStyle(document.querySelector('model-viewer')).position === 'relative');
      const orbit = await model.evaluate(el => el.getCameraOrbit().theta);
      const rect = await model.boundingBox();
      const x = rect.x + rect.width * .45, y = rect.y + rect.height * .5;
      await page.mouse.move(x, y); await page.mouse.down();
      await page.mouse.move(x + 75, y + 10, {steps:7}); await page.mouse.up();
      await page.waitForFunction(angle => Math.abs(document.querySelector('model-viewer').getCameraOrbit().theta-angle)>.02, orbit);
      if (process.env.ARGUS_CAPTURE) await page.screenshot({path:path.join(__dirname,locale+'-orbit.png')});
      await page.locator('#watch').click();
      await page.waitForFunction(() => document.querySelector('#on-shift').currentTime > .1);
      await page.locator('#rotate').click();
      await page.locator('#portrait').evaluate(el => el.decode());
      assert.equal(await page.locator('#frame').textContent(),'02');
      assert(await model.isHidden());
      assert.equal(await page.locator('#orbit').getAttribute('aria-pressed'),'false');
      assert.deepEqual(errors,[]);
      assert.deepEqual(await page.evaluate(()=>window.blockedByPolicy),[]);
      checks.push({locale,width,height,loaded:true,dragRotates:true,apertureClip:true,film:true,macro:true});
      await page.close();
    }
    console.log(JSON.stringify(checks));
    if(process.env.ARGUS_CAPTURE) await fs.writeFile(path.join(__dirname,'browser.json'),JSON.stringify(checks,null,2)+'\n');
  } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
