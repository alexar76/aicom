'use strict';
(()=>{
  const id=k=>document.getElementById(k);
  // The entry channel is one known label: in ch on our own links, in from on the outside link that
  // brought the visitor. It rides on every link between our pages and never goes to a seller.
  const known=new Set('school metis portal market examples free-tools mcp-tools argus-chat community widget widget-not-so-innocents-japan partner telegram youtube pinterest bluesky x qiita kaggle speechischeap saascity shop-home shop-country shop-jp hestia operator-kit kit-integrations kit-cases blog-home blog-kit blog-argus blog-prices blog-bus blog-refund blog-transcript blog-sellers blog-survey blog-buyers devto-kit devto-argus devto-prices devto-pilots devto-bus devto-refund devto-survey devto-transcript devto-sellers devto-buyers japan-guide podcast-quote share freight-booker freight-majana freight-izy freight-dci freight-loadlinkers freight-blog freight-devto freight-bluesky freight-linkedin freight-partner'.split(' '));
  const query=new URLSearchParams(location.search);
  const label=k=>{const v=query.getAll(k);return v.length===1&&known.has(v[0])?v[0]:''};
  const channel=label('ch')||label('from');
  const placement=label('from');
  const pilotPlacement=placement==='japan-guide'||placement==='podcast-quote';
  if(channel){
    window.mmPlacement=channel;
    // Match the resolved address: a script that sets a link's hash leaves an absolute URL in the attribute.
    const tag=a=>{
      const u=new URL(a.href);
      if(u.origin!==location.origin||!/^\/services(\/|$)/.test(u.pathname)||u.pathname.includes('.')||a.getAttribute('href').startsWith('#')||u.searchParams.has('ch'))return;
      if(!u.search)u.searchParams.set('from',pilotPlacement&&a.closest('.langs')?placement:channel);
      u.searchParams.set('ch',channel);
      a.href=u.href;
    };
    // The links get the label once the visitor acts, not when the page loads. A crawler that runs scripts
    // reads the links without touching the page; tagged at load, it carried the label of the one link it
    // came by to every page it opened.
    const gestures=['pointerdown','touchstart','keydown'];
    const act=e=>{
      if(!e.isTrusted)return;
      for(const type of gestures)removeEventListener(type,act,true);
      for(const a of document.links)tag(a);
    };
    for(const type of gestures)addEventListener(type,act,true);
    // A link followed with neither a pointer nor a key (voice control, a switch device) is tagged as it opens.
    addEventListener('click',e=>{
      const a=e.isTrusted&&e.target instanceof Element&&e.target.closest('a[href]');
      if(a)tag(a);
    },true);
  }
  const field=id('find');
  if(field){
    const norm=s=>s.toLowerCase().normalize('NFD').replace(/\p{M}/gu,'');
    const filter=()=>{
      const q=norm(field.value.trim()), matches=s=>norm(s).includes(q);
      let count=0;
      document.querySelectorAll('.panel').forEach(section=>{
        let rows=0;
        section.querySelectorAll('.item').forEach(a=>{
          a.hidden=!matches(a.textContent+' '+section.querySelector('h2').textContent+' '+a.pathname);
          if(!a.hidden)rows++;
        });
        section.hidden=!rows;count+=rows;
      });
      const before=count;
      document.querySelectorAll('.countries a').forEach(a=>{
        a.hidden=!matches(a.textContent+' '+a.pathname);
        if(!a.hidden)count++;
      });
      id('places').hidden=before===count;
      id('none').hidden=!!count;
    };
    field.oninput=filter;
    addEventListener('pageshow',filter);
  }
  const country=id('widget-country'), minutes=id('widget-minutes'),go=id('widget-go');
  if(country){
    const requested=query.getAll('country');
    if(requested.length===1){
      const option=Array.from(country.options).find(option=>option.dataset.country===requested[0]);
      if(option)country.value=option.value;
    }
    country.onchange=()=>document.querySelectorAll('.widget-go').forEach((a,i)=>{a.hidden=i!==country.selectedIndex});
    country.onchange();
  }
  if(minutes){
    minutes.oninput=()=>{
      const ok=minutes.value && minutes.validity.valid;
      id('widget-price').textContent=ok?(Math.ceil(minutes.value/5)/100).toFixed(2)+' USDC':'—';
      go.hidden=!ok;if(ok)go.hash='duration='+minutes.value*60;
    };
    minutes.oninput();
  }
})();
