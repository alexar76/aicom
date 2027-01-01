import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import Ajv2020 from "ajv/dist/2020.js";
import { createApp } from "../src/app.js";
import { CARDS } from "../src/mcp/card.js";
import { PROFILE_ALIASES, PROFILES } from "../src/mcp/profiles.js";

// modelcontextprotocol/ext-server-card schema.json at 28db12c9b4a379489d46e49bf1bd4a991f05c9b7.
const SCHEMA = JSON.parse(readFileSync(new URL("./fixtures/server-card.schema.v1.json", import.meta.url), "utf8"));
const ajv = new Ajv2020({ strict: false, allErrors: true, validateFormats: false });
ajv.addSchema(SCHEMA, "card");
const validate = ajv.getSchema("card#/$defs/ServerCard");

async function serve(opts = {}) {
  const app = createApp({ publicUrl: "https://modelmarket.dev", hubUrl: "https://hub.test", hubApiKey: "hk",
                          hearthUrl: "https://hearth.test", hearthApiKey: "k", ...opts });
  const server = await new Promise((resolve) => { const s = app.listen(0, "127.0.0.1", () => resolve(s)); });
  return { base: `http://127.0.0.1:${server.address().port}/tools/mcp`, close: () => new Promise((r) => server.close(r)) };
}

test("every door, the old address included, has a card that passes the v1 schema and agrees with the server", async () => {
  assert.deepEqual(Object.keys(CARDS).sort(), [...Object.keys(PROFILES), ...Object.keys(PROFILE_ALIASES)].sort());
  assert.equal(new Set(Object.values(CARDS).map((c) => c.name)).size, Object.keys(CARDS).length);
  const s = await serve();
  try {
    for (const address of Object.keys(CARDS)) {
      const res = await fetch(`${s.base}/${address}/server-card`);
      assert.equal(res.status, 200, address);
      assert.equal(res.headers.get("content-type"), "application/mcp-server-card+json");
      const card = await res.json();
      assert.ok(validate(card), `${address}: ${ajv.errorsText(validate.errors)}`);
      assert.equal(card.name, `dev.modelmarket/${CARDS[address].name}`);
      assert.equal(card.remotes[0].url, `https://modelmarket.dev/tools/mcp/${address}`);
      const init = await (await fetch(`${s.base}/${address}`, { method: "POST", headers: { "content-type": "application/json" },
        body: JSON.stringify({ jsonrpc: "2.0", id: 1, method: "initialize", params: { protocolVersion: "2025-06-18" } }) })).json();
      assert.equal(card.websiteUrl, "https://modelmarket.dev/tools/mcp#" + (address === "emporion" ? "symmartys" : address));
      assert.equal(init.result.serverInfo.websiteUrl, card.websiteUrl);
      assert.equal(card.version, init.result.serverInfo.version);
      assert.equal(card.title, init.result.serverInfo.title);
      assert.ok(card.remotes[0].supportedProtocolVersions.includes(init.result.protocolVersion));
    }
  } finally { await s.close(); }
});

test("a card is readable from any origin, cacheable, and answers 304 and the preflight", async () => {
  const s = await serve();
  try {
    const url = `${s.base}/security/server-card`;
    const first = await fetch(url);
    const etag = first.headers.get("etag");
    assert.match(etag, /^"[0-9a-f]{64}"$/);
    assert.equal(first.headers.get("access-control-allow-origin"), "*");
    assert.equal(first.headers.get("access-control-expose-headers"), "ETag");
    assert.match(first.headers.get("cache-control"), /public, max-age=\d+/);
    const again = await fetch(url, { headers: { "if-none-match": etag } });
    assert.equal(again.status, 304);
    assert.equal(again.headers.get("access-control-allow-origin"), "*");
    assert.equal((await fetch(url, { headers: { "if-none-match": `"other", W/${etag}` } })).status, 304);
    assert.equal((await fetch(url, { headers: { "if-none-match": '"other"' } })).status, 200);
    const head = await fetch(url, { method: "HEAD" });
    assert.equal(head.status, 200);
    const pre = await fetch(url, { method: "OPTIONS", headers: { origin: "https://x.example", "access-control-request-method": "GET",
                                                                 "access-control-request-headers": "if-none-match" } });
    assert.equal(pre.status, 204);
    assert.equal(pre.headers.get("access-control-allow-origin"), "*");
    assert.match(pre.headers.get("access-control-allow-methods"), /GET/);
    assert.match(pre.headers.get("access-control-allow-headers"), /Content-Type.*If-None-Match/);
  } finally { await s.close(); }
});

test("a door that is not served has no card, and an unknown name has none", async () => {
  const s = await serve({ hubApiKey: "" });
  try {
    assert.equal((await fetch(`${s.base}/weather/server-card`)).status, 404);
    assert.equal((await fetch(`${s.base}/security/server-card`)).status, 200);
    for (const name of ["nope", "toString", "__proto__"]) assert.equal((await fetch(`${s.base}/${name}/server-card`)).status, 404, name);
  } finally { await s.close(); }
});
