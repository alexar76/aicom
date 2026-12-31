#!/usr/bin/env node
// live_check.mjs BASE_URL [PRODUCT CAPABILITY SOURCE_HUB INPUT_JSON] — a stranger's check of receipt binding version 3
// on a running hub, with Node alone. It calls a free capability twice (HISTOR's list of recent changes by default):
// without the version header, where the earlier form must come back unchanged, and with it. The version 3 binding
// is then recomputed here: both digests from the parsed body (RFC 8785), the signed bytes, and the Ed25519 signature
// against the key the hub publishes in /.well-known/ai-market.json. Last, the hub's own /receipts/verify is asked
// with the Content-Type this client saw, and with text/html. Nothing is paid.
// EXPECT_DEFAULT=3 is for a hub whose operator made version 3 the default: there a call without the header must get
// version 3 and a call with X-Receipt-Binding-Version: 2 the earlier form.
import { createHash, createPublicKey, randomBytes, verify } from "node:crypto";

const [base, product = "histor", capability = "histor.changes@v1", sourceHub = "https://histor.modelmarket.dev",
  inputJson = '{"limit":3}'] = process.argv.slice(2);
const B = base.replace(/\/+$/, "");
const FIELDS = ["v", "hub", "receipt_nonce", "receipt_signer", "canonicalization", "input_sha256",
  "output_member", "output_media_type", "output_sha256", "client_nonce", "timestamp", "payment"];
const jcs = (v) => v === null || typeof v !== "object" ? JSON.stringify(v)
  : Array.isArray(v) ? "[" + v.map(jcs).join(",") + "]"
  : "{" + Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + jcs(v[k])).join(",") + "}";
const sha256 = (text) => createHash("sha256").update(text, "utf8").digest("hex");
let failed = 0;
const row = (name, ok, note = "") => { console.log((ok ? "ok   " : "FAIL ") + name + (note ? "  (" + note + ")" : "")); if (!ok) failed++; };
const post = async (path, body, headers = {}) => {
  const r = await fetch(B + path, { method: "POST", headers: { "content-type": "application/json", "user-agent": "aicom-verify", ...headers }, body: JSON.stringify(body) });
  const text = await r.text();
  let json = null; try { json = JSON.parse(text); } catch { /* not JSON */ }
  return { status: r.status, type: r.headers.get("content-type"), json, text };
};

const health = await (await fetch(B + "/ai-market/v2/health", { headers: { "user-agent": "aicom-verify" } })).json();
const wellKnown = await (await fetch(B + "/.well-known/ai-market.json", { headers: { "user-agent": "aicom-verify" } })).json();
const key = wellKnown.signer_public_key;
console.log(`${B}: version ${health.version}, signer ${String(key).slice(0, 12)}…`);
const input = JSON.parse(inputJson);
const call = { product_id: product, capability_id: capability, source_hub: sourceHub, input };

const plain = await post("/ai-market/v2/invoke", call);
row("without the header the call is delivered", plain.status === 200 && plain.json?.success === true, `HTTP ${plain.status}`);
const pv = plain.json?.receipt_binding?.v;
if (process.env.EXPECT_DEFAULT === "3") {
  row("without the header the binding is version 3", pv === 3 && plain.json.receipt_binding.canonicalization === "rfc8785", `v=${pv}`);
  const earlier = await post("/ai-market/v2/invoke", call, { "x-receipt-binding-version": "2" });
  const ev = earlier.json?.receipt_binding?.v;
  row("X-Receipt-Binding-Version: 2 still gets the earlier form", (ev === 1 || ev === 2) && !("canonicalization" in earlier.json.receipt_binding), `v=${ev}`);
  const checked = (await post("/ai-market/v2/receipts/verify", { receipt: earlier.json.receipt, response: earlier.json, input })).json?.binding ?? {};
  row("and the hub's verifier still accepts that earlier form", checked.valid === true);
} else {
  row("without the header the binding is the earlier form", pv === 1 || pv === 2, `v=${pv}`);
}

const nonce = "live-check-" + randomBytes(6).toString("hex");
const asked = await post("/ai-market/v2/invoke", call, { "x-client-nonce": nonce, "x-receipt-binding-version": "3" });
row("with the header the call is delivered", asked.status === 200 && asked.json?.success === true, `HTTP ${asked.status}`);
const answer = asked.json ?? {};
const b = answer.receipt_binding ?? {};
row("version 3 names rfc8785 and application/json", b.v === 3 && b.canonicalization === "rfc8785" && b.output_media_type === "application/json");
row("payment is present and null on a free call", "payment" in b && b.payment === null);
row("the buyer's nonce is bound", b.client_nonce === nonce);
row("input digest recomputed here", b.input_sha256 === sha256(jcs(input)));
const out = answer[b.output_member];
row("output digest recomputed here", out !== undefined && b.output_sha256 === sha256(jcs(out)), `${jcs(out ?? null).length} canonical characters`);
const canonical = "receipt_binding:3|" + sha256(jcs(Object.fromEntries(FIELDS.map((f) => [f, b[f] ?? null]))));
let signed = false;
try {
  const pub = createPublicKey({ key: Buffer.concat([Buffer.from("302a300506032b6570032100", "hex"), Buffer.from(key, "base64")]), format: "der", type: "spki" });
  signed = verify(null, Buffer.from(canonical, "utf8"), pub, Buffer.from(b.signature.value, "base64"));
} catch { /* reported below */ }
row("Ed25519 signature under the hub's published key", signed);
row("the binding names this hub and this receipt", b.receipt_nonce === answer.receipt?.nonce && String(b.hub).replace(/\/+$/, "") === String(wellKnown.hub_url ?? b.hub).replace(/\/+$/, ""), String(b.hub));
row("the answer came as application/json", /^application\/json/i.test(asked.type ?? ""), String(asked.type));

const check = async (extra) => (await post("/ai-market/v2/receipts/verify", { receipt: answer.receipt, response: answer, input, client_nonce: nonce, ...extra })).json?.binding ?? {};
const same = await check({ content_type: asked.type });
row("the hub's verifier agrees, with the observed Content-Type", same.valid === true && same.media_type_matches === true && same.output_matches === true && same.input_matches === true, JSON.stringify(same).slice(0, 160));
const none = await check({});
row("no observed type, no media type row", none.valid === true && !("media_type_matches" in none));
const html = await check({ content_type: "text/html; charset=utf-8" });
row("text/html observed does not match", html.media_type_matches === false && html.valid === false && html.signature_valid === true);
console.log(failed ? `${failed} check(s) failed` : "all checks passed");
process.exit(failed ? 1 : 0);
