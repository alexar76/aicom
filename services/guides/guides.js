'use strict';
const byId = id => document.getElementById(id);
const page = document.body.dataset.page;
const valid = (...fields) => fields.every(k => {
  const input = byId(k);
  return input.value.trim() && input.validity.valid;
});
const number = k => byId(k).valueAsNumber;
const format = n => n.toLocaleString('en-US');

// Count fixed actions only. Never log text, file names, URLs or document contents.
function count(action) {
  const params = new URLSearchParams({page:document.body.dataset.tool || page, action});
  if(window.mmPlacement) params.set("from",window.mmPlacement);
  if(document.documentElement.lang!=='en') params.set('lang',document.documentElement.lang);
  fetch('/services/event?' + params, {keepalive:true, credentials:'omit', cache:'no-store'}).catch(() => {});
}
document.querySelectorAll('[data-event]').forEach(a => a.onclick = () => count(a.dataset.event));
if (page === 'travel' && byId('used')) {
  let estimated = false;
  function estimate() {
    const ok = valid('used','days','extra');
    const mb = Math.ceil(number('used') * 7 / number('days') + number('extra'));
    byId('total').textContent = ok ? format(mb) + ' MB' : 'Check the values above';
    byId('meter').hidden = !ok;
    byId('meter').value = ok ? Math.min(mb, 1000) : 0;
    byId('reserve').textContent = !ok ? 'Use non-negative amounts and 1 to 365 whole days.' :
      mb > 1000 ? format(mb - 1000) + ' MB over this plan. Consider more data or plan for Wi-Fi.' :
      format(1000 - mb) + ' MB left out of 1,000 MB.';
    return ok;
  }
  document.querySelector('.tool').oninput = event => {
    if (estimate() && event.isTrusted && !estimated) { estimated = true; count('estimate'); }
  };
  estimate();
}
if (page === 'audio') {
  const quote = byId('quote');
  let estimated = false;
  function estimate() {
    const sec = number('minutes') * 60 + number('seconds');
    const ok = valid('minutes','seconds') && sec >= 6 && sec <= 86400;
    byId('total').textContent = ok ? (Math.ceil(sec/300)/100).toFixed(2) + ' USDC' : 'Check the length';
    byId('duration').textContent = ok ? format(sec) + ' seconds · ' + Math.ceil(sec/300) + ' five-minute billing block' + (sec > 300 ? 's' : '') :
      'Use whole minutes and seconds, from 6 seconds to 24 hours.';
    quote.hidden = !ok;
    if (ok) quote.hash = 'duration=' + sec;
    return ok;
  }
  let pending;
  function cancel() {
    if (pending) {
      pending.onloadedmetadata = pending.onerror = null;
      URL.revokeObjectURL(pending.src);
      pending = null;
    }
  }
  byId('file').onchange = e => {
    cancel();
    const file = e.target.files[0];
    byId('message').textContent = '';
    if (!file) return;
    byId('minutes').value = byId('seconds').value = '';
    estimate();
    byId('message').textContent = 'Reading the file length…';
    const media = pending = document.createElement('video');
    media.preload = 'metadata';
    media.onerror = () => {
      byId('message').textContent = 'Could not read the file length. Enter it manually.';
      cancel();
    };
    media.onloadedmetadata = () => {
      if (!Number.isFinite(media.duration)) return media.onerror();
      const sec = Math.ceil(media.duration);
      byId('minutes').value = Math.floor(sec/60);
      byId('seconds').value = sec%60;
      byId('message').textContent = 'Duration read locally, rounded up to whole seconds.';
      cancel();
      if (estimate() && e.isTrusted && !estimated) { estimated = true; count('estimate'); }
    };
    // An object URL for the chosen file is always blob:<this origin>/…; refuse anything else.
    // CodeQL js/xss-through-dom (#525) flags media.src; the blob: check is the control.
    const local = URL.createObjectURL(file);
    if (!local.startsWith('blob:')) return media.onerror();
    media.src = local;
  };
  document.querySelector('.inputs').oninput = event => {
    cancel();
    byId('file').value = '';
    byId('message').textContent = '';
    if (estimate() && event.isTrusted && !estimated) { estimated = true; count('estimate'); }
  };
  estimate();
}
const ocrUrl = 'https://modelmarket.dev/ai-market/v2/external-services/halowerk-ocr/ocr';
const sampleUrl = 'https://modelmarket.dev/services/sample.pdf';
function publicUrl(input) {
  try {
    const u = new URL(input);
    return u.protocol === 'https:' && !u.username && !u.password && !u.hash && !u.search;
  } catch { return false; }
}

function updateCode() {
  const pdf = page === 'documents';
  const scan = pdf && byId('scan') && !byId('scan').hidden;
  let input = scan ? '' : byId(pdf ? 'pdf' : 'query').value.trim();
  if (byId('site')) {
    const domain=byId('site').value.trim();
    const validSite=!domain || /^(?:[a-z0-9-]+[.])+[a-z]{2,63}$/i.test(domain);
    input = input && validSite ? input+(domain?' site:'+domain:'') : '';
    byId('searchWeb').hidden=!input;
    if(input) byId('searchWeb').href='https://duckduckgo.com/?q='+encodeURIComponent(input);
    else byId('searchWeb').removeAttribute('href');
  }
  const endpoint = pdf ? 'https://agent402.tools/api/pdf-info' : 'https://x402.tavily.com/search';
  const body = JSON.stringify(pdf ? {url:input} : {query:input});
  const ok = scan || (pdf ? publicUrl(input) : !!input);
  // Quote even embedded single quotes as literal data for POSIX shells.
  const quoted = "'" + body.replaceAll("'", "'\\''") + "'";
  const request = scan ?
    `curl -fsS ${sampleUrl} |\npython3 -c 'import sys,json,base64; pdf=sys.stdin.buffer.read(); assert pdf.startswith(b"%PDF-"); print(json.dumps(dict(mime="application/pdf",image_base64=base64.b64encode(pdf).decode())))' |\ncurl -i -H 'Content-Type: application/json' --data-binary @- ${ocrUrl}` :
    `curl -i -H 'Content-Type: application/json' -d ${quoted} ${endpoint}`;
  byId('code').textContent = ok ? request :
    pdf ? 'Enter a public HTTPS link without credentials, query parameters or a fragment.' : 'Enter a search question.';
  const copy = document.querySelector('[data-copy=code]');
  copy.disabled = !ok;
  copy.nextElementSibling.textContent = '';
}

if (page === 'documents') {
  if(byId('info')) for (const id of ['info','ocr']) byId(id).onclick = () => {
    byId('scan').hidden = id !== 'ocr';
    byId('meta').hidden = id === 'ocr';
    for (const b of ['info','ocr']) byId(b).setAttribute('aria-pressed',String(id === b));
    updateCode();
  };
  if(byId('pdf')) byId('pdf').oninput = updateCode;
  updateCode();
  if(byId('ocrQuote')) byId('ocrQuote').onclick = async function () {
    const status = byId('ocrStatus');
    this.disabled = true;
    status.textContent = 'Checking the price…';
    try {
      const options = {signal:AbortSignal.timeout(24000), credentials:'omit', redirect:'error', cache:'no-store'};
      const file = await fetch(sampleUrl, options);
      if (!file.ok) throw Error();
      const bytes = new Uint8Array(await file.arrayBuffer());
      const digest = [...new Uint8Array(await crypto.subtle.digest('SHA-256',bytes))]
        .map(n => n.toString(16).padStart(2,'0')).join('');
      if (digest !== '4123b58c920baff11e27c661c8eedbfb86057e654f4fb6e9e4777d3288f44a88') throw Error();
      const body = JSON.stringify({mime:'application/pdf', image_base64:btoa(String.fromCharCode(...bytes))});
      const res = await fetch(ocrUrl,{...options,method:'POST',headers:{'Content-Type':'application/json'},body});
      if (res.status !== 402) throw Error();
      const data = JSON.parse(atob(res.headers.get('payment-required')));
      const offer = data.accepts.find(o => o.network === 'eip155:8453' && o.scheme === 'exact' &&
        o.asset.toLowerCase() === '0x833589fcd6edb6e08f4c7c32d4f71b54bda02913' &&
        o.payTo.toLowerCase() === '0x2880edfff13100677bf97a3cbdf3bc34771c4e5e');
      if (data.resource.url !== 'https://doc.halowerk.com/ocr' || data.quote.file_sha256 !== digest ||
          data.quote.pages_total !== 1 || !/^[1-9]\d{0,8}$/.test(offer.amount) ||
          Number(offer.amount)/1e6 !== Number(data.quote.total_usdc)) throw Error();
      status.textContent = 'HALOWERK quoted ' + Number(offer.amount)/1e6 + ' USDC on Base for this page. No payment sent.';
      count('ocr-quoted');
    } catch {
      status.textContent = 'Could not verify the current quote. Check the provider’s terms before paying.';
      count('ocr-unavailable');
    } finally { this.disabled = false; }
  };
}
if (page === 'research') {
  if(byId('site')) byId('site').oninput = updateCode;
  byId('query').oninput = updateCode;
  updateCode();
}
document.querySelectorAll('[data-copy]').forEach(button => button.onclick = async () => {
  const status = button.nextElementSibling;
  const cite = button.dataset.copy === 'citation';
  let text;
  if (cite) {
    if (!valid('title','source','finding') || !publicUrl(byId('source').value)) {
      status.textContent = 'Add a title, a public HTTPS URL without parameters and your finding.';
      return;
    }
    text = byId('finding').value.trim() + '\n' + byId('title').value.trim() + ' — ' +
      byId('source').value.trim() + ' (accessed ' + new Date().toISOString().slice(0,10) + ' UTC)';
  } else text = byId('code').textContent;
  try {
    await navigator.clipboard.writeText(text);
    status.textContent = 'Copied.';
    count(cite ? 'citation' : page === 'research' ? 'search-command' :
      (!byId('scan') || byId('scan').hidden) ? 'info-command' : 'ocr-command');
  } catch { status.textContent = cite ? text : 'Select the command above and copy it manually.'; }
});
