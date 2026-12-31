#!/usr/bin/env node
// terms_check.mjs BASE_URL PRODUCT CAPABILITY SOURCE_HUB INPUT_JSON — a stranger's check of the signed output terms on a real
// 402, with Node alone. It asks for a priced capability without paying, then checks the statement under the key the hub
// publishes, against the schema in the 402, the schema in the hub's signed catalogue, and the payment nonce. Nothing is paid.
import { createHash, createPublicKey, verify } from "node:crypto";
const [base, product, capability, source, input = "{}"] = process.argv.slice(2);
const B = base.replace(/\/+$/, ""), UA = { "user-agent": "aicom-verify" };
const jcs = (v) => v === null || typeof v !== "object" ? JSON.stringify(v)
  : Array.isArray(v) ? "[" + v.map(jcs).join(",") + "]"
  : "{" + Object.keys(v).sort().map((k) => JSON.stringify(k) + ":" + jcs(v[k])).join(",") + "}";
const h = (v) => createHash("sha256").update(jcs(v), "utf8").digest("hex");
let failed = 0;
const row = (name, ok, note = "") => { console.log((ok ? "ok   " : "FAIL ") + name + (note ? `  (${note})` : "")); if (!ok) failed++; };
const wk = await (await fetch(B + "/.well-known/ai-market.json", { headers: UA })).json();
const key = createPublicKey({ format: "jwk", key: { kty: "OKP", crv: "Ed25519", x: Buffer.from(wk.signer_public_key, "base64").toString("base64url") } });
const open = (jws) => { const [a, b, s] = jws.split("."); return verify(null, Buffer.from(a + "." + b), key, Buffer.from(s, "base64url")) ? JSON.parse(Buffer.from(b, "base64url")) : null; };
const r = await fetch(B + "/ai-market/v2/invoke", { method: "POST", headers: { ...UA, "content-type": "application/json" }, body: JSON.stringify({ product_id: product, capability_id: capability, source_hub: source, input: JSON.parse(input) }) });
const a = await r.json();
row("402", r.status === 402, `HTTP ${r.status} ${a.error ?? ""}`);
const jws = a.extensions?.["aimarket-output-terms"]?.info?.terms?.signature;
const t = jws ? open(jws) : null;
row("the statement verifies under the hub's published key", t !== null && t.type === "aimarket-output-terms" && t.version === 1);
row("it is about this capability", t?.capabilityId === capability, `${t?.capabilityId} from ${t?.sourceHub}`);
row("it names this 402's payment nonce", !!a.nonce && t?.paymentNonce === a.nonce);
const schema = a.accepts?.[0]?.outputSchema;
row("its digest is of the schema in this 402", !!schema && t?.outputSchemaSha256 === h(schema), `${jcs(schema ?? null).length} characters`);
const tools = (await (await fetch(B + "/ai-market/v2/manifest", { headers: UA })).json()).tools ?? [];
row("and of the schema in the hub's catalogue", tools.some((x) => x.capability_id === capability && t?.outputSchemaSha256 === h(x.output_schema ?? {})));
const header = r.headers.get("payment-required") ?? "", v2 = header ? JSON.parse(Buffer.from(header, "base64")) : {};
row("PAYMENT-REQUIRED carries the terms of payment only", !!header && !v2.extensions?.["aimarket-output-terms"], `${header.length} characters`);
const offer = v2.extensions?.["offer-receipt"]?.info?.offers?.[0];
row("the x402 offer still verifies, with its eight fields", offer ? Object.keys(open(offer.signature) ?? {}).length === 8 : false);
console.log(failed ? `${failed} check(s) failed` : "all checks passed");
process.exit(failed ? 1 : 0);
