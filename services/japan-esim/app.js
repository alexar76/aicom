'use strict';

const sources = new Set(['blog-kit', 'blog-prices', 'blog-argus',
  'devto-kit', 'devto-prices', 'devto-argus', 'devto-pilots', 'bluesky',
  'qiita', 'shop-home', 'shop-jp', 'operator-kit', 'hestia', 'services', 'travel', 'destinations']);
const tag = new URLSearchParams(location.search).get('from');
const source = sources.has(tag) ? tag : 'other';
const providers = ['tutu', 'atli'];
const plans = new Map();
const refresh = document.querySelector('#refresh');
const summary = document.querySelector('#summary');
const money = cents => '$' + (cents / 100).toFixed(2);
let expiryTimer;

function logEvent(provider, action) {
  const params = new URLSearchParams({from: source, action, provider});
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
    logEvent(provider, 'outbound');
  }
  link.addEventListener('click', track);
  link.addEventListener('auxclick', track);
}
window.addEventListener('pageshow', render);
document.addEventListener('visibilitychange', render);
refresh.addEventListener('click', () => loadPrices('refresh'));
loadPrices('auto');
