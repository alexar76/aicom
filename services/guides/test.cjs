// Run after build.py. Browser checks also produce the five social previews for deployment.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const dir = path.resolve(process.argv[2]);
const live = process.argv.includes('--live');
const root = 'https://modelmarket.dev/services';
const keys = ['', 'travel','audio','documents','research'];
const img = path.dirname(dir);
const go = key => root + (key ? '/' + key : '');

(async () => {
  const b = await chromium.launch();
  try {
    const p = await b.newPage({permissions:['clipboard-write','clipboard-read']});
    const errors = [], events = [];
    let invalid = false;
    p.on('pageerror', err => errors.push(err.message));
    await p.route('**/*', async route => {
      const r = route.request(), url = new URL(r.url()), pathname = url.pathname;
      if (url.protocol === 'blob:') return route.continue();
      assert.equal(url.origin,'https://modelmarket.dev');
      if (pathname === '/services/event') {
        events.push(url.search);
        assert.ok(!/https|travel%20|Japan|private|dummy/i.test(url.search));
        return live ? route.continue() : route.fulfill({status:204});
      }
      if (pathname.endsWith('/halowerk-ocr/ocr')) {
        const d = r.postDataJSON();
        assert.equal(d.mime,'application/pdf');
        assert.equal(d.image_base64,fs.readFileSync(path.join(dir,'sample.pdf')).toString('base64'));
        if (live) return route.continue();
        const data = {resource:{url:'https://doc.halowerk.com/ocr'},quote:{
          file_sha256:'4123b58c920baff11e27c661c8eedbfb86057e654f4fb6e9e4777d3288f44a88', pages_total:1,total_usdc:'0.006000'},
          accepts:[{network:'eip155:8453',scheme:'exact',amount:'6000',asset:'0x833589fcd6edb6e08f4c7c32d4f71b54bda02913',
            payTo:invalid?'invalid':'0x2880EdfFF13100677Bf97A3CBdF3Bc34771C4E5E'}]};
        return route.fulfill({status:402,headers:{'payment-required':Buffer.from(JSON.stringify(data)).toString('base64')}});
      }
      if (live) return route.continue();
      const f = pathname.slice('/services/'.length);
      let file = f === '' ? 'index.html' : keys.includes(f) ? f+'.html' : f;
      if (f.startsWith('transcription')) file = path.resolve(__dirname,'../../transcription-landing',f.split('/')[1]||'index.html');
      return route.fulfill({path:path.resolve(dir,file)});
    });
    for(const key of keys) {
      await p.setViewportSize({width:1280,height:840});
      const res = await p.goto(go(key));
      assert.equal(res.status(),200);
      assert.equal(await p.locator('link[rel=canonical]').getAttribute('href'),go(key));
      assert.equal(await p.evaluate(()=>Array.from(document.images).every(i=>i.naturalWidth)),true);
      if (!live) {
        const dest=path.join(dir,key,'preview.png');
        fs.mkdirSync(path.dirname(dest),{recursive:true});
        await p.addStyleTag({content: key ?
          '.columns,.library,main>p,.more,.related,footer{display:none}.hero{height:435px;margin:32px auto}.hero img{width:46%}.hero h1{font-size:62px}':
          'body[data-page=home] .card div{padding:10px 15px}.card div p,.card b,.library,.quick,footer,main small{display:none}.hero{margin:28px 0}.card h2{font-size:22px}'});
        await p.screenshot({path:dest,clip:{x:40,y:0,width:1200,height:630}});
        await p.reload();
      }
      for(const width of (live ? [390,1280] : [1280,920,768,390,320])) {
        await p.setViewportSize({width,height:900});
        const sw=await p.evaluate(()=>document.documentElement.scrollWidth);
        assert.equal(sw,width,key+' '+width+' scrollWidth '+sw);
        if([390,1280].includes(width)) await p.screenshot({path:path.join(img,(key||'home')+width+'.png')});
      }
    }
    await p.goto(go('travel'));
    await p.fill('#used','2000');
    assert.match(await p.textContent('#reserve'),/1,100 MB over/);
    await p.fill('#days','0');
    assert.match(await p.textContent('#total'),/Check/);
    await p.goto(go('audio'));
    await p.fill('#minutes','5');
    await p.fill('#seconds','1');
    assert.equal(await p.textContent('#total'),'0.02 USDC');
    await p.fill('#seconds','0');
    assert.equal(await p.textContent('#total'),'0.01 USDC');
    const audio = Buffer.alloc(44+8000*12);
    audio.write('RIFF');audio.writeUInt32LE(audio.length-8,4);audio.write('WAVEfmt ',8);
    audio.writeUInt32LE(16,16);audio.writeUInt16LE(1,20);audio.writeUInt16LE(1,22);
    audio.writeUInt32LE(8000,24);audio.writeUInt32LE(16000,28);audio.writeUInt16LE(2,32);
    audio.writeUInt16LE(16,34);audio.write('data',36);audio.writeUInt32LE(audio.length-44,40);
    await p.setInputFiles('#file',{name:'private.wav',mimeType:'audio/wav',buffer:audio});
    await p.waitForFunction(()=>document.querySelector('#message').textContent.startsWith('Duration read'),null,{timeout:5000});
    await p.click('#quote');
    await p.waitForSelector('#cost');
    assert.equal(await p.inputValue('#seconds'),'6');
    assert.equal(await p.inputValue('#url'),'');
    await p.goto(go('documents'));
    await p.fill('#pdf','https://example.com/doc?token=private');
    assert.equal(await p.isDisabled('[data-copy=code]'),true);
    await p.click('#ocr');
    await p.click('#ocrQuote');
    await p.waitForSelector('#ocrQuote:enabled',{timeout:30000});
    console.log(await p.textContent('#ocrStatus'));
    assert.match(await p.textContent('#ocrStatus'),/HALOWERK quoted/);
    if (!live) {
      invalid=true;
      await p.click('#ocrQuote');
      await p.waitForSelector('#ocrQuote:enabled');
      assert.match(await p.textContent('#ocrStatus'),/Could not verify/);
    }
    await p.goto(go('research'));
    await p.fill('#query',"Japan's plan");
    assert.ok((await p.textContent('#code')).includes("'\\''"));
    await p.fill('#title','Source');
    await p.fill('#source','https://example.org/');
    await p.fill('#finding','Check the terms.');
    await p.click('[data-copy=citation]');
    await p.waitForFunction(()=>document.querySelector('article .notice').textContent==='Copied.',null,{timeout:3000});
    assert.match(await p.evaluate(()=>navigator.clipboard.readText()),/Check the terms./);
    assert.ok(events.some(e=>e.includes('ocr-quoted')));
    assert.deepEqual(errors,[]);
    console.log('Passed navigation, layout, calculator, local recording, PDF, OCR, query, citation and privacy checks');
  } finally {await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
