'use strict';
const byId = id => document.getElementById(id);
const tool = document.body.dataset.tool;
// portal.js checks the entry channel and tags the links. Read its result when an event fires.
function eventHit(action, placement) {
  const params = new URLSearchParams({page:tool,action});
  if (placement) params.set('placement',placement);
  if (window.mmPlacement) params.set('from',window.mmPlacement);
  if(document.documentElement.lang!=='en') params.set('lang',document.documentElement.lang);
  fetch('/services/event?' + params, {keepalive:true, credentials:'omit', cache:'no-store'}).catch(()=>{});
}

// A trip plan to pass on (2026-12-19): the plan's figures travel in the link, so whoever opens it sees the same
// calculation, and a picture of it goes to a messenger where the system share sheet allows files.
function tripFromLink(fields) {
  const q = new URLSearchParams(location.search);
  fields.forEach(f => {
    const v = q.get(f.id);
    if (v && /^\d{1,6}$/.test(v)) f.value = v;
  });
}

function tripCard(title, budget, pick, link, accent) {
  const c = document.createElement('canvas');
  c.width = c.height = 1080;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#f8f7f1';
  ctx.fillRect(0, 0, 1080, 1080);
  ctx.fillStyle = accent;
  ctx.fillRect(0, 0, 1080, 18);
  const wrap = (text, font, y, step, max) => {
    ctx.font = font;
    let line = '', n = 0;
    for (const word of text.split(' ')) {
      const next = line ? line + ' ' + word : word;
      if (ctx.measureText(next).width > 900 && line) {
        ctx.fillText(line, 90, y);
        y += step;
        line = word;
        if (++n >= max) return y;
      } else {
        line = next;
      }
    }
    if (line) {
      ctx.fillText(line, 90, y);
      y += step;
    }
    return y;
  };
  ctx.fillStyle = '#172e31';
  let y = wrap(title, '500 84px Georgia, serif', 220, 96, 3);
  ctx.fillStyle = accent;
  y = wrap(budget, '700 70px -apple-system, "Segoe UI", Arial, sans-serif', y + 70, 84, 2);
  ctx.fillStyle = '#465e60';
  wrap(pick, '500 46px -apple-system, "Segoe UI", Arial, sans-serif', y + 30, 60, 4);
  ctx.fillStyle = accent;
  ctx.font = '700 38px -apple-system, "Segoe UI", Arial, sans-serif';
  ctx.fillText(link.replace(/^https:\/\//, '').split('?')[0], 90, 1000, 900);
  return new Promise(resolve => c.toBlob(resolve, 'image/png'));
}

async function shareTrip(fields, accent, onEvent) {
  const status = document.getElementById('shareTripStatus');
  const params = new URLSearchParams();
  fields.forEach(f => params.set(f.id, f.value));
  params.set('from', 'share');
  const link = location.origin + location.pathname + '?' + params;
  const title = document.querySelector('h1').textContent.trim();
  const budget = document.getElementById('budget').textContent;
  const pick = document.getElementById('pick').textContent;
  const text = title + ' · ' + budget + ' · ' + pick;
  onEvent();
  const blob = await tripCard(title, budget, pick, link, accent).catch(() => null);
  const file = blob && new File([blob], 'trip-plan.png', {type: 'image/png'});
  try {
    if (file && navigator.canShare?.({files: [file]})) {
      await navigator.share({files: [file], title, text: text + ' ' + link});
      return;
    }
    if (navigator.share) {
      await navigator.share({title, text, url: link});
      return;
    }
    await navigator.clipboard.writeText(text + ' ' + link);
    status.textContent = 'Link copied';
  } catch (err) {
    if (err && err.name === 'AbortError') return;
    status.textContent = link;
  }
}

function planner() {
  const fields = ['days','daily','extra'].map(byId);
  tripFromLink(fields);
  const cells = [...document.querySelectorAll('td[data-cents]')];
  const checked = Date.parse(document.querySelector('time').dateTime);
  function update() {
    cells.forEach(c=>c.classList.remove('match'));
    const pick = byId('pick');
    byId('open-plans')?.remove();
    byId('budget').textContent = '—';
    if (fields.some(f=>!f.value || !f.validity.valid)) {
      pick.textContent = 'Use whole numbers for days and data. Enter zero if there are no downloads.';
      return;
    }
    const [days,daily,extra] = fields.map(f=>f.valueAsNumber);
    const total = days*daily+extra;
    byId('budget').textContent = total.toLocaleString('en-US')+' MB · '+days+(days===1?' day':' days');
    if (!Number.isFinite(checked) || checked > Date.now()+60000 || Date.now()-checked > 48*3600000) {
      pick.textContent = 'These prices are over two days old. Check both sellers for current offers.';
      return;
    }
    const offers = cells.filter(c=>c.parentNode.dataset.days>=days && c.parentNode.dataset.gb*1000>=total);
    if (!offers.length) {
      pick.textContent = 'No single plan shown covers this trip. Check longer or larger packages with the sellers.';
      return;
    }
    const best = Math.min(...offers.map(c=>Number(c.dataset.cents)));
    const actions = document.createElement('div');
    actions.id = 'open-plans';
    const names = offers.filter(c=>Number(c.dataset.cents)===best).map(c=>{
      c.classList.add('match');
      const plan = c.parentNode.dataset;
      const link = c.querySelector('a').cloneNode(false);
      link.className = 'button';
      link.rel = 'sponsored noopener noreferrer';
      link.textContent = 'View plan on ' + (c.cellIndex===1?'Tutu':'Atli') + ' · $' + (best/100).toFixed(2) + ' ↗';
      link.addEventListener('click', track);
      link.addEventListener('auxclick', track);
      actions.append(link);
      return (c.cellIndex===1?'Tutu':'Atli')+' '+plan.gb+' GB / '+plan.days+' days';
    });
    pick.textContent = 'Lowest listed price that fits · $'+(best/100).toFixed(2)+' · '+names.join(' or ');
    pick.parentElement.after(actions);
  }
  let estimated = false;
  fields.forEach(f=>f.oninput=event=>{
    update();
    if (event.isTrusted && !estimated && fields.every(field=>field.value && field.validity.valid)) {
      estimated = true;
      eventHit('estimate');
    }
  });
  function track(e) {
    if (e.type==='auxclick' && e.button!==1) return;
    const recommendation = e.currentTarget.parentElement.id==='open-plans';
    if (recommendation && Date.now()-checked > 48*3600000) {
      e.preventDefault();
      update();
      return;
    }
    eventHit(e.currentTarget.dataset.action, recommendation ? 'recommendation' : 'table');
  }
  cells.forEach(c=>{
    c.querySelector('a').addEventListener('click',track);
    c.querySelector('a').addEventListener('auxclick',track);
  });
  document.addEventListener('visibilitychange',update);
  window.addEventListener('pageshow',update);
  const accent = getComputedStyle(document.body).getPropertyValue('--accent').trim() || '#176753';
  byId('shareTrip')?.addEventListener('click', () => shareTrip(fields, accent, () => eventHit('share-trip')));
  update();
}

function cleanURL(text) {
  const u = new URL(text);
  if (!['http:','https:'].includes(u.protocol) || u.username || u.password) throw Error();
  const params = u.search.slice(1).split('&').filter(pair=>{
    const key = decodeURIComponent(pair.split('=')[0]);
    return !/^(utm_.*|gclid|dclid|fbclid|msclkid|twclid|ttclid|mc_cid|mc_eid|igshid)$/i.test(key);
  });
  return u.origin+u.pathname+(params.join('&')?'?'+params.join('&'):'')+u.hash;
}

function dialogue(text) {
  const timing = /^(?:\d+:)?\d\d:\d\d[.,]\d{3}\s+-->\s+(?:\d+:)?\d\d:\d\d[.,]\d{3}/;
  return text.trim().split(/\n[ \t]*\n+/).map(block=>{
    const lines = block.split('\n');
    if (/^(NOTE(?:\s|$)|STYLE$|REGION$|WEBVTT)/.test(lines[0])) return '';
    const index = lines.slice(0,2).findIndex(s=>timing.test(s.trim()));
    if (index===-1) return '';
    return lines.slice(index+1).join(' ').replace(/<v ([^>]+)>/g,'$1: ')
      .replace(/<\/?(?:b|i|u|v|c|ruby|rt|lang)(?:[. ][^>]*)?>|<[\d:.]+>/gi,'')
      .replaceAll('&lt;','<').replaceAll('&gt;','>').replaceAll('&amp;','&').trim();
  }).filter(Boolean).join('\n');
}

function batch(text) {
  const times = text.trim().split(/\n/).map(line=>{
    if (!/^(?:\d{1,2}:[0-5]\d|\d{1,4}):[0-5]\d$/.test(line.trim())) return NaN;
    return line.trim().split(':').reduce((n,k)=>60*n+Number(k),0);
  });
  if (!times.every(n=>n>=6 && n<=86400)) return '';
  const blocks = times.reduce((n,s)=>n+Math.ceil(s/300),0);
  byId('episode').hash = 'duration='+times[0];
  return (blocks/100).toFixed(2)+' USDC · '+times.length+' file(s) · '+blocks+' five-minute block(s)';
}

// Longest common subsequence of words. Bound the matrix size on both axes.
function diff(first, second, output) {
  const [a,b] = [first,second].map(s=>s.trim().split(/\s+/));
  if (a.length>600 || b.length>600 || !a[0] || !b[0]) return;
  const d = Array.from({length:a.length+1},()=>new Uint16Array(b.length+1));
  for (let i=a.length-1;i>=0;i--)
    for (let j=b.length-1;j>=0;j--)
      d[i][j] = a[i]===b[j] ? 1+d[i+1][j+1] : Math.max(d[i+1][j],d[i][j+1]);
  let i=0, j=0;
  while (i<a.length || j<b.length) {
    if (i || j) output.append(' ');
    if (a[i]===b[j]) { output.append(a[i++]); j++; }
    else {
      const remove = j===b.length || (i<a.length && d[i+1][j]>=d[i][j+1]);
      const mark = document.createElement(remove?'del':'ins');
      mark.textContent = remove?a[i++]:b[j++];
      output.append(mark);
    }
  }
}

function save(blob, file) {
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob);
  a.download = file;
  a.click();
  setTimeout(()=>URL.revokeObjectURL(a.href),30000);
  eventHit('download');
}

// One JPEG stream per page. Every character in pdf is a single byte, including the xref offsets.
function pdfBlob(canvas, w, h) {
  const jpeg = atob(canvas.toDataURL('image/jpeg',.92).split(',')[1]);
  const draw = 'q '+w+' 0 0 '+h+' 0 0 cm /Photo Do Q';
  const objects = [
    '<< /Type /Catalog /Pages 2 0 R >>',
    '<< /Type /Pages /Kids [3 0 R] /Count 1 >>',
    '<< /Type /Page /Parent 2 0 R /MediaBox [0 0 '+w+' '+h+'] /Resources << /XObject << /Photo 4 0 R >> >> /Contents 5 0 R >>',
    '<< /Type /XObject /Subtype /Image /Width '+canvas.width+' /Height '+canvas.height+' /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length '+jpeg.length+' >>\nstream\n'+jpeg+'\nendstream',
    '<< /Length '+draw.length+' >>\nstream\n'+draw+'\nendstream'
  ];
  let pdf = '%PDF-1.4\n%\xff\xff\xff\xff\n', xref='xref\n0 6\n0000000000 65535 f \n';
  objects.forEach((obj,i)=>{
    xref+=String(pdf.length).padStart(10,'0')+' 00000 n \n';
    pdf+=(i+1)+' 0 obj\n'+obj+'\nendobj\n';
  });
  pdf+=xref+'trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n'+pdf.length+'\n%%EOF\n';
  const bytes = new Uint8Array(pdf.length);
  for (let i=0;i<pdf.length;i++) bytes[i]=pdf.charCodeAt(i);
  return new Blob([bytes],{type:'application/pdf'});
}

function photoTool() {
  const sheet=byId('sheet'), photo=byId('photo'), button=byId('download'), status=byId('status');
  let version=0;
  async function render() {
    const current=++version, file=photo.files[0];
    sheet.hidden=button.disabled=true;
    sheet.width=0;
    status.textContent='';
    if (!file) return;
    try {
      if (file.size>12000000 || !['image/png','image/jpeg'].includes(file.type)) throw Error();
      const img=await createImageBitmap(file);
      if (version!==current) { img.close(); return; }
      const [w,h]=byId('paper').value==='A4'?[595,842]:[612,792];
      sheet.width=3*w; sheet.height=3*h;
      const ctx=sheet.getContext('2d');
      ctx.fillStyle='white'; ctx.fillRect(0,0,sheet.width,sheet.height);
      const ratio=Math.min((sheet.width-120)/img.width,(sheet.height-120)/img.height);
      const x=img.width*ratio, y=img.height*ratio;
      ctx.drawImage(img,(sheet.width-x)/2,(sheet.height-y)/2,x,y);
      img.close();
      sheet.hidden=button.disabled=false;
      button.onclick=()=>save(pdfBlob(sheet,w,h),'scan.pdf');
    } catch { if (version===current) status.textContent='Choose a readable JPEG or PNG up to 12 MB.'; }
  }
  photo.onchange=byId('paper').onchange=render;
  byId('clear').onclick=()=>{ photo.value=''; render(); };
}

function textTool() {
  const input=byId('input'), output=byId('output'), status=byId('status'), file=byId('subtitles');
  const copy=byId('copy'), download=byId('download'), episode=byId('episode');
  function update() {
    const text=input.value;
    status.textContent='';
    output.replaceChildren();
    let hint='';
    if (tool==='srt-to-text') {
      output.textContent=dialogue(text);
      hint='Use SRT or VTT timestamps and a blank line between cues.';
    } else if (tool==='podcast-transcription-cost') {
      output.textContent=batch(text);
      hint='Enter one duration per line, from 00:06 to 24:00:00.';
    } else if (tool==='remove-line-breaks') {
      output.textContent=text.trim().split(/\n[ \t]*\n+/).map(p=>{
        if (byId('hyphens').checked) p=p.replace(/(\p{L})-\n[ \t]*(?=\p{L})/gu,'$1');
        return p.split('\n').map(s=>s.trim()).join(' ');
      }).join('\n\n');
    } else if (tool==='clean-tracking-links') {
      try { output.textContent=cleanURL(text); } catch { hint='Enter a public HTTP or HTTPS URL.'; }
    } else {
      diff(text,byId('second').value,output);
      hint='Enter both versions, up to 600 words each.';
    }
    output.hidden=copy.disabled=!output.textContent;
    if (download) download.disabled=copy.disabled;
    if (episode) episode.hidden=copy.disabled;
    if (copy.disabled && text) status.textContent=hint;
  }
  const fields=[...document.querySelectorAll('textarea,input')];
  let estimated = false;
  fields.filter(f=>f!==file).forEach(f=>f.oninput=event=>{
    update();
    if (tool==='podcast-transcription-cost' && event.isTrusted && !estimated && !copy.disabled) {
      estimated = true;
      eventHit('estimate');
    }
  });
  byId('clear').onclick=()=>{
    fields.forEach(f=>{ if (f.type==='checkbox') f.checked=false; else f.value=''; });
    update();
  };
  if (file) file.onchange=async()=>{
    const f=file.files[0];
    input.value=''; update();
    if (!f) return;
    if (f.size>2000000) { status.textContent='Choose a subtitle file up to 2 MB.'; return; }
    const text=await f.text();
    if (file.files[0]===f) { input.value=text; update(); }
  };
  if (download) download.onclick=()=>save(new Blob([output.textContent],{type:'text/plain;charset=utf-8'}),'transcript.txt');
  copy.onclick=async()=>{
    try {
      const result=output.cloneNode(true);
      result.querySelectorAll('del,ins').forEach(el=>el.textContent=(el.tagName==='DEL'?'[-':'[+')+el.textContent+']');
      await navigator.clipboard.writeText(result.textContent);
      status.textContent='Copied.'; eventHit('copy');
    } catch { status.textContent='Select the result and copy it manually.'; }
  };
  update();
}
if (byId('days')) planner();
else if (byId('photo')) photoTool();
else if (byId('input')) textTool();
