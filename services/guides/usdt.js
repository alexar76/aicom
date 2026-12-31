'use strict';
// The same sum as usdt.py: the cheapest plan that covers the trip plus one USDT transfer. Everything is in the page.
// Shop rules, country addresses and card URLs become link hrefs. Only https: without userinfo is allowed,
// so a javascript: or http: value in the page JSON cannot become a click target.
function usdtHttpsLink(href, base) {
  try {
    const u = new URL(String(href), base || 'https://modelmarket.dev');
    if (u.protocol !== 'https:' || u.username || u.password) return '';
    return u.href;
  } catch (e) {
    return '';
  }
}
if (typeof document !== 'undefined') (() => {
  const id = key => document.getElementById(key);
  const data = JSON.parse(id('usdtData').textContent), t = data.text;
  const country = id('usdtCountry'), gb = id('usdtGb'), days = id('usdtDays'), net = id('usdtNet'), fee = id('usdtFee');
  const usd = cents => {
    const s = cents > 0 && cents < .95 ? '<$0.01' : '$' + (cents / 100).toFixed(2);
    return data.lang === 'fr' ? s.replace('.', ',') : s;
  };
  const short = n => data.label[n].split(' (')[0];
  const el = (tag, name, text) => {
    const e = document.createElement(tag);
    if (name) e.className = name;
    if (text !== undefined) e.textContent = text;
    return e;
  };
  const link = (href, text, action, rel) => {
    const safe = usdtHttpsLink(href, location.origin);
    if (!safe) return document.createTextNode(text);
    const a = el('a', '', text);
    a.href = safe; a.rel = rel; a.dataset.action = action;
    return a;
  };
  const report = action => {
    const params = new URLSearchParams({page: 'pay-with-usdt', action});
    if (window.mmPlacement) params.set('from', window.mmPlacement);
    fetch('/services/event?' + params, {keepalive: true, credentials: 'omit', cache: 'no-store'}).catch(() => {});
  };
  const quote = (shop, slug, size, length, where, own) => {
    const info = data.shops[shop], row = (data.prices[shop] || {})[slug];
    if (!row) return 'noCountry';
    let plan = null, pay, left = 0;
    if (typeof row[0] === 'number') {
      const used = Math.ceil(row[0] * size);
      pay = Math.max(info.top, used) + info.setup;
      left = Math.max(info.top, used) - used;
    } else {
      const fits = row[0].filter(p => p[0] >= size && p[1] >= length).sort((a, b) => a[2] - b[2] || b[0] - a[0] || b[1] - a[1]);
      if (!fits.length) return 'noPlan';
      plan = fits[0]; pay = plan[2];
    }
    if (where === 'exchange') return {shop, pay, plan, left, setup: info.setup, fee: own, net: '', total: pay + own, read: row[1]};
    let nets = info.nets.filter(n => data.fees[n] && (where === 'any' || where === n));
    if (!nets.length) return 'noNetwork';
    nets = nets.filter(n => pay >= (info.min[n] || 0));
    if (!nets.length) return 'tooSmall';
    const n = nets.reduce((a, b) => data.fees[b][0] < data.fees[a][0] ? b : a), cost = data.fees[n][0] * 100;
    return {shop, pay, plan, left, setup: info.setup, fee: cost, net: n, total: pay + cost, read: row[1]};
  };
  window.usdtQuote = quote;  // the tests compare it with usdt.py
  const describe = o => o.plan ? o.plan[0] + ' ' + data.gb + ' · ' + o.plan[1] + ' ' + data.days
    : gb.value + ' ' + data.gb + (o.left ? ' + ' + usd(o.left) + ' ' + t.left : '');
  const address = (shop, slug) => data.address[shop][0].replace('{}', data.address[shop][1][slug] || slug);
  const bar = (o, most) => {
    const ns = 'http://www.w3.org/2000/svg', svg = document.createElementNS(ns, 'svg');
    svg.setAttribute('viewBox', '0 0 100 5'); svg.setAttribute('preserveAspectRatio', 'none'); svg.setAttribute('aria-hidden', 'true');
    let x = 0;
    for (const [name, value] of [['bar-plan', o.pay], ['bar-fee', o.fee]]) {
      const r = document.createElementNS(ns, 'rect'), w = value / most * 100;
      r.setAttribute('class', name); r.setAttribute('x', x); r.setAttribute('width', w); r.setAttribute('height', 5);
      svg.append(r); x += w;
    }
    return svg;
  };
  const card = (o, slug, most, first) => {
    const info = data.shops[o.shop], li = el('li', first ? 'first' : ''), head = el('div', 'usdt-row');
    const names = el('div'); names.append(el('h3', '', info.name), el('p', '', describe(o)));
    const sums = el('div', 'usdt-sum');
    sums.append(el('strong', '', usd(o.total)), el('small', '', usd(o.pay) + ' ' + t.plan + ' + ' + usd(o.fee) + ' ' + t.fee));
    head.append(names, sums); li.append(head, bar(o, most));
    const notes = [];
    if (o.net === 'tron') notes.push('+' + usd((data.fees.tron[1] - data.fees.tron[0]) * 100) + ' ' + t.newAddress);
    if (o.setup) notes.push(t.setup + ' ' + usd(o.setup));
    if (notes.length) li.append(el('p', 'usdt-note', notes.join(' · ')));
    const more = el('details'), list = el('dl');
    more.append(el('summary', '', t.terms));
    for (const [k, v] of [[t.needs, info.needs], [t.refunds, info.refund], [t.read, o.read]]) list.append(el('dt', '', k), el('dd', '', v));
    more.append(list, link(info.rules, t.rules + ' ↗', 'usdt-rules', 'nofollow noopener'));
    const foot = el('div', 'usdt-foot');
    foot.append(el('span', '', o.net ? data.label[o.net] : info.nets.map(short).join(', ')), link(address(o.shop, slug), t.open + ' ↗', 'usdt-' + o.shop, 'nofollow noopener'));
    li.append(foot, more);
    return li;
  };
  const draw = () => {
    const slug = country.value, size = Number(gb.value), length = Math.floor(Number(days.value)), own = Number(fee.value) * 100;
    id('usdtFeeBox').hidden = net.value !== 'exchange';
    const list = id('usdtList'), ok = days.value && days.validity.valid && (net.value !== 'exchange' || (fee.value && fee.validity.valid));
    list.replaceChildren();
    id('usdtWhy').textContent = id('usdtTron').textContent = '';
    id('usdtTotal').textContent = '—';
    id('usdtCards').hidden = true;
    if (!ok) return;
    const all = Object.keys(data.shops).map(s => [s, quote(s, slug, size, length, net.value, own)]);
    const offers = all.filter(a => typeof a[1] !== 'string').map(a => a[1]).sort((a, b) => a.total - b.total);
    if (offers.length) {
      const o = offers[0], most = offers[offers.length - 1].total;
      id('usdtTotal').textContent = usd(o.total) + ' · ' + data.shops[o.shop].name;
      id('usdtWhy').textContent = describe(o) + ': ' + usd(o.pay) + ' ' + t.plan + ' + ' + usd(o.fee) + ' ' + t.fee + (o.net ? ' ' + t.via + ' ' + short(o.net) : '');
      const tron = net.value === 'any' && o.net !== 'tron' && quote(o.shop, slug, size, length, 'tron', 0);
      if (tron && typeof tron !== 'string') id('usdtTron').textContent = t.tronSame + ': ' + usd(tron.total) + '–' + usd(tron.pay + data.fees.tron[1] * 100).slice(1);
      list.append(...offers.map((q, i) => card(q, slug, most, !i)));
    }
    for (const [s, why] of all.filter(a => typeof a[1] === 'string')) {
      const li = el('li', 'off'); li.append(el('b', '', data.shops[s].name), el('span', '', t[why])); list.append(li);
    }
    const byCard = ['tutu', 'atli'].map(s => (data.cards[slug] || []).filter(p => p[2] === s && p[0] >= size && p[1] >= length).sort((a, b) => a[3] - b[3])[0]).filter(Boolean);
    if (byCard.length) {
      const p = id('usdtCards'); p.hidden = false;
      p.replaceChildren(el('b', '', t.card + ': '));
      byCard.forEach((c, i) => p.append(i ? ' · ' : '', link(c[4], (c[2] === 'tutu' ? 'Tutu ' : 'Atli ') + usd(c[3]) + ' ↗', c[2], 'sponsored')));
    }
  };
  const go = slug => { if ([...country.options].some(o => o.value === slug)) { country.value = slug; draw(); } };
  id('usdtForm').addEventListener('submit', e => e.preventDefault());
  for (const field of [country, gb, days, net, fee]) field.addEventListener('input', draw);
  let used = false;
  id('usdtForm').addEventListener('change', () => { if (!used) { used = true; report('estimate'); } });
  document.addEventListener('click', e => {
    const a = e.target instanceof Element && e.target.closest('a[data-action]');
    if (a) report(a.dataset.action);
  });
  addEventListener('hashchange', () => { go(location.hash.slice(1)); id('usdtForm').scrollIntoView({block: 'center'}); });
  addEventListener('pageshow', draw);
  go(location.hash.slice(1));
  draw();
})();
if (typeof module === 'object' && module.exports) module.exports = { usdtHttpsLink };
