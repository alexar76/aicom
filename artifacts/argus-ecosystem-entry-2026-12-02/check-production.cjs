const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
(async () => {
  const browser = await chromium.launch({channel:'chrome',headless:true,
    args: process.env.ARGUS_TEST_IP ? ['--host-resolver-rules=MAP argus.modelmarket.dev '+process.env.ARGUS_TEST_IP] : []});
  const checks=[];
  try {
    for (const [locale,width,height] of [['ru-RU',390,844],['en-US',1366,800]]) {
      const ctx=await browser.newContext({locale, viewport:{width,height}});
      const p=await ctx.newPage();
      const language=locale.slice(0,2);
      await p.goto('https://argus.modelmarket.dev/?lang='+language);
      await p.locator('#portrait').evaluate(el=>el.decode());
      assert.equal(await p.locator('html').getAttribute('lang'),language);
      assert.equal(await p.locator('main h1').textContent(),language==='ru'?'Куда едем?':'Where to?');
      assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      await p.screenshot({path:path.join(__dirname,language+'-landing.png')});
      await p.locator('#watch').click();
      await p.waitForFunction(()=>document.querySelector('#on-shift').currentTime > 0.1);
      assert.equal(await p.locator('#watch').getAttribute('aria-pressed'),'true');
      await p.locator('#rotate').click();
      await p.locator('#portrait').evaluate(el=>el.decode());
      assert.equal(await p.locator('#frame').textContent(),'02');
      await p.locator('[data-chat]').click();
      await p.waitForURL('**/argus/chat/?lang='+language);
      await p.goBack();
      await p.locator('#install').click();
      await p.waitForURL('**/#install',{timeout:1500}).catch(()=>assert.equal(new URL(p.url()).hash,'#install'));
      assert(await p.locator('#install-title').isVisible());
      await p.goto('https://ecosystem.modelmarket.dev/'+(language==='ru'?'ru/':'?lang=en'));
      await p.locator('a[href^="https://argus.modelmarket.dev/"]').first().click();
      assert.equal(new URL(p.url()).hostname,'argus.modelmarket.dev');
      await p.goto('https://modelmarket.dev/?lang='+language);
      const entry=p.locator('.dispatch-entry');
      await entry.waitFor();
      await entry.locator('a[href^="https://argus.modelmarket.dev/"]').click();
      assert.equal(new URL(p.url()).searchParams.get('lang'),language);
      checks.push({language,width,height,chat:true,install:true,atlas:true,hub:true,rotated:true,animation:true});
      await ctx.close();
    }
    await fs.writeFile(path.join(__dirname,'browser.json'),JSON.stringify(checks,null,2)+'\n');
  } finally {await browser.close();}
})().catch(err=>{console.error(err.message);process.exitCode=1;});
