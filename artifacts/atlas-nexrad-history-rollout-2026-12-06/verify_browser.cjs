/* Verify the public, unauthenticated ATLAS KTLX timeline after rollout. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');

const ORIGIN = 'https://atlas.modelmarket.dev';
const STATION = 'KTLX';
const POINT = 'nexrad-site-KTLX';
const POSITION = [-97.2777, 35.3331];
const TIMELINE = '/api/v1/radar/status-timeline';
const WEEK_MS = 7 * 86_400_000;
const TIMEOUT = 60_000;
const CASES = [
  { name: 'desktop', width: 1280, height: 900, touch: false, scale: 1 },
  { name: 'phone', width: 375, height: 812, touch: true, scale: 2 },
];

function parseUtc(value, minute = false) {
  assert.match(value, /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}(?::\d{2})?Z$/, 'expected an explicit UTC date');
  const ms = Date.parse(value);
  assert(Number.isFinite(ms), `invalid UTC date ${value}`);
  const iso = new Date(ms).toISOString();
  const expected = value.length === 17 ? `${iso.slice(0, 16)}Z` : `${iso.slice(0, 19)}Z`;
  assert.equal(value, expected, 'expected a valid calendar date');
  if (minute) assert.equal(ms % 60_000, 0, 'custom form inputs require whole minutes');
  return ms;
}

function args() {
  const [directory, from, to, gapFrom, gapTo] = process.argv.slice(2);
  if (!gapTo || process.argv.length !== 7) {
    throw new Error('Usage: node verify_browser.cjs OUTPUT_DIR START_UTC END_UTC GAP_START_UTC GAP_END_UTC');
  }
  const range = { start: parseUtc(from, true), end: parseUtc(to, true) };
  const gap = { start: parseUtc(gapFrom), end: parseUtc(gapTo) };
  assert(range.start < gap.start && gap.start < gap.end && gap.end < range.end,
    'the confirmed gap must be strictly inside the custom period');
  return { directory: path.resolve(directory), range, gap };
}

function sameOriginGet(response, pathname) {
  const url = new URL(response.url());
  return response.request().method() === 'GET' && url.origin === ORIGIN && url.pathname === pathname;
}

function timelineResponse(page, accepts) {
  return page.waitForResponse(response => {
    if (!sameOriginGet(response, TIMELINE)) return false;
    const query = new URL(response.url()).searchParams;
    return query.get('station_id') === STATION && accepts(Date.parse(query.get('start')), Date.parse(query.get('end')));
  }, { timeout: TIMEOUT });
}

async function timelineData(response) {
  assert.equal(response.status(), 200, `timeline HTTP status for ${response.url()}`);
  const query = new URL(response.url()).searchParams;
  const data = await response.json();
  assert.equal(data.station_id, STATION);
  assert.equal(Date.parse(data.start), Date.parse(query.get('start')));
  assert.equal(Date.parse(data.end), Date.parse(query.get('end')));
  assert(data.sample_count > 0, 'the real KTLX archive should include observations');
  return data;
}

async function showTimeline(page, data) {
  await page.waitForFunction(({ start, end }) => {
    const panel = document.querySelector('.radar-history-visual');
    const [left, right] = panel?.querySelectorAll('time') || [];
    return panel && !panel.hidden && panel.getAttribute('aria-busy') !== 'true'
      && Date.parse(left?.dateTime) === start && Date.parse(right?.dateTime) === end;
  }, { start: Date.parse(data.start), end: Date.parse(data.end) }, { timeout: TIMEOUT });
}

async function revealInCard(page, first, last) {
  await page.locator(last).waitFor({ state: 'visible' });
  const fits = await page.evaluate(({ first, last }) => {
    const card = document.querySelector('#detail');
    const upper = card.querySelector(first);
    const lower = card.querySelector(last);
    const frame = card.getBoundingClientRect();
    const visibleTop = Math.max(0, frame.top + card.clientTop);
    const visibleBottom = Math.min(innerHeight, frame.top + card.clientTop + card.clientHeight);
    const topOffset = upper.getBoundingClientRect().top - visibleTop;
    const bottomOffset = lower.getBoundingClientRect().bottom - visibleBottom;
    card.scrollTop += topOffset < 0 ? Math.floor(topOffset) : Math.max(0, Math.ceil(bottomOffset));
    return upper.getBoundingClientRect().top >= visibleTop - 1
      && lower.getBoundingClientRect().bottom <= visibleBottom + 1
      && card.scrollWidth <= card.clientWidth + 1;
  }, { first, last });
  assert(fits, `station card clips ${first} through ${last}`);
}

async function openStation(page, touch) {
  await page.waitForFunction(() => typeof mapApi !== 'undefined' && !!mapApi.map.getLayer('stations-core'),
    null, { timeout: TIMEOUT });
  await page.evaluate(position => {
    mapApi.map.stop().jumpTo({ center: position, zoom: 6, pitch: 0, bearing: 0 });
  }, POSITION);
  const hit = await page.waitForFunction(({ position, id }) => {
    const map = mapApi.map;
    if (!map.getLayer('stations-core')) return false;
    const canvas = map.getCanvas();
    const rect = canvas.getBoundingClientRect();
    const point = map.project(position);
    const x = rect.left + point.x;
    const y = rect.top + point.y;
    const pin = map.queryRenderedFeatures(point, { layers: ['stations-core'] })[0];
    return pin?.properties.id === id && document.elementFromPoint(x, y) === canvas && { x, y };
  }, { position: POSITION, id: POINT }, { timeout: TIMEOUT });
  const { x, y } = await hit.jsonValue();
  await hit.dispose();
  const detail = page.waitForResponse(response => sameOriginGet(response, `/api/v1/stations/${POINT}`),
    { timeout: TIMEOUT });
  if (touch) await page.touchscreen.tap(x, y);
  else await page.mouse.click(x, y);
  const response = await detail;
  assert.equal(response.status(), 200, 'map pin must open the real KTLX station card');
  assert.equal((await response.json()).id, POINT);
  await page.locator('#detail:not(.loading) #detail-title').waitFor({ state: 'visible' });
  assert.match(await page.locator('#detail-meta').textContent(), /nexrad-site-KTLX/);
  await page.locator('#radar-history').waitFor({ state: 'visible' });
  assert.equal(await page.locator('#radar-history-title').textContent(), 'История состояния');
  return { x, y };
}

async function verifyView(browser, view, settings) {
  const context = await browser.newContext({
    viewport: { width: view.width, height: view.height },
    screen: { width: view.width, height: view.height },
    deviceScaleFactor: view.scale,
    hasTouch: view.touch,
    isMobile: view.touch,
    locale: 'ru-RU',
    timezoneId: 'America/Chicago',
  });
  const page = await context.newPage();
  page.setDefaultTimeout(TIMEOUT);
  const errors = [];
  const screenshots = [];
  page.on('pageerror', error => errors.push(error.message));
  const press = locator => view.touch ? locator.tap() : locator.click();
  const screenshot = async state => {
    const file = path.join(settings.directory, `${view.name}-${state}.png`);
    await page.screenshot({ path: file, animations: 'disabled', caret: 'hide' });
    screenshots.push(file);
  };

  try {
    console.error(`${view.name}: opening public ATLAS`);
    const snapshot = page.waitForResponse(response => sameOriginGet(response, '/api/v1/snapshot'), { timeout: TIMEOUT });
    const home = await page.goto(`${ORIGIN}/?layers=radar&lang=ru`, { waitUntil: 'domcontentloaded' });
    assert.equal(home.status(), 200);
    const snapshotResponse = await snapshot;
    assert.equal(snapshotResponse.status(), 200);
    const snapshotData = await snapshotResponse.json();
    assert(snapshotData.stations?.length > 0, 'ATLAS must load a real station snapshot');
    assert.equal(await page.locator('html').getAttribute('data-focus-layers'), 'radar');
    const pin = await openStation(page, view.touch);
    console.error(`${view.name}: opened KTLX using the map pin`);
    const visual = page.locator('.radar-history-visual');
    await visual.waitFor({ state: 'visible' });

    const weekButton = page.locator('.radar-history-presets [data-days="7"]');
    assert.equal(await weekButton.textContent(), '7 дней');
    const [weekResponse] = await Promise.all([
      timelineResponse(page, (start, end) => end - start === WEEK_MS),
      press(weekButton),
    ]);
    const week = await timelineData(weekResponse);
    await showTimeline(page, week);
    assert.equal(await weekButton.getAttribute('aria-pressed'), 'true');
    await revealInCard(page, '.radar-history-track', '.radar-history-legend');
    await screenshot('7-days');

    const custom = page.locator('.radar-history-custom');
    const from = page.locator('#radar-history-start');
    const to = page.locator('#radar-history-end');
    await press(custom.locator('summary'));
    await from.fill(new Date(settings.range.start).toISOString().slice(0, 16));
    await to.fill(new Date(settings.range.end).toISOString().slice(0, 16));
    await revealInCard(page, '.radar-history-custom > summary', '.radar-history-apply');
    await screenshot('custom-utc');
    const [exactResponse] = await Promise.all([
      timelineResponse(page, (start, end) => start === settings.range.start && end === settings.range.end),
      press(page.locator('.radar-history-apply')),
    ]);
    const data = await timelineData(exactResponse);
    await showTimeline(page, data);
    assert.equal(await custom.getAttribute('open'), null, 'the submitted custom form should close');
    assert.equal(data.mode, 'segments');
    assert.equal(data.sample_count, 6);
    assert.equal(data.totals_ms.gap, settings.gap.end - settings.gap.start);
    const gapIndex = data.segments.findIndex(segment => segment.state === 'gap'
      && Date.parse(segment.start) === settings.gap.start && Date.parse(segment.end) === settings.gap.end);
    assert(gapIndex > 0 && gapIndex < data.segments.length - 1, 'exact confirmed gap must be present in the archive');
    assert.equal(data.segments[gapIndex - 1].state, 'operational');
    assert.equal(data.segments[gapIndex + 1].state, 'operational');

    const segments = page.locator('.radar-history-track .radar-history-segment');
    assert.deepEqual(await segments.evaluateAll(items => items.map(item => item.dataset.state)),
      data.segments.map(segment => segment.state));
    const gap = segments.nth(gapIndex);
    const backgroundImage = await gap.evaluate(button => getComputedStyle(button).backgroundImage);
    assert.match(backgroundImage, /repeating-linear-gradient\(135deg/, 'gap uses computed diagonal stripes');
    await press(gap);
    assert.equal(await gap.getAttribute('aria-pressed'), 'true');
    const expected = await page.evaluate(({ start, end }) => {
      const format = new Intl.DateTimeFormat('ru', {
        timeZone: 'UTC', month: 'short', day: 'numeric', year: 'numeric',
        hour: '2-digit', minute: '2-digit', second: '2-digit',
      });
      return `${format.format(start)} – ${format.format(end)} UTC · Нет данных`;
    }, settings.gap);
    const inspection = await page.locator('.radar-history-inspection').textContent();
    assert.equal(inspection, expected, 'selected gap must show its precise UTC boundaries');
    await revealInCard(page, '.radar-history-track', '.radar-history-inspection');
    await screenshot('gap-selected');
    console.error(`${view.name}: selected and verified the historical gap`);
    assert.deepEqual(errors, [], 'no uncaught page errors');
    return {
      viewport: { width: view.width, height: view.height, touch: view.touch, deviceScaleFactor: view.scale },
      station: POINT, mapPin: pin, snapshotStations: snapshotData.stations.length,
      preset: { url: weekResponse.url(), sampleCount: week.sample_count, mode: week.mode },
      custom: { url: exactResponse.url(), sampleCount: data.sample_count, timeline: data.segments },
      selectedGap: { start: data.segments[gapIndex].start, end: data.segments[gapIndex].end, backgroundImage, inspection },
      screenshots,
    };
  } catch (error) {
    await screenshot('failure').catch(() => {});
    throw new Error(`${view.name} verification failed`, { cause: error });
  } finally {
    await context.close();
  }
}

async function main() {
  const settings = args();
  fs.mkdirSync(settings.directory, { recursive: true });
  const macChrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  const executablePath = process.env.ATLAS_CHROME_PATH || (fs.existsSync(macChrome) ? macChrome : undefined);
  const browser = await chromium.launch({
    executablePath,
    args: ['--disable-breakpad', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'],
  });
  try {
    const checks = [];
    for (const view of CASES) checks.push(await verifyView(browser, view, settings));
    console.log(JSON.stringify({ ok: true, site: ORIGIN, verifiedAt: new Date().toISOString(), checks }, null, 2));
  } finally {
    await browser.close();
  }
}

main().catch(error => { console.error(error); process.exitCode = 1; });
