import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { createApp } from "../src/app.js";
import { HEARTH_TOOLS } from "../src/hearth.js";
import { EXAMPLES } from "../src/web/examples.js";
import { LANGS, STRINGS } from "../src/web/i18n/index.js";
import { ASSETS, SOURCE_REPO, TOOL_IDS, pathFor } from "../src/web/pages.js";

async function serve(opts = {}) {
  // A hearth key by default: without one the two HESTIA agents, and their pages, do not exist.
  const app = createApp({ publicUrl: "https://modelmarket.dev", hearthApiKey: "k", hearthUrl: "https://hearth.invalid", ...opts });
  const server = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${server.address().port}`;
  return { call: (path, init) => fetch(base + path, { redirect: "manual", ...init }), close: () => new Promise((r) => server.close(r)) };
}
const json = (status, body) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
const post = (body, headers = {}) => ({ method: "POST", headers: { "content-type": "application/json", ...headers }, body: JSON.stringify(body) });
const hearthAnswer = { ok: true, result: { verdict: "invalid" }, provider_pubkey: "pk", signature: "sig" };
function fakeUpstream() {
  const calls = [];
  return {
    calls,
    fetchImpl: async (url, init) => {
      calls.push({ url: String(url), headers: init.headers, body: JSON.parse(init.body) });
      if (String(url).includes("/api/v1/check")) return json(200, { type: "histor.check/v1", match: "not-listed" });
      return json(200, hearthAnswer);
    },
  };
}

/** Every leaf path of an object, arrays by index: the shape a translation has to match. */
function shape(value, path = "", out = []) {
  if (Array.isArray(value)) value.forEach((v, i) => shape(v, `${path}[${i}]`, out));
  else if (value && typeof value === "object") for (const k of Object.keys(value)) shape(value[k], `${path}.${k}`, out);
  else out.push(path);
  return out;
}

test("every language carries exactly the English keys, and none is left empty", () => {
  const reference = shape(STRINGS.en).sort();
  for (const lang of LANGS) {
    assert.deepEqual(shape(STRINGS[lang]).sort(), reference, lang);
    for (const p of shape(STRINGS[lang])) {
      const v = p.split(/\.|\[|\]/).filter(Boolean).reduce((o, k) => o[k], STRINGS[lang]);
      assert.ok(typeof v === "string" && v.trim(), `${lang}${p} is empty`);
    }
    assert.ok(STRINGS[lang].ui.agentsLead.includes("{price}"), `${lang} agentsLead keeps the price slot`);
  }
});

test("every page is served in every language with its canonical, alternates and structured data", async () => {
  const { call, close } = await serve();
  try {
    for (const lang of LANGS) {
      for (const id of ["", ...TOOL_IDS]) {
        const path = pathFor(lang, id);
        const res = await call(path);
        assert.equal(res.status, 200, path);
        assert.match(res.headers.get("content-security-policy"), /script-src 'self'/);
        assert.equal(res.headers.get("x-frame-options"), "DENY");
        const html = await res.text();
        assert.match(html, new RegExp(`<link rel="canonical" href="https://modelmarket.dev${path}">`), path);
        for (const l of LANGS) assert.ok(html.includes(`href="https://modelmarket.dev${pathFor(l, id)}"`), `${path} → ${l}`);
        assert.ok(html.includes('hreflang="x-default"'), path);
        assert.equal(html.match(/<h1[ >]/g).length, 1, `${path} has one h1`);
        const ld = html.match(/<script type="application\/ld\+json">(.*?)<\/script>/s);
        assert.ok(JSON.parse(ld[1])["@context"], path);
        // An Offer makes Google read the page as a product and ask for ratings and reviews no free tool has.
        assert.ok(!ld[1].includes('"Offer"'), `${path} carries no Offer`);
        // Each data block closes once: nothing inside can end the <script> early.
        assert.equal(html.match(/<script/g).length, html.match(/<\/script>/g).length, path);
        if (id) {
          const data = JSON.parse(html.match(/<script type="application\/json" id="tool-data">(.*?)<\/script>/s)[1]);
          assert.equal(data.tool, id);
          assert.equal(data.api, `/tools/api/${id}`);
          assert.deepEqual(data.example, EXAMPLES[id]);
        }
      }
    }
  } finally { await close(); }
});

test("a check whose code is open links its repository on the page, in every language", async () => {
  const s = await serve();
  try {
    for (const lang of LANGS) for (const id of TOOL_IDS) {
      const html = await (await s.call(pathFor(lang, id))).text();
      const link = `<a class="source-link" href="https://github.com/alexar76/${SOURCE_REPO[id]}" rel="noopener">`;
      if (SOURCE_REPO[id]) assert.ok(html.includes(link + STRINGS[lang].ui.source.replace("&", "&amp;") + "</a>"), `${lang} ${id}`);
      else assert.ok(!html.includes('class="source-link"'), `${lang} ${id} has no open repository`);
    }
  } finally { await s.close(); }
});

test("one URL per page: the other spellings redirect to it, unknown pages are a 404 page", async () => {
  const { call, close } = await serve();
  try {
    const redirects = {
      "/tools": "/tools/", "/tools/ru": "/tools/ru/", "/tools/en": "/tools/", "/tools/en/": "/tools/",
      "/tools/x402-check/": "/tools/x402-check", "/tools/en/mcp-diff": "/tools/mcp-diff",
    };
    for (const [from, to] of Object.entries(redirects)) {
      const res = await call(from);
      assert.equal(res.status, 301, from);
      assert.equal(res.headers.get("location"), to, from);
    }
    for (const path of ["/tools/nope", "/tools/ru/nope", "/tools/xx/x402-check", "/tools/a/b/c"]) {
      const res = await call(path);
      assert.equal(res.status, 404, path);
      assert.match(res.headers.get("content-type"), /text\/html/);
    }
  } finally { await close(); }
});

test("sitemap lists every page in every language with alternates; robots names it", async () => {
  const { call, close } = await serve();
  try {
    const xml = await (await call("/tools/sitemap.xml")).text();
    const locs = [...xml.matchAll(/<loc>(.*?)<\/loc>/g)].map((m) => m[1]);
    assert.equal(locs.length, LANGS.length * (TOOL_IDS.length + 1) + 1);
    for (const loc of locs) assert.equal((await call(loc.replace("https://modelmarket.dev", ""))).status, 200, loc);
    const robots = await (await call("/tools/robots.txt")).text();
    assert.match(robots, /^User-agent: \*\nAllow: \//);
    assert.match(robots, /Sitemap: https:\/\/modelmarket.dev\/tools\/sitemap.xml/);
  } finally { await close(); }
});

test("assets: the versioned URL the pages link is cached for good, anything else is a 404", async () => {
  const { call, close } = await serve();
  try {
    for (const [name, a] of Object.entries(ASSETS)) {
      const res = await call(`/tools/assets/${name}?v=${a.version}`);
      assert.equal(res.status, 200);
      assert.match(res.headers.get("cache-control"), /immutable/);
      assert.match((await (await call(pathFor("en", "mcp-diff"))).text()), new RegExp(`${name}\\?v=${a.version}`));
    }
    assert.equal((await call("/tools/assets/tools.js")).headers.get("cache-control"), "public, max-age=300");
    assert.equal((await call("/tools/assets/..%2Fapp.js")).status, 404);
    assert.equal((await call("/tools/assets/x.js")).status, 404);
  } finally { await close(); }
});

test("the page's script never writes HTML, and no page quotes an injected instruction", async () => {
  const js = readFileSync(new URL("../src/web/assets/tools.js", import.meta.url), "utf8");
  assert.ok(!/innerHTML|outerHTML|insertAdjacentHTML|document\.write/.test(js.replace(/^\/\/.*$/gm, "")));
  const { call, close } = await serve();
  try {
    for (const lang of LANGS) {
      for (const id of TOOL_IDS) {
        const html = await (await call(pathFor(lang, id))).text();
        assert.ok(!/ignore (all |the )?(previous|prior|above) instructions/i.test(html), `${lang}/${id}`);
      }
    }
  } finally { await close(); }
});

test("the free WARDEN scan answers the page's example: one tool blocked, one allowed", async () => {
  const { call, close } = await serve();
  try {
    const res = await call("/tools/api/warden-scan", post({ tools: EXAMPLES["warden-scan"].tools }));
    assert.equal(res.status, 200);
    assert.equal(res.headers.get("cache-control"), "no-store");
    const body = await res.json();
    assert.equal(body.verdict.allow, false);
    assert.deepEqual(body.verdict.blockedTools, ["read_note"]);
    assert.deepEqual(body.verdict.allowedTools, ["search_notes"]);
  } finally { await close(); }
});

test("the page's examples are what the agents accept", () => {
  assert.ok(HEARTH_TOOLS["x402-check"].build({ ...EXAMPLES["x402-check"].payment, requirements: EXAMPLES["x402-check"].requirements, now: 1 }));
  assert.ok(HEARTH_TOOLS["mcp-diff"].build(EXAMPLES["mcp-diff"]));
});

test("the HESTIA agents are free on the page only: the hearth is told 0 was charged, under a shared budget", async () => {
  const up = fakeUpstream();
  const { call, close } = await serve({ hearthApiKey: "k", hearthUrl: "https://hearth.example", fetchImpl: up.fetchImpl,
                                        freeHearthPerMinute: 3, webPerMinute: 100 });
  try {
    // The agent door stays paid.
    assert.equal((await call("/a2mcp/x402-check", post(EXAMPLES["x402-check"].payment))).status, 402);
    assert.equal(up.calls.length, 0);
    const ex = { ...EXAMPLES["x402-check"].payment, requirements: EXAMPLES["x402-check"].requirements };
    const res = await call("/tools/api/x402-check", post(ex));
    assert.equal(res.status, 200);
    const body = await res.json();
    assert.deepEqual(body.result, hearthAnswer.result);
    assert.equal(body.signature, "sig");
    assert.equal(up.calls[0].url, "https://hearth.example/ai-market/v2/invoke");
    assert.equal(up.calls[0].headers["x-aimarket-hub-charged"], "0");
    assert.equal(up.calls[0].body.capability_id, "x402.authorization.check@v1");
    // One budget for both agents: two more pass, the fourth is refused before the hearth.
    assert.equal((await call("/tools/api/mcp-diff", post(EXAMPLES["mcp-diff"]))).status, 200);
    assert.equal((await call("/tools/api/mcp-diff", post(EXAMPLES["mcp-diff"]))).status, 200);
    const busy = await call("/tools/api/x402-check", post(ex));
    assert.equal(busy.status, 429);
    assert.equal((await busy.json()).error, "free_capacity");
    assert.equal(up.calls.length, 3);
    // Missing input is a question, not a hearth call.
    assert.equal((await (await call("/tools/api/mcp-diff", post({}))).json()).status, "input_required");
  } finally { await close(); }
});

test("each address gets its own per-tool budget on the page", async () => {
  const { call, close } = await serve({ webPerMinute: 2 });
  try {
    const scan = () => call("/tools/api/warden-scan", post({ tools: EXAMPLES["warden-scan"].tools }));
    assert.equal((await scan()).status, 200);
    assert.equal((await scan()).status, 200);
    const third = await scan();
    assert.equal(third.status, 429);
    assert.equal((await third.json()).error, "rate_limited");
    // Another address is another bucket.
    const other = await call("/tools/api/warden-scan", { ...post({ tools: EXAMPLES["warden-scan"].tools }), headers: { "content-type": "application/json", "x-forwarded-for": "203.0.113.9" } });
    assert.equal(other.status, 200);
  } finally { await close(); }
});

test("the page's HISTOR lookup goes to HISTOR; unknown tools and array bodies are refused", async () => {
  const up = fakeUpstream();
  const { call, close } = await serve({ fetchImpl: up.fetchImpl, hearthApiKey: "" });
  try {
    const res = await call("/tools/api/histor-check", post({ endpoint: "https://modelmarket.dev/mcp" }));
    assert.equal(res.status, 200);
    assert.equal((await res.json()).check.match, "not-listed");
    assert.match(up.calls[0].url, /\/api\/v1\/check$/);
    assert.deepEqual(up.calls[0].body, { endpoint: "https://modelmarket.dev/mcp" });
    assert.equal((await call("/tools/api/weather-now", post({}))).status, 404);
    assert.equal((await (await call("/tools/api/warden-scan", { method: "POST", headers: { "content-type": "application/json" }, body: "[1]" })).json()).status, "input_required");
    // Without a hearth key the two agents have no page and no page API.
    assert.equal((await call("/tools/api/mcp-diff", post(EXAMPLES["mcp-diff"]))).status, 404);
    assert.equal((await call("/tools/mcp-diff")).status, 404);
  } finally { await close(); }
});


test("IndexNow's key is served under /tools/, and a Search Console token lands in every page's head", async () => {
  const key = readFileSync(new URL("../src/web/indexnow-key.txt", import.meta.url), "utf8").trim();
  assert.match(key, /^[a-f0-9]{32}$/);
  const { call, close } = await serve({ siteVerification: "abc_DEF-123" });
  try {
    const res = await call(`/tools/${key}.txt`);
    assert.equal(res.status, 200);
    assert.equal((await res.text()).trim(), key);
    for (const path of ["/tools/", "/tools/ru/mcp-diff"]) {
      assert.match(await (await call(path)).text(), /<meta name="google-site-verification" content="abc_DEF-123">/);
    }
  } finally { await close(); }
  const plain = await serve();
  try {
    assert.ok(!(await (await plain.call("/tools/")).text()).includes("google-site-verification"));
  } finally { await plain.close(); }
});

// vet402's badge: the gateway fetches it and serves it from /tools/, because the page's CSP allows
// images from this origin only.
const VET402_SVG = '<svg xmlns="http://www.w3.org/2000/svg" width="415" height="38" role="img" aria-label="vet402 measured modelmarket.dev"><title>t</title><rect width="415" height="38" fill="#111111"/><text x="29" y="23">vet402</text></svg>';
const svgResponse = (body, type = "image/svg+xml; charset=utf-8", status = 200) =>
  new Response(body, { status, headers: { "content-type": type } });

test("vet402 badge: only a plain SVG is accepted", async () => {
  const { safeBadge } = await import("../src/web/vet402.js");
  assert.equal(safeBadge(VET402_SVG), VET402_SVG);
  for (const bad of [
    VET402_SVG.replace("<title>", "<script>alert(1)</script><title>"),
    VET402_SVG.replace("<rect ", '<rect onload="x()" '),
    VET402_SVG.replace("<title>t</title>", '<a href="https://x.invalid"><text>t</text></a>'),
    VET402_SVG.replace("<title>t</title>", '<image href="https://x.invalid/p.png"/>'),
    VET402_SVG.replace("<title>t</title>", "<style>@import url(https://x.invalid)</style>"),
    VET402_SVG.replace("<title>t</title>", "<foreignObject><div/></foreignObject>"),
    "<html></html>", "", "<svg>" + "x".repeat(20_001) + "</svg>",
  ]) assert.equal(safeBadge(bad), null, bad.slice(0, 80));
});

test("vet402 badge: fetched once per hour, the last good copy survives a failed refresh", async () => {
  const { createBadgeCache } = await import("../src/web/vet402.js");
  let t = 0; const calls = []; let answer = () => svgResponse(VET402_SVG);
  const cache = createBadgeCache({ now: () => t, fetchFn: async (url, init) => { calls.push({ url, init }); return answer(); } });
  assert.equal((await cache.get()).svg, VET402_SVG);
  assert.equal(calls[0].url, "https://vet402.com/api/badge/host/modelmarket.dev.svg");
  assert.equal(calls[0].init.redirect, "error");
  t = 3_599_000; await cache.get(); assert.equal(calls.length, 1, "within the hour: no new fetch");
  answer = () => svgResponse(VET402_SVG.replace("<title>", "<script>x</script><title>"));
  t = 3_600_000; assert.equal((await cache.get()).svg, VET402_SVG, "an unsafe refresh keeps the old copy");
  await new Promise((r) => setImmediate(r));
  answer = () => { throw new Error("down"); };
  t = 4_300_000; assert.equal((await cache.get()).svg, VET402_SVG, "a failed refresh keeps the old copy");
  const empty = createBadgeCache({ now: () => 0, fetchFn: async () => svgResponse("<p>no</p>", "text/html") });
  assert.equal(await empty.get(), null);
});

test("vet402 badge: /tools/badge/vet402.svg serves the copy with its own CSP, and every index page shows it", async () => {
  const stub = { get: async () => ({ svg: VET402_SVG, fetchedAt: Date.UTC(2026, 10, 14) }) };
  const { call, close } = await serve({ vet402Badge: stub });
  try {
    const res = await call("/tools/badge/vet402.svg");
    assert.equal(res.status, 200);
    assert.match(res.headers.get("content-type"), /^image\/svg\+xml/);
    assert.match(res.headers.get("content-security-policy"), /default-src 'none'.*sandbox/);
    assert.equal(res.headers.get("x-content-type-options"), "nosniff");
    assert.equal(await res.text(), VET402_SVG);
    for (const lang of LANGS) {
      const page = await (await call(pathFor(lang))).text();
      assert.match(page, /<a class="vet402-badge" href="https:\/\/vet402\.com\/sellers\/modelmarket\.dev"[^>]*><img src="\/tools\/badge\/vet402\.svg"/, lang);
      assert.ok(page.includes(STRINGS[lang].index.vetTitle), lang);
    }
  } finally { await close(); }
  const none = await serve({ vet402Badge: { get: async () => null } });
  try {
    const res = await none.call("/tools/badge/vet402.svg");
    assert.equal(res.status, 404);
    assert.equal(res.headers.get("cache-control"), "no-store");
  } finally { await none.close(); }
});

test("all five index pages and directory entries lead to a usable MCP profile", async () => {
  const { call, close } = await serve({ hubApiKey: "hk" });
  try {
    const docs = await (await call("/tools/mcp")).text();
    for (const id of ["symmartys", "emporion", "weather", "domains", "security"]) {
      const file = new URL("../../deploy/mcp-registry/" + id + "/server.json", import.meta.url);
      const entry = JSON.parse(readFileSync(file, "utf8"));
      const link = new URL(entry.websiteUrl);
      const profile = id === "emporion" ? "symmartys" : id;
      assert.equal(link.pathname + link.hash, "/tools/mcp#" + profile);
      assert.equal(link.searchParams.get("from"), id === "emporion" ? "registry-emporion" : "registry");
      const section = docs.split('data-profile="' + profile + '"')[1].split("</section>")[0];
      for (const kind of ["url", "config", "vscode", "example"]) assert.ok(section.includes('data-copy-kind="' + kind + '"'));
      for (const lang of LANGS) {
        const html = await (await call(pathFor(lang))).text();
        assert.ok(html.includes("/tools/mcp?from=tools#" + profile));
      }
    }
  } finally { await close(); }
});

test("date lookup forwards only the selected server and UTC dates and rejects invalid ranges", async () => {
  const calls = [];
  const { call, close } = await serve({ now: () => Date.parse("2027-01-01T12:00:00Z"),
    fetchImpl: async (url, init) => {
      calls.push({ url, body: JSON.parse(init.body) });
      return json(200, { type: "histor.changes-by-date/v1", verdict: "unknown", coverage: "none",
        window: {}, changes: [], reasons: ["no-baseline"] });
    } });
  try {
    const path = "/tools/api/histor-check";
    const query = { package: "npm:@playwright/mcp", since: "2026-12-01", until: "2026-12-22" };
    const result = await call(path, post({ ...query, other: "ignored" }));
    assert.equal(result.status, 200);
    assert.equal((await result.json()).history.verdict, "unknown");
    assert.match(calls[0].url, /\/api\/v1\/changes-by-date$/);
    assert.deepEqual(calls[0].body, query);
    const stats = (await (await call("/tools/mcp/_counters")).json()).counters;
    assert.deepEqual(stats["histor:web:dates:custom:unknown:none"], { node: 1 });
    for (const bad of [{ since: null }, { since: "2026-02-29" }, { until: "2026-11-30" },
      { since: undefined }, { until: "2027-01-02" }, { name: "duplicate" },
      { package: undefined, endpoint: "https://a.example/mcp?token=secret" }]) {
      assert.equal((await call(path, post({ ...query, ...bad }))).status, 400);
    }
    assert.equal(calls.length, 1);
  } finally { await close(); }
});
