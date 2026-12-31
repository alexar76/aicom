'use strict';
// What would it cost to transcribe a whole podcast (2026-12-19). The feed service (server.py, behind nginx) finds the
// show in Apple's directory and adds up its episodes; this page shows the result and makes a card to share.
const $ = s => document.querySelector(s);
// Entry channels, the same list as in services/guides/portal.js.
const channels = 'school metis portal market examples free-tools mcp-tools argus-chat community widget widget-not-so-innocents-japan partner telegram youtube pinterest bluesky x qiita kaggle speechischeap saascity shop-home shop-country shop-jp hestia operator-kit kit-integrations kit-cases blog-home blog-kit blog-argus blog-prices blog-bus blog-refund blog-transcript blog-sellers blog-survey blog-buyers devto-kit devto-argus devto-prices devto-pilots devto-bus devto-refund devto-survey devto-transcript devto-sellers devto-buyers japan-guide podcast-quote share freight-booker freight-majana freight-izy freight-dci freight-loadlinkers freight-blog freight-devto freight-bluesky freight-linkedin freight-partner'.split(' ');
const query = new URLSearchParams(location.search);
const from = channels.includes(query.get('from')) ? query.get('from') : 'other';
const entry = query.getAll('ch');
const channel = entry.length === 1 && channels.includes(entry[0]) ? entry[0] : '';
const ARTWORK = /^https:\/\/is\d+-ssl\.mzstatic\.com\//;
let current = null;

// Only fixed labels and the show's directory number reach the access log, never what was typed.
function hit(action, kind) {
  const params = new URLSearchParams({from, action, kind});
  if (channel) params.set('ch', channel);
  fetch('/services/podcast-catalogue/event?' + params, {cache: 'no-store', credentials: 'omit', keepalive: true}).catch(() => {});
}

const usd = n => '$' + n.toLocaleString('en-US', {minimumFractionDigits: 2, maximumFractionDigits: 2});
const whole = n => Math.round(n).toLocaleString('en-US');
const decimal = n => n.toLocaleString('en-US', {maximumFractionDigits: 1});

// Median audio/wall-clock ratios measured on the MacBook Air M4, rounded to one decimal.
const WHISPER_SPEEDS = {'base.en': 28.8, 'small.en': 13.5};
const speed = $('#whisperSpeed');
const model = $('#whisperModel');
speed.value = WHISPER_SPEEDS[model.value];

function numericValue(input, min, max) {
  const value = input.valueAsNumber;
  return Number.isFinite(value) && value >= min && value <= max ? value : null;
}

function renderLocal() {
  if (!current) return;
  const rate = numericValue(speed, 0.01, 1000);
  const watts = numericValue($('#whisperPower'), 0, 10000);
  const tariff = numericValue($('#whisperTariff'), 0, 100);
  const energy = $('#whisperEnergy');
  if (rate === null || !Number.isFinite(current.seconds) || current.seconds < 0) {
    $('#whisperTime').textContent = 'Enter a valid speed';
    energy.textContent = 'A valid processing speed is required.';
    return;
  }
  const hours = current.seconds / 3600 / rate;
  $('#whisperTime').textContent = hours < 1 ? decimal(hours * 60) + ' min' :
    decimal(hours) + ' h' + (hours >= 24 ? ' · ' + decimal(hours / 24) + ' days nonstop' : '');
  if (watts === null || tariff === null) {
    energy.textContent = 'Enter your power and electricity price.';
  } else {
    const kwh = hours * watts / 1000;
    energy.textContent = kwh.toLocaleString('en-US', {maximumFractionDigits: 3}) + ' kWh · ' + usd(kwh * tariff) + ' estimated electricity';
  }
}

model.addEventListener('change', () => {
  if (model.value !== 'custom') speed.value = WHISPER_SPEEDS[model.value];
  renderLocal();
});
speed.addEventListener('input', () => {
  model.value = 'custom';
  renderLocal();
});
$('#whisperPower').addEventListener('input', renderLocal);
$('#whisperTariff').addEventListener('input', renderLocal);

async function getJson(url) {
  const res = await fetch(url, {credentials: 'omit'});
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw Error(data.error || 'The podcast directory is not answering. Try again later.');
  return data;
}

function art(img, url) {
  if (url && ARTWORK.test(url)) {
    img.src = url;
    img.hidden = false;
  } else {
    img.hidden = true;
  }
}

$('#podcastFind').addEventListener('submit', async event => {
  event.preventDefault();
  const term = $('#q').value.trim();
  if (term.length < 2) return;
  $('#go').disabled = true;
  $('#status').textContent = 'Searching…';
  $('#results').replaceChildren();
  hit('search', 'name');
  try {
    const {results} = await getJson('/services/podcast-catalogue/search?q=' + encodeURIComponent(term));
    $('#status').textContent = results.length ? 'Choose your show:' : 'No podcast found. Try the exact name.';
    for (const show of results) {
      const item = document.createElement('li');
      const button = document.createElement('button');
      button.type = 'button';
      const img = document.createElement('img');
      img.alt = '';
      img.width = img.height = 52;
      art(img, show.artwork);
      const text = document.createElement('span');
      const name = document.createElement('b');
      name.textContent = show.name;
      const meta = document.createElement('small');
      meta.textContent = show.artist + (show.episodes ? ' · ' + whole(show.episodes) + ' listed by Apple' : '');
      text.append(name, meta);
      button.append(img, text);
      button.addEventListener('click', () => loadShow(show.id));
      item.append(button);
      $('#results').append(item);
    }
  } catch (err) {
    $('#status').textContent = err.message;
  } finally {
    $('#go').disabled = false;
  }
});

async function loadShow(id) {
  $('#status').textContent = 'Reading linked RSS pages and checking for repeats…';
  $('#result').hidden = true;
  try {
    const show = await getJson('/services/podcast-catalogue/feed?v=2&id=' + encodeURIComponent(id));
    current = show;
    render(show);
    const params = new URLSearchParams(location.search);
    params.set('id', show.id);
    history.replaceState(null, '', location.pathname + '?' + params);
    $('#status').textContent = '';
    // On a phone the result sat below the list of shows, out of sight: drop the list and bring the result up.
    $('#results').replaceChildren();
    $('#result').scrollIntoView({block: 'start'});
    hit('result', 'catalogue');
  } catch (err) {
    $('#status').textContent = err.message;
  }
}

function render(show) {
  art($('#art'), show.artwork);
  $('#name').textContent = show.name;
  $('#artist').textContent = show.artist;
  $('#total').textContent = usd(show.card_usd);
  $('#line').textContent = 'to transcribe ' + (show.missing ? whole(show.with_length) + ' of ' + whole(show.episodes) : 'all ' + whole(show.episodes)) +
    ' episodes · ' + whole(show.hours) + ' hours of audio at Speech is Cheap’s card rate';
  const facts = [
    ['Public RSS', whole(show.pages) + (show.pages === 1 ? ' page' : ' pages') + ' · ' +
      whole(show.duplicates) + (show.duplicates === 1 ? ' duplicate skipped' : ' duplicates skipped')],
    ['By card', usd(show.card_usd) + ' at $0.002 per audio minute'],
    ['As x402 jobs', usd(show.x402_usd) + ' in USDC, 0.01 per started five minutes of each file'],
    ['Average episode', whole(show.average_minutes) + ' min · longest ' + whole(show.longest_minutes) + ' min'],
  ];
  if (show.first && show.last) facts.push(['Episodes from', show.first + ' to ' + show.last]);
  if (show.missing) facts.push(['Without a length', whole(show.missing) + ' episodes, not counted']);
  $('#facts').replaceChildren(...facts.flatMap(([k, v]) => {
    const dt = document.createElement('dt');
    dt.textContent = k;
    const dd = document.createElement('dd');
    dd.textContent = v;
    return [dt, dd];
  }));
  renderLocal();
  const recent = Array.isArray(show.recent) ? show.recent : [];
  $('#episodeOptions').hidden = !recent.length;
  const select = $('#episode');
  select.replaceChildren(...recent.map((episode, index) => {
    const option = document.createElement('option');
    option.value = index;
    option.textContent = episode.title + ' · ' + Math.ceil(episode.seconds / 60) + ' min';
    return option;
  }));
  const updateEpisode = () => {
    const episode = recent[Number(select.value)];
    if (!episode) return;
    const target = new URL('/services/transcription?from=podcast', location.origin);
    if (channel || from !== 'other') target.searchParams.set('ch', channel || from);
    target.hash = new URLSearchParams({duration: episode.seconds, media: episode.url}).toString();
    $('#episodeQuote').href = target.href;
  };
  select.onchange = updateEpisode;
  if (recent.length) updateEpisode();
  $('#fine').textContent = 'Lengths as the feed declares them, read ' + show.checked +
    '. The public feed may omit older or subscriber-only episodes. Prices checked 17 December 2026. The price at the time of the job applies. Nothing is transcribed or charged here.';
  $('#download').hidden = true;
  $('#shareStatus').textContent = '';
  $('#result').hidden = false;
}
$('#episodeQuote').addEventListener('click', () => hit('episode', 'quote'));

function lines(ctx, text, width) {
  const out = [];
  let line = '';
  for (const word of text.split(' ')) {
    const next = line ? line + ' ' + word : word;
    if (ctx.measureText(next).width > width && line) {
      out.push(line);
      line = word;
    } else {
      line = next;
    }
  }
  if (line) out.push(line);
  return out.slice(0, 3);
}

function card(show) {
  const c = document.createElement('canvas');
  c.width = c.height = 1080;
  const ctx = c.getContext('2d');
  ctx.fillStyle = '#f8f7f1';
  ctx.fillRect(0, 0, 1080, 1080);
  ctx.fillStyle = '#543ea8';
  ctx.fillRect(0, 0, 1080, 18);
  ctx.fillStyle = '#465e60';
  ctx.font = '600 40px -apple-system, "Segoe UI", Arial, sans-serif';
  ctx.fillText('Transcribing the public RSS feed of', 90, 190);
  ctx.fillStyle = '#172e31';
  ctx.font = '700 64px -apple-system, "Segoe UI", Arial, sans-serif';
  let y = 285;
  for (const l of lines(ctx, show.name, 900)) {
    ctx.fillText(l, 90, y);
    y += 78;
  }
  ctx.fillStyle = '#543ea8';
  ctx.font = '500 220px Georgia, serif';
  ctx.fillText(usd(show.card_usd), 80, y + 200, 920);
  ctx.fillStyle = '#465e60';
  ctx.font = '500 42px -apple-system, "Segoe UI", Arial, sans-serif';
  ctx.fillText(whole(show.with_length) + ' episodes · ' + whole(show.hours) + ' hours of audio', 90, y + 290);
  ctx.fillText('with Speech is Cheap at $0.002 per audio minute', 90, y + 350);
  ctx.fillStyle = '#543ea8';
  ctx.font = '700 38px -apple-system, "Segoe UI", Arial, sans-serif';
  ctx.fillText('What would yours cost?  modelmarket.dev/services/podcast-catalogue', 90, 1000, 900);
  return new Promise(resolve => c.toBlob(resolve, 'image/png'));
}

$('#share').addEventListener('click', async () => {
  if (!current) return;
  const url = location.origin + location.pathname + '?id=' + current.id + '&from=share';
  const text = 'Transcribing ' + whole(current.with_length) + ' episodes from the public RSS feed of ' + current.name + ' would cost ' + usd(current.card_usd) + ' with Speech is Cheap. What would yours cost?';
  const status = $('#shareStatus');
  hit('share', 'card');
  const blob = await card(current).catch(() => null);
  const file = blob && new File([blob], 'podcast-transcript-cost.png', {type: 'image/png'});
  try {
    if (file && navigator.canShare?.({files: [file]})) {
      await navigator.share({files: [file], title: current.name, text: text + ' ' + url});
      return;
    }
    if (navigator.share) {
      await navigator.share({title: current.name, text, url});
      return;
    }
    await navigator.clipboard.writeText(text + ' ' + url);
    status.textContent = 'Link copied';
  } catch (err) {
    if (err && err.name === 'AbortError') return;
    status.textContent = url;
  }
  if (blob) {
    const link = $('#download');
    link.href = URL.createObjectURL(blob);
    link.hidden = false;
  }
});

document.querySelectorAll('[data-out]').forEach(a => ['click', 'auxclick'].forEach(type =>
  a.addEventListener(type, () => hit('outbound', a.dataset.out))));

const startId = query.get('id');
if (startId && /^\d{1,12}$/.test(startId)) loadShow(startId);
