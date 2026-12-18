const {chromium}=require('playwright'),assert=require('node:assert/strict');
const host='https://modelmarket.dev',base=host+'/services/esim/';
const cases=[
 ['shop-country','https://esim-shop.modelmarket.dev/ru/c/gb','uk'],
 ['operator-kit','https://esim.modelmarket.dev/','uae'],
 ['hestia','https://hestia.modelmarket.dev/agents/index.html#esim-prices','france'],
 ['qiita','https://qiita.com/qwezzy721/items/e1f5340d0a6ddb709e72','south-korea'],
 ['devto-kit','https://dev.to/alexar76/selling-esims-to-ai-agents-the-sellers-side-tried-on-a-laptop-in-32-seconds-560d','indonesia'],
 ['blog-argus',host+'/blog/our-ai-agent-bought-an-esim-for-its-owner-then-got-the-money-back-every-step-is-on-chain/','turkey']
];
(async()=>{
 const b=await chromium.launch();
 try {
  for(const [src,url,slug] of cases){
   if(process.argv.length>2 && !process.argv.includes(src))continue;
   const ctx=await b.newContext({viewport:{width:390,height:860}});
   const hits=[];
   await ctx.route('**/*',r=>{
    const u=new URL(r.request().url());
    if(u.hostname==='modelmarket.dev' && u.pathname==='/services/event'){
     hits.push(u.search);
     return r.fulfill({status:204});
    }
    if(src!=='qiita'&&!['modelmarket.dev','esim-shop.modelmarket.dev','esim.modelmarket.dev','hestia.modelmarket.dev','qiita.com','cdn.qiita.com','dev.to','dev.forem.com','assets.dev.to','media.dev.to'].includes(u.hostname))return r.abort();
    return r.continue();
   });
   const p=await ctx.newPage();
   p.setDefaultTimeout(14000);
   const target=base+slug+'?from='+src;
   const res=await p.goto(url,{waitUntil:'domcontentloaded',timeout:33000});
   assert.equal(res.status(),200,src);
   const link=p.locator('a[href="'+target+'"]').first();
   await link.waitFor({state:'visible'});
   await link.scrollIntoViewIfNeeded();
   if(src==='qiita'||src==='devto-kit'){
     await p.waitForLoadState('load',{timeout:14000}).catch(()=>{});
     await link.evaluate(a=>a.scrollIntoView({block:'center'}));
     await p.waitForTimeout(1400);
     for(const btn of await p.locator('button').all()){
       if((await btn.isVisible()) && /^close$/i.test((await btn.innerText()).trim()))await btn.click({timeout:1800}).catch(()=>{});
     }

   }

   const req=ctx.waitForEvent('request',{predicate:r=>r.url()===target,timeout:14000}).catch(()=>null);
   await link.click({timeout:11000});
   assert.ok(await req,src);
   for(let n=0;n<100&&!ctx.pages().some(tab=>tab.url()===target);n++)await new Promise(r=>setTimeout(r,150));
   console.log(src,ctx.pages().map(tab=>tab.url().slice(0,100)));
   const dest=ctx.pages().find(tab=>tab.url()===target);
   assert.ok(dest,src);
   await dest.waitForSelector('td.match');
   for(const vendor of ['tutu','atli']){
    const a=dest.locator('a[data-action='+vendor+']').first();
    const href=await a.getAttribute('href');
    assert.ok(!href.includes('from='));
    assert.ok(href.includes(vendor==='tutu'?'src=aimarket':'referral=MODELMARKET'));
    await a.evaluate(el=>el.addEventListener('click',e=>e.preventDefault()));
    const query='?page='+slug+'&action='+vendor+'&from='+src;
    const event=ctx.waitForEvent('request',{predicate:r=>r.url()===host+'/services/event'+query,timeout:7000});
    await a.click();
    await event;
   }
   console.log(src,slug,hits.join(' '));
   await ctx.close();
  }
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
