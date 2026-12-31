import { test } from "node:test";
import assert from "node:assert/strict";
import { createApp } from "../src/app.js";
import { isUserTraffic } from "../src/mcp/server.js";
import { NB_HOST, NB_PILOT_SKU, NB_STANDARD_SKU, SIC_ENDPOINT, SIC_PILOT_HEADER, carrierCheckQuote, transcribeQuote } from "../src/partners.js";

const PAY_TO = "0x615ee83c7369491f369bc3e92e562da6f7ad99f1";
const RESOURCE = `${SIC_ENDPOINT}?purchase_id=2d391532-526a-42fc-88b4-51ddb06e87ec`;

/** Speech is Cheap's 402 as it answered on 2026-12-12: the quote in PAYMENT-REQUIRED and in the body. */
function quoteAnswer({ amount = "10000", network = "eip155:8453", inHeader = true } = {}) {
  const quote = {
    x402Version: 2,
    resource: { url: RESOURCE, serviceName: "Speech is Cheap" },
    accepts: [{ scheme: "exact", network, asset: "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", amount, payTo: PAY_TO,
                maxTimeoutSeconds: 300, extra: { name: "USD Coin", version: "2" } }],
  };
  const headers = { "content-type": "application/json" };
  if (inHeader) headers["payment-required"] = Buffer.from(JSON.stringify(quote)).toString("base64");
  return new Response(JSON.stringify(inHeader ? {} : quote), { status: 402, headers });
}

function provider(answer = () => quoteAnswer()) {
  const calls = [];
  const fetchImpl = async (url, init = {}) => {
    calls.push({ url: String(url), method: init.method, headers: init.headers, body: init.body ? JSON.parse(init.body) : null });
    if (String(url) === SIC_ENDPOINT) return answer();
    return new Response("{}", { status: 404 });
  };
  return { calls, fetchImpl };
}

const PILOT = Date.parse("2027-01-05T00:00:00Z");
const AFTER = Date.parse("2027-01-19T00:00:00Z");
const USER = { userTraffic: true };

test("a quote: one tagged request to the provider, and the exact request to pay back to the agent", async () => {
  const p = provider();
  const s = transcribeQuote({ fetchImpl: p.fetchImpl, now: () => PILOT });
  const [status, body] = await s.handle({ input_url: "https://cdn.speechischeap.com/shap-grok-25s.mp3", input_duration: 25, language: "EN" }, USER);
  assert.equal(status, 200);
  assert.equal(p.calls.length, 1);
  assert.equal(p.calls[0].method, "POST");
  assert.equal(p.calls[0].headers[SIC_PILOT_HEADER], "1");
  assert.deepEqual(p.calls[0].body, { input_url: "https://cdn.speechischeap.com/shap-grok-25s.mp3", input_duration: 25, language: "en" });
  assert.equal(body.status, "ok");
  assert.deepEqual([body.price.usd, body.price.amount_atomic, body.price.pay_to, body.price.valid_for_seconds], [0.01, "10000", PAY_TO, 300]);
  assert.equal(body.pay_and_run.url, RESOURCE, "the replay goes to the quote's own resource, which names the purchase");
  assert.equal(body.pay_and_run.headers[SIC_PILOT_HEADER], "1");
  assert.deepEqual(body.pay_and_run.body, p.calls[0].body);
  assert.match(body.payment, /holds no funds/);
  assert.match(body.attribution, /2027-01-19/);
});

test("no tag before or after the pilot, nor for a call not known to come from a user", async () => {
  for (const [at, ctx] of [[PILOT - 1, USER], [AFTER, USER], [PILOT, { userTraffic: false }], [PILOT, {}], [PILOT, undefined]]) {
    const p = provider();
    const [status, body] = await transcribeQuote({ fetchImpl: p.fetchImpl, now: () => at })
      .handle({ input_url: "https://example.com/a.mp3", input_duration: 60 }, ctx);
    assert.equal(status, 200);
    assert.equal(p.calls[0].headers[SIC_PILOT_HEADER], undefined);
    assert.equal(body.pay_and_run.headers[SIC_PILOT_HEADER], undefined);
    assert.equal(body.attribution, undefined);
  }
});

test("user traffic: robots seen in the first window, our own calls and nameless clients are not it", () => {
  const seen = ["BotsRated-mcp-probe/0.5 (unauthenticated initialize + tools/list)", "FaceabotProbe/1.0 (+https://faceabot.com/reliability; opt-out)",
    "Toolhub-Crawler/1.0 (+https://toolrator.org)", "kitscout-free-test/1 (MCP client; +https://kitscout.dev)", "mcptry.com indexer (+https://mcptry.com/about)",
    "Mozilla/5.0 ModelMarket-Production-Capture Headless QA", "SentinelOracle/0.1 (+https://glimind.com/opt-out)", "rollout-check"];
  for (const ua of seen) assert.equal(isUserTraffic({ own: false, names: [ua] }), false, ua);
  const users = ["Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/143.0 Safari/537.36", "claude-code/2.1.330 (cli)", "python-httpx/0.28.1", "node", "Cursor/2.3 latest"];
  for (const ua of users) {
    assert.equal(isUserTraffic({ own: false, names: [ua] }), true, ua);
    assert.equal(isUserTraffic({ own: true, names: [ua] }), false, `own ${ua}`);
  }
  assert.equal(isUserTraffic({ own: false, names: ["python-httpx/0.28.1", "acme-uptime"] }), false, "either name is enough");
  assert.equal(isUserTraffic({ own: false, names: [undefined, ""] }), false);
});

test("the quote is read from the body when the header is missing", async () => {
  const p = provider(() => quoteAnswer({ inHeader: false, amount: "20000" }));
  const [status, body] = await transcribeQuote({ fetchImpl: p.fetchImpl, now: () => PILOT })
    .handle({ input_url: "https://example.com/a.mp3", input_duration: 600 });
  assert.equal(status, 200);
  assert.equal(body.price.usd, 0.02);
});

test("bad input is refused before the provider is asked", async () => {
  const p = provider();
  const s = transcribeQuote({ fetchImpl: p.fetchImpl, now: () => PILOT });
  assert.equal((await s.handle({}))[1].status, "input_required");
  for (const [params, code] of [
    [{ input_url: "ftp://example.com/a.mp3", input_duration: 60 }, "bad_input_url"],
    [{ input_url: "https://user:pw@example.com/a.mp3", input_duration: 60 }, "bad_input_url"],
    [{ input_url: "not a url", input_duration: 60 }, "bad_input_url"],
    [{ input_url: "https://example.com/a.mp3", input_duration: 5 }, "bad_input_duration"],
    [{ input_url: "https://example.com/a.mp3", input_duration: 90_000 }, "bad_input_duration"],
    [{ input_url: "https://example.com/a.mp3", input_duration: "long" }, "bad_input_duration"],
    [{ input_url: "https://example.com/a.mp3", input_duration: 60, language: "English please" }, "bad_language"],
  ]) {
    const [status, body] = await s.handle(params);
    assert.equal(status, 400, code);
    assert.equal(body.error, code);
  }
  assert.equal(p.calls.length, 0);
});

test("a provider refusal, an outage or an offer we cannot read is said plainly", async () => {
  const refuse = provider(() => new Response(JSON.stringify({ error: "input_url is not reachable" }), { status: 400 }));
  let [status, body] = await transcribeQuote({ fetchImpl: refuse.fetchImpl, now: () => PILOT })
    .handle({ input_url: "https://example.com/a.mp3", input_duration: 60 });
  assert.deepEqual([status, body.error], [400, "provider_refused_input"]);
  assert.match(body.message, /not reachable/);

  const down = { fetchImpl: async () => { throw new TypeError("fetch failed"); } };
  [status, body] = await transcribeQuote({ ...down, now: () => PILOT }).handle({ input_url: "https://example.com/a.mp3", input_duration: 60 });
  assert.deepEqual([status, body.error], [502, "upstream_unreachable"]);

  const odd = provider(() => quoteAnswer({ network: "eip155:1" }));
  [status, body] = await transcribeQuote({ fetchImpl: odd.fetchImpl, now: () => PILOT }).handle({ input_url: "https://example.com/a.mp3", input_duration: 60 });
  assert.deepEqual([status, body.error], [502, "upstream_error"]);
});

test("the x402 door lists transcribe_audio, fills aliases, and counts the call", async () => {
  const p = provider();
  const app = createApp({ publicUrl: "https://modelmarket.dev", fetchImpl: p.fetchImpl, now: () => PILOT });
  const server = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${server.address().port}`;
  const rpc = async (method, params) => (await fetch(`${base}/tools/mcp/x402`, { method: "POST",
    headers: { "content-type": "application/json" }, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }) })).json();
  try {
    const tools = (await rpc("tools/list")).result.tools;
    assert.deepEqual(tools.map((t) => t.name), ["transcribe_audio", "check_carrier"]);
    assert.deepEqual(tools[0].inputSchema.required, ["input_url", "input_duration"]);
    const out = await rpc("tools/call", { name: "transcribe_audio", arguments: { url: "https://example.com/talk.mp3", duration: 120 } });
    assert.equal(out.result.isError, false);
    assert.equal(out.result.structuredContent.pay_and_run.url, RESOURCE);
    assert.deepEqual(p.calls[0].body, { input_url: "https://example.com/talk.mp3", input_duration: 120 });
    assert.equal(p.calls[0].headers[SIC_PILOT_HEADER], "1", "a client library's call may be a user's");
    const probe = await (await fetch(`${base}/tools/mcp/x402`, { method: "POST",
      headers: { "content-type": "application/json", "user-agent": "BotsRated-mcp-probe/0.5" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 2, method: "tools/call", params: { name: "transcribe_audio", arguments: { url: "https://example.com/talk.mp3", duration: 120 } } }) })).json();
    assert.equal(probe.result.isError, false, "a robot still gets its quote");
    assert.equal(p.calls[1].headers[SIC_PILOT_HEADER], undefined);
    const counters = await (await fetch(`${base}/tools/mcp/_counters`)).json();
    assert.deepEqual(counters.counters["x402:tools/call:transcribe_audio:ok"], { node: 1, bot: 1 });
    assert.deepEqual(counters.counters["x402:tools/alias:transcribe_audio:ok"], { node: 1, bot: 1 });
    const docs = await (await fetch(`${base}/tools/mcp`)).text();
    assert.match(docs, /tools\/mcp\/x402/);
    const privacy = await (await fetch(`${base}/tools/privacy`)).text();
    assert.match(privacy, /Speech is Cheap/);
  } finally { await new Promise((r) => server.close(r)); }
});

// ── Ni Biashara carrier check ────────────────────────────────────────────────────────────

const NB_PAY_TO = "0x403b72e2EdbC9dB738e09D3064a6A54f8A027055";

/** Ni Biashara's 402 as it answered on 2026-12-20: quote in PAYMENT-REQUIRED, resource without the query. */
function nbAnswer(sku, { amount = "30000", network = "eip155:8453", resource } = {}) {
  const quote = {
    x402Version: 2, error: "Payment required",
    resource: { url: resource ?? `${NB_HOST}/shelf/${sku}`, serviceName: "Ni Biashara Shelves" },
    accepts: [{ scheme: "exact", network, amount, asset: "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913", payTo: NB_PAY_TO,
                maxTimeoutSeconds: 300, extra: { name: "USD Coin", version: "2" } }],
  };
  return new Response(JSON.stringify({ x402Version: 2, error: "Payment required", sku }), { status: 402,
    headers: { "content-type": "application/json", "payment-required": Buffer.from(JSON.stringify(quote)).toString("base64") } });
}

function nb(answer) {
  const calls = [];
  const fetchImpl = async (url, init = {}) => {
    calls.push({ url: String(url), method: init.method, headers: init.headers });
    const sku = new URL(String(url)).pathname.split("/").pop();
    return answer ? answer(sku) : nbAnswer(sku);
  };
  return { calls, fetchImpl };
}

const NB_PILOT = Date.parse("2026-12-21T10:00:00Z");
const NB_AFTER = Date.parse("2027-01-07T00:00:00Z");

test("a carrier quote during the pilot asks the pilot SKU with the tag and hands back the GET to pay", async () => {
  const p = nb();
  const [status, body] = await carrierCheckQuote({ fetchImpl: p.fetchImpl, now: () => NB_PILOT }).handle({ dot: "USDOT 44110" });
  assert.equal(status, 200);
  assert.equal(p.calls.length, 1);
  assert.deepEqual([p.calls[0].method, p.calls[0].url], ["GET", `${NB_HOST}/shelf/${NB_PILOT_SKU}?dot=44110`]);
  assert.equal(p.calls[0].headers[SIC_PILOT_HEADER], "1");
  assert.deepEqual([body.price.usd, body.price.amount_atomic, body.price.pay_to, body.price.sku], [0.03, "30000", NB_PAY_TO, NB_PILOT_SKU]);
  assert.deepEqual([body.pay_and_run.method, body.pay_and_run.url], ["GET", `${NB_HOST}/shelf/${NB_PILOT_SKU}?dot=44110`]);
  assert.equal(body.pay_and_run.headers[SIC_PILOT_HEADER], "1");
  assert.deepEqual(body.carrier, { dot: "44110" });
  assert.match(body.payment, /holds no funds/);
  assert.match(body.attribution, /2027-01-07/);
});

test("after the pilot the standard SKU is quoted without the tag; mc works too", async () => {
  const p = nb((sku) => nbAnswer(sku, { amount: "20000" }));
  const [status, body] = await carrierCheckQuote({ fetchImpl: p.fetchImpl, now: () => NB_AFTER }).handle({ mc: "MC-123456" });
  assert.equal(status, 200);
  assert.equal(p.calls[0].url, `${NB_HOST}/shelf/${NB_STANDARD_SKU}?mc=123456`);
  assert.equal(p.calls[0].headers[SIC_PILOT_HEADER], undefined);
  assert.deepEqual([body.price.usd, body.price.sku, body.attribution], [0.02, NB_STANDARD_SKU, undefined]);
});

test("carrier numbers are checked before anything is sent, and odd quotes are refused", async () => {
  const p = nb();
  const s = carrierCheckQuote({ fetchImpl: p.fetchImpl, now: () => NB_PILOT });
  assert.equal((await s.handle({}))[1].status, "input_required");
  for (const [args, code] of [[{ dot: "44110; rm" }, "bad_dot"], [{ dot: "123456789" }, "bad_dot"], [{ mc: "abc" }, "bad_mc"]]) {
    const [status, body] = await s.handle(args);
    assert.deepEqual([status, body.error], [400, code], JSON.stringify(args));
  }
  assert.equal(p.calls.length, 0);
  for (const answer of [(sku) => nbAnswer(sku, { network: "eip155:1" }), (sku) => nbAnswer(sku, { resource: "https://evil.example/shelf/x" }),
                        () => new Response("{}", { status: 200 })]) {
    const [status, body] = await carrierCheckQuote({ fetchImpl: nb(answer).fetchImpl, now: () => NB_PILOT }).handle({ dot: 44110 });
    assert.deepEqual([status, body.error], [502, "upstream_error"]);
  }
  const refused = nb(() => new Response(JSON.stringify({ error: "unknown carrier" }), { status: 404 }));
  const [status, body] = await carrierCheckQuote({ fetchImpl: refused.fetchImpl, now: () => NB_PILOT }).handle({ dot: "1" });
  assert.deepEqual([status, body.error], [400, "provider_refused_input"]);
  assert.match(body.message, /unknown carrier/);
});

test("the x402 door lists check_carrier, fills aliases, and the pages name Ni Biashara", async () => {
  const p = nb();
  const app = createApp({ publicUrl: "https://modelmarket.dev", fetchImpl: p.fetchImpl, now: () => NB_PILOT });
  const server = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  const base = `http://127.0.0.1:${server.address().port}`;
  const rpc = async (method, params) => (await fetch(`${base}/tools/mcp/x402`, { method: "POST",
    headers: { "content-type": "application/json" }, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }) })).json();
  try {
    const out = await rpc("tools/call", { name: "check_carrier", arguments: { usdot: "44110" } });
    assert.equal(out.result.isError, false);
    assert.equal(out.result.structuredContent.pay_and_run.url, `${NB_HOST}/shelf/${NB_PILOT_SKU}?dot=44110`);
    const counters = await (await fetch(`${base}/tools/mcp/_counters`)).json();
    assert.deepEqual(counters.counters["x402:tools/call:check_carrier:ok"], { node: 1 });
    assert.match(await (await fetch(`${base}/tools/privacy`)).text(), /Ni Biashara/);
    assert.match(await (await fetch(`${base}/tools/mcp`)).text(), /Ni Biashara/);
  } finally { await new Promise((r) => server.close(r)); }
});
