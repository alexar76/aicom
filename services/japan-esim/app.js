'use strict';

// Entry channels, the same list as in services/guides/portal.js.
const channels = 'school metis portal market examples free-tools mcp-tools argus-chat community widget widget-not-so-innocents-japan partner telegram youtube pinterest bluesky x qiita kaggle speechischeap saascity shop-home shop-country shop-jp hestia operator-kit kit-integrations kit-cases blog-home blog-kit blog-argus blog-prices blog-bus blog-refund blog-transcript blog-sellers blog-survey blog-buyers devto-kit devto-argus devto-prices devto-pilots devto-bus devto-refund devto-survey devto-transcript devto-sellers devto-buyers japan-guide podcast-quote share freight-booker freight-majana freight-izy freight-dci freight-loadlinkers freight-blog freight-devto freight-bluesky freight-linkedin freight-partner'.split(' ');
const sources = new Set(['services', 'travel', 'destinations', ...channels]);
const query = new URLSearchParams(location.search);
const tag = query.get('from');
const source = sources.has(tag) ? tag : 'other';
// Our own links carry the entry channel in ch. It stays in our access log; seller links never get it.
const entry = query.getAll('ch');
const channel = entry.length === 1 && channels.includes(entry[0]) ? entry[0] : '';
const providers = ['tutu', 'atli'];
const plans = new Map();
const refresh = document.querySelector('#refresh');
const summary = document.querySelector('#summary');
const money = cents => '$' + (cents / 100).toFixed(2);
let expiryTimer;

function logEvent(provider, action, placement) {
  const params = new URLSearchParams({from: source, action, provider});
  if (placement) params.set('placement', placement);
  if (channel) params.set('ch', channel);
  fetch('/services/esim/japan/event?' + params, {keepalive: true, cache: 'no-store'}).catch(() => {});
}

function validate(provider, q) {
  if (q.country !== 'JP' || q.data_gb !== 1 || q.validity_days !== 7 || q.currency !== 'USD' ||
      !/^\d{1,4}(\.\d{1,2})?$/.test(q.price)) throw Error('Unexpected quote');
  const cents = Math.round(Number(q.price) * 100);
  const checked = Date.parse(q.fetched_at);
  let expires;
  if (provider === 'tutu') {
    if (q.seller !== 'Tutu eSIM' || q.plan_id !== 'JP-1-7' || !/^[a-f0-9]{16}$/.test(q.quote_id) ||
        q.checkout_url !== 'https://tutuesim.com/en/esim/japan/?src=aimarket&plan=JP-1-7&mmq=' + q.quote_id)
      throw Error('Unexpected Tutu link');
    // Local display window. Tutu does not promise a price lock.
    expires = checked + 15 * 60 * 1000;
  } else {
    const id = '59dff4c7-c8fa-4a2e-a393-54cfb5ba8063';
    if (q.seller !== 'Atli' || q.plan_id !== id ||
        q.checkout_url !== 'https://app.heyatli.com/explore/jp/' + id + '?referral=MODELMARKET')
      throw Error('Unexpected Atli link');
    expires = Math.min(Date.parse(q.expires_at), checked + 86400000);
  }
  if (!(cents > 0 && checked <= Date.now() + 60000 && expires > Date.now() && expires > checked))
    throw Error('Invalid price or timestamp');
  return {cents, checked, expires, url: q.checkout_url};
}

function render() {
  clearTimeout(expiryTimer);
  const now = Date.now();
  let nextExpiry = Infinity;
  for (const [provider, plan] of plans) {
    if (!plan) continue;
    if (plan.expires <= now) plans.set(provider, null);
    else nextExpiry = Math.min(nextExpiry, plan.expires);
  }
  if (Number.isFinite(nextExpiry)) expiryTimer = setTimeout(render, nextExpiry - now + 1);
  const tutu = plans.get('tutu');
  const atli = plans.get('atli');
  const diff = tutu && atli ? tutu.cents - atli.cents : null;
  let lower;
  if (diff === null) {
    summary.textContent = plans.size < 2 ? 'Checking prices…' :
      tutu || atli ? 'One price available' : 'Prices unavailable';
  } else if (diff === 0) {
    summary.textContent = 'Both plans cost ' + money(tutu.cents);
  } else {
    lower = diff < 0 ? 'tutu' : 'atli';
    summary.textContent = (diff < 0 ? 'Tutu' : 'Atli') + ' costs ' + money(Math.abs(diff)) + ' less';
  }
  for (const provider of providers) {
    const card = document.getElementById(provider);
    const plan = plans.get(provider);
    const price = card.querySelector('strong');
    const link = card.querySelector('.cta');
    card.classList.toggle('lower', provider === lower);
    card.querySelector('.badge').hidden = provider !== lower;
    price.classList.toggle('missing', !plan);
    price.textContent = plan ? money(plan.cents) : plan === null ? 'Unavailable' : '—';
    card.querySelector('.rate span').textContent = plan ? '≈ ' + money(Math.round(plan.cents / 7)) + ' per day' : '';
    card.querySelector('.checked').textContent = plan ?
      'Checked ' + new Date(plan.checked).toISOString().slice(0, 16).replace('T', ' ') + ' UTC' :
      plan === null ? 'Refresh to check again.' : 'Checking price…';
    if (plan) {
      link.href = plan.url;
      link.removeAttribute('aria-disabled');
    } else {
      link.removeAttribute('href');
      link.setAttribute('aria-disabled', 'true');
    }
  }
}

async function requestPlan(provider, mode) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 15000);
  const query = new URLSearchParams({via: 'japan', from: source, mode});
  if (channel) query.set('ch', channel);
  try {
    const response = await fetch('/ai-market/v2/external-services/' + provider + '-esim/quote?' + query,
      {signal: controller.signal, cache: 'no-store'});
    if (!response.ok) throw Error('Price unavailable');
    plans.set(provider, validate(provider, await response.json()));
  } catch {
    plans.set(provider, null);
  } finally {
    clearTimeout(timeout);
    render();
    logEvent(provider, plans.get(provider) ? 'ready' : 'unavailable');
  }
}

async function loadPrices(mode) {
  refresh.disabled = true;
  plans.clear();
  render();
  await Promise.all(providers.map(p => requestPlan(p, mode)));
  refresh.disabled = false;
}

for (const provider of providers) {
  const link = document.querySelector('#' + provider + ' .cta');
  function track(event) {
    if (event.type === 'auxclick' && event.button !== 1) return;
    if (!(plans.get(provider)?.expires > Date.now())) {
      event.preventDefault();
      render();
      return;
    }
    logEvent(provider, 'outbound', 'card');
  }
  link.addEventListener('click', track);
  link.addEventListener('auxclick', track);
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

// Plans from 1 to 20 GB, and the cheapest one that covers the trip (2026-12-19). The live quote above covers 1 GB for
// seven days only, and a visitor with a longer trip or more data had nothing to choose. services/guides/prices.py
// writes plans.json twice a day from the sellers' public catalogues, the same source as the other country pages.
const plansBox = document.querySelector('#plans');
const PLAN_LINKS = {tutu: 'https://tutuesim.com/en/esim/japan/?src=aimarket&plan=', atli: 'https://app.heyatli.com/explore/jp/'};
let catalogue = [];
let catalogueTime;
function freshCatalogue() {
  const age = Date.now() - catalogueTime;
  return Number.isFinite(age) && age >= -60000 && age <= 48 * 3600000;
}
function trackPlan(link, provider, placement) {
  function clicked(event) {
    if (event.type === 'auxclick' && event.button !== 1) return;
    if (placement === 'recommendation' && !freshCatalogue()) {
      event.preventDefault();
      fitPlan();
      return;
    }
    logEvent(provider, 'outbound', placement);
  }
  link.addEventListener('click', clicked);
  link.addEventListener('auxclick', clicked);
}
for (const link of document.querySelectorAll('#faq a[href]')) {
  if (link.hostname === 'tutuesim.com') trackPlan(link, 'tutu', 'faq');
  if (link.hostname === 'heyatli.com') trackPlan(link, 'atli', 'faq');
}

function plainPlan(raw) {
  if (!Number.isInteger(raw.gb) || !Number.isInteger(raw.days) || raw.gb < 1 || raw.days < 1) throw Error('Unexpected plan');
  const plan = {gb: raw.gb, days: raw.days};
  for (const provider of providers) {
    const offer = raw[provider];
    if (!offer) continue;
    const ok = Number.isInteger(offer.cents) && offer.cents > 0 && typeof offer.url === 'string' &&
      offer.url.startsWith(PLAN_LINKS[provider]) && (provider === 'tutu' || offer.url.endsWith('?referral=MODELMARKET'));
    if (!ok) throw Error('Unexpected offer');
    plan[provider] = offer;
  }
  return plan;
}

function fitPlan() {
  const inputs = ['#days', '#daily', '#extra'].map(id => plansBox.querySelector(id));
  const [days, daily, extra] = inputs.map(f => f.valueAsNumber);
  const budget = plansBox.querySelector('#budget');
  const pick = plansBox.querySelector('#pick');
  const action = plansBox.querySelector('#open-plan');
  action?.remove();
  for (const cell of plansBox.querySelectorAll('.fits')) cell.classList.remove('fits');
  if (inputs.some(f => !f.value || !f.validity.valid)) {
    budget.textContent = '';
    pick.textContent = 'Use whole numbers for days and data. Enter zero if there are no downloads.';
    return;
  }
  const total = days * daily + extra;
  budget.textContent = total.toLocaleString('en-US') + ' MB · ' + days + ' days';
  if (!freshCatalogue()) {
    pick.textContent = 'Check the latest prices with the sellers before choosing a plan.';
    return;
  }
  let best = null;
  for (const plan of catalogue) {
    if (plan.gb * 1000 < total || plan.days < days) continue;
    for (const provider of providers) {
      const offer = plan[provider];
      if (offer && (!best || offer.cents < best.offer.cents)) best = {offer, plan, provider};
    }
  }
  if (!best) {
    pick.textContent = 'No single plan shown covers this trip. Check longer or larger packages with the sellers.';
    return;
  }
  pick.textContent = 'Lowest listed price that fits · $' + (best.offer.cents / 100).toFixed(2) + ' · ' +
    (best.provider === 'tutu' ? 'Tutu' : 'Atli') + ' ' + best.plan.gb + ' GB / ' + best.plan.days + ' days';
  const link = document.createElement('a');
  link.id = 'open-plan';
  link.className = 'button';
  link.target = '_blank';
  link.rel = best.provider === 'atli' ? 'sponsored noopener noreferrer' : 'noopener noreferrer';
  link.href = best.offer.url;
  link.textContent = 'View plan on ' + (best.provider === 'tutu' ? 'Tutu' : 'Atli') + ' · ' + money(best.offer.cents) + ' ↗';
  trackPlan(link, best.provider, 'recommendation');
  pick.parentElement.after(link);
  const row = plansBox.querySelector('tr[data-gb="' + best.plan.gb + '"][data-days="' + best.plan.days + '"]');
  row?.querySelector('th').classList.add('fits');
  row?.querySelector('td[data-provider="' + best.provider + '"]').classList.add('fits');
}

async function loadCatalogue() {
  let data;
  try {
    const response = await fetch('/services/esim/japan/plans.json', {cache: 'no-cache'});
    if (!response.ok) return;
    data = await response.json();
    if (!Array.isArray(data.plans) || typeof data.checked !== 'string') return;
    catalogue = data.plans.map(plainPlan);
  } catch {
    return;
  }
  const body = plansBox.querySelector('tbody');
  body.replaceChildren();
  for (const plan of catalogue) {
    const row = document.createElement('tr');
    row.dataset.gb = plan.gb;
    row.dataset.days = plan.days;
    const head = document.createElement('th');
    head.scope = 'row';
    const sub = document.createElement('span');
    sub.textContent = plan.days + ' days';
    head.append(plan.gb + ' GB', sub);
    row.append(head);
    for (const provider of providers) {
      const cell = document.createElement('td');
      cell.dataset.provider = provider;
      const offer = plan[provider];
      if (offer) {
        const link = document.createElement('a');
        link.href = offer.url;
        link.target = '_blank';
        link.rel = provider === 'atli' ? 'sponsored noopener noreferrer' : 'noopener noreferrer';
        link.textContent = money(offer.cents) + ' ↗';
        trackPlan(link, provider, 'table');
        cell.append(link);
      } else {
        cell.textContent = '—';
      }
      row.append(cell);
    }
    body.append(row);
  }
  const checked = plansBox.querySelector('#plans-checked');
  checked.textContent = data.checked;
  catalogueTime = Date.parse(String(data.checked).replace(' UTC', 'Z').replace(' ', 'T'));
  const age = Date.now() - catalogueTime;
  if (age > 2 * 86400000) checked.textContent += ' · ' + 'These prices are over two days old. Check both sellers for current offers.';
  const fields = ['#days', '#daily', '#extra'].map(id => plansBox.querySelector(id));
  tripFromLink(fields);
  let estimated = false;
  for (const field of fields) field.addEventListener('input', event => {
    fitPlan();
    if (event.isTrusted && !estimated && plansBox.querySelector('#budget').textContent) {
      estimated = true;
      logEvent('-', 'estimate');
    }
  });
  plansBox.querySelector('#shareTrip')?.addEventListener('click', () => shareTrip(fields, '#176753', () => {
    const params = new URLSearchParams({page: 'japan', action: 'share-trip', from: source});
    if (channel) params.set('ch', channel);
    fetch('/services/event?' + params, {keepalive: true, cache: 'no-store', credentials: 'omit'}).catch(() => {});
  }));
  plansBox.hidden = false;
  fitPlan();
  window.addEventListener('pageshow', fitPlan);
  document.addEventListener('visibilitychange', fitPlan);
}

window.addEventListener('pageshow', render);
document.addEventListener('visibilitychange', render);
refresh.addEventListener('click', () => loadPrices('refresh'));
loadPrices('auto');
if (plansBox) loadCatalogue();
