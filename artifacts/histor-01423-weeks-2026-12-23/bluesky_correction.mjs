// One correction under our own post of 21 December ("week 2026-W51: 503 servers changed"). Runs in the DIOSCURI
// container, which holds the account's credentials. Looks for the same text first; posts at most once (fixed rkey).
import { linkFacets } from '/app/dist/keryx/bluesky.js';
const account = 'alexar76.bsky.social', did = 'did:plc:u63726gke7rdfrsrtuz3hqzd', collection = 'app.bsky.feed.post';
const parentUri = `at://${did}/${collection}/3n55atpfor42e`, rkey = '3n5bweekcorr2';
const text = 'Correction: 11,757 MCP servers changed their tool definitions in week 2026-W51, not 503.\n\n'
  + 'HISTOR moved to a new log on 20 December and that page counted only the new log. It now counts both.\n'
  + 'https://histor.modelmarket.dev/weekly/2026-W51';
const facets = linkFacets(text);
if ([...new Intl.Segmenter('en', { granularity: 'grapheme' }).segment(text)].length > 300 || facets.length !== 1) throw Error('text');
const page = await (await fetch('https://histor.modelmarket.dev/api/v1/weekly/2026-W51')).json();
if (page.serversChanged !== 11757) throw Error('the page says ' + page.serversChanged);
const call = async (path, body, token) => {
  const r = await fetch('https://bsky.social/xrpc/' + path, { method: body ? 'POST' : 'GET', signal: AbortSignal.timeout(16000),
    headers: { ...(body ? { 'Content-Type': 'application/json' } : {}), ...(token ? { Authorization: 'Bearer ' + token } : {}) },
    body: body ? JSON.stringify(body) : undefined });
  if (!r.ok) throw Error(path.split('?')[0] + ' HTTP ' + r.status);
  return r.json();
};
const q = o => new URLSearchParams(o);
const parent = await call('com.atproto.repo.getRecord?' + q({ repo: did, collection, rkey: '3n55atpfor42e' }));
if (parent.uri !== parentUri || !parent.value.text.includes('2026-W51: 503 servers changed')) throw Error('parent');
if (process.argv.includes('--dry-run')) { console.log(JSON.stringify({ parent: parent.value.text, text })); process.exit(0); }
const prior = (await call('com.atproto.repo.listRecords?' + q({ repo: did, collection, limit: '100' }))).records.find(r => r.value.text === text);
if (prior) { console.log('already posted', prior.uri); process.exit(0); }
if (process.env.BLUESKY_IDENTIFIER !== account) throw Error('account');
const s = await call('com.atproto.server.createSession', { identifier: account, password: process.env.BLUESKY_APP_PASSWORD });
if (s.did !== did) throw Error('account mismatch');
const ref = { uri: parent.uri, cid: parent.cid };
await call('com.atproto.repo.createRecord', { repo: did, collection, rkey, record: { $type: collection, text, facets, langs: ['en'],
  createdAt: new Date().toISOString(), reply: { root: ref, parent: ref } } }, s.accessJwt);
const done = await call('com.atproto.repo.getRecord?' + q({ repo: did, collection, rkey }));
console.log(JSON.stringify({ uri: done.uri, cid: done.cid, createdAt: done.value.createdAt }));
