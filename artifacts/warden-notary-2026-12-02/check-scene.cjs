const assert = require('node:assert/strict');
const fs = require('node:fs/promises');
const path = require('node:path');
const { chromium } = require('playwright');

(async () => {
  const url=process.env.NOTARY_TEST_URL || 'http://127.0.0.1:48296/notary/';
  const browser=await chromium.launch({channel:'chrome',args:process.env.NOTARY_SOFTWARE_GL ? ['--use-angle=swiftshader','--enable-unsafe-swiftshader'] : []});
  const checks=[];
  try {
    const copies=require('../../warden/scripts/notary/locales.json');
    for (const code of Object.keys(copies)) {
      const ctx=await browser.newContext({locale:'de',reducedMotion:'reduce'});
      const page=await ctx.newPage();
      // Verify navigation, static copy and the localized offline path without waiting for five GPU startups.
      await page.addInitScript(()=>{HTMLCanvasElement.prototype.getContext=()=>null;});
      await page.goto(url+'?lang='+code);
      await page.waitForFunction(text=>document.getElementById('verdict').textContent===text,copies[code].fallback);
      assert.equal(await page.locator('html').getAttribute('lang'),code);
      assert.equal(await page.locator('#lang').inputValue(),code);
      assert.equal(await page.locator('h1').innerText(),copies[code].name);
      assert.equal(await page.locator('#photo').getAttribute('alt'),copies[code].photo);
      assert.equal(await page.locator('.brand').getAttribute('href'),'/?lang='+code);
      const next=code==='fr'?'zh':'fr';
      await Promise.all([page.waitForURL('**/?lang='+next),page.locator('#lang').selectOption(next)]);
      await page.waitForFunction(code=>document.documentElement.lang===code,next);
      checks.push({language:code,switchTo:next,fallback:true});
      await ctx.close();
    }
    for (const mobile of [true,false]) {
      const language=mobile?'ru':'en';
      const ctx=await browser.newContext({locale:language,hasTouch:mobile,isMobile:mobile,
        viewport:mobile?{width:390,height:844}:{width:1366,height:850}});
      const page=await ctx.newPage();
      const errors=[];
      page.on('pageerror',e=>errors.push(e.message));
      await page.addInitScript(()=>{window.cspErrors=[];addEventListener('securitypolicyviolation',e=>window.cspErrors.push(e.violatedDirective));});
      await page.goto(url+'?lang='+language);
      await page.waitForFunction(()=>document.querySelector('#photo').hidden,undefined,{timeout:45000});
      assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth));
      const canvas=page.locator('#canvas');
      const r=await canvas.boundingBox(),x=r.x+r.width*.51,y=r.y+r.height*.46;
      if(mobile){
        const cdp=await ctx.newCDPSession(page);
        await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[{x,y}]});
        for(let i=1;i<=7;i++) await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:[{x:x+i*11,y:y+2}]});
        await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
      } else {
        await page.mouse.move(x,y);await page.mouse.down();await page.mouse.move(x+110,y+8,{steps:10});await page.mouse.up();
      }
      const angle=Number(await canvas.getAttribute('data-azimuth'));
      assert((await canvas.getAttribute('data-azimuth')) !== null && Number.isFinite(angle) && Math.abs(angle)>.08,'Gesture did not orbit the camera');
      if(mobile){
        const start=Number(await canvas.getAttribute('data-distance'));
        const cdp=await ctx.newCDPSession(page);
        const fingers=d=>[{id:1,x:x-d,y},{id:2,x:x+d,y}];
        await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:fingers(22)});
        for (const d of [29,37,48,57]) await cdp.send('Input.dispatchTouchEvent',{type:'touchMove',touchPoints:fingers(d)});
        await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
        assert(Number(await canvas.getAttribute('data-distance')) < start-.1,'Pinch did not zoom');
      }
      await page.locator('#reset').click();
      await page.locator('#match').click();
      await page.waitForFunction(()=>/поставил печать|stamped the document/.test(document.querySelector('#verdict').textContent),undefined,{timeout:45000});
      if(process.env.NOTARY_CAPTURE) await page.screenshot({path:path.join(__dirname,language+'-match.png')});
      await page.locator('#changed').click();
      await page.waitForFunction(()=>/остановил печать|withheld his seal/.test(document.querySelector('#verdict').textContent),undefined,{timeout:45000});
      if(process.env.NOTARY_CAPTURE) await page.screenshot({path:path.join(__dirname,language+'-changed.png')});
      await page.locator('#match').click();
      assert.equal(await page.locator('#match').getAttribute('aria-pressed'),'true');
      if(!mobile){
        await page.locator('#reset').click();
        let rear=false;
        for(let i=0;i<8;i++){
          await page.mouse.move(x,y);await page.mouse.down();await page.mouse.move(x+110,y,{steps:5});await page.mouse.up();
          if(Math.abs(Number(await canvas.getAttribute('data-azimuth')))>2.35){rear=true;break;}
        }
        assert(rear,'Could not rotate around to the back');
        if(process.env.NOTARY_CAPTURE) await page.screenshot({clip:r,path:path.join(__dirname,'back.png'),timeout:60000});
      }
      assert.deepEqual(errors,[]);assert.deepEqual(await page.evaluate(()=>window.cspErrors),[]);
      checks.push({language,gesture:mobile?'touch drag + pinch':'mouse drag',angle,match:true,changed:true,replay:true});
      await ctx.close();
    }
    console.log(JSON.stringify(checks));
    if(process.env.NOTARY_CAPTURE)await fs.writeFile(path.join(__dirname,'browser.json'),JSON.stringify(checks,null,2)+'\n');
  } finally {await browser.close();}
})().catch(err=>{console.error(err);process.exitCode=1;});
