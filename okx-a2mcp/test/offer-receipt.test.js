// x402 Offer and Receipt extension on the paid routes: the gateway's own Ed25519 key signs an
// offer for every 402 and a receipt for every paid answer. Checked with the library's own
// verifier, which takes the key from the JWS `kid` (did:key), and through the server hooks.
import assert from "node:assert/strict";
import { mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import {
  createJWSOfferReceiptIssuer, createOfferReceiptExtension, declareOfferReceiptExtension,
  extractJWSHeader, verifyOfferSignatureJWS, verifyReceiptSignatureJWS,
} from "@x402/extensions/offer-receipt";
import { offerReceiptSigner, wellKnownManifest } from "../src/x402.js";

const keyFile = (hex) => { const f = join(mkdtempSync(join(tmpdir(), "or-")), "key"); writeFileSync(f, hex + "\n"); return f; };
const SEED = "9d61b19deffd5a60ba844af492ec2cc44449c5697b326919703bac031cae7f60";   // RFC 8032 test 1
const URL_ = "https://modelmarket.dev/x402/histor-check";
const REQUIREMENT = { scheme: "exact", network: "eip155:8453", asset: "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913",
  payTo: "0x1218ff36C5d2e3B6A565CdB1A8B1AcCFc606Ad0a", amount: "1000" };

test("no key file, no signer; a short key is refused", () => {
  assert.equal(offerReceiptSigner(""), null);
  assert.throws(() => offerReceiptSigner(keyFile("abcd")), /32-byte/);
});

test("the signer is the RFC 8032 key and names itself as a did:key", () => {
  const signer = offerReceiptSigner(keyFile(SEED));
  assert.equal(Buffer.from(signer.publicKey, "base64").toString("hex"),
    "d75a980182b10ab7d54bfed3c964073a0ee172f3daa62325af021a68f707511a");
  assert.match(signer.kid, /^did:key:(z6Mk[1-9A-HJ-NP-Za-km-z]+)#\1$/);
});

test("the server hooks sign an offer and a receipt that the library verifies from the kid", async () => {
  const signer = offerReceiptSigner(keyFile(SEED));
  const extension = createOfferReceiptExtension(createJWSOfferReceiptIssuer(signer.kid, signer));
  const declaration = declareOfferReceiptExtension({ includeTxHash: true })["offer-receipt"];

  const required = await extension.enrichPaymentRequiredResponse(declaration,
    { paymentRequiredResponse: { resource: { url: URL_ } }, requirements: [REQUIREMENT] });
  const [offer] = required.info.offers;
  assert.equal(extractJWSHeader(offer.signature).kid, signer.kid);
  const offered = await verifyOfferSignatureJWS(offer);
  assert.deepEqual([offered.resourceUrl, offered.payTo, offered.amount, offered.asset, offered.network],
    [URL_, REQUIREMENT.payTo, "1000", REQUIREMENT.asset, "eip155:8453"]);

  const tx = "0x" + "ab".repeat(32);
  const settled = await extension.enrichSettlementResponse(declaration, {
    result: { success: true, payer: "0x6E94c380d908531f9822035d6cc4c8D2B0186C9c", network: "eip155:8453", transaction: tx },
    transportContext: { request: { adapter: { getUrl: () => URL_ } } } });
  const receipt = await verifyReceiptSignatureJWS(settled.info.receipt);
  assert.deepEqual([receipt.resourceUrl, receipt.network, receipt.transaction], [URL_, "eip155:8453", tx]);
  assert.equal(receipt.payer.toLowerCase(), "0x6e94c380d908531f9822035d6cc4c8d2b0186c9c");

  // A changed payload no longer verifies.
  const [h, p, s] = offer.signature.split(".");
  const forged = Buffer.from(JSON.stringify({ ...JSON.parse(Buffer.from(p, "base64url")), amount: "1" })).toString("base64url");
  await assert.rejects(verifyOfferSignatureJWS({ ...offer, signature: `${h}.${forged}.${s}` }));
});

test("the manifest publishes the key only when there is one", () => {
  const signer = offerReceiptSigner(keyFile(SEED));
  const withKey = wellKnownManifest({ publicUrl: "https://modelmarket.dev", serviceIds: ["histor-check"], offerReceipt: signer });
  assert.deepEqual(withKey.offerReceipt, { format: "jws", algorithm: "EdDSA", kid: signer.kid, publicKey: signer.publicKey });
  assert.equal("offerReceipt" in wellKnownManifest({ publicUrl: "https://modelmarket.dev", serviceIds: ["histor-check"] }), false);
});

test("the real paywall puts a verifiable offer on its 402", async () => {
  const { createServer } = await import("node:http");
  const { generateKeyPairSync } = await import("node:crypto");
  const { default: express } = await import("express");
  const { buildPaywall } = await import("../src/x402.js");
  // A stand-in facilitator: it says what it supports and accepts whatever it is shown.
  const PAYER = "0x6E94c380d908531f9822035d6cc4c8D2B0186C9c", TX = "0x" + "cd".repeat(32);
  const facilitator = createServer((req, res) => {
    res.setHeader("content-type", "application/json");
    if (req.url.endsWith("/verify")) return res.end(JSON.stringify({ isValid: true, payer: PAYER }));
    if (req.url.endsWith("/settle")) return res.end(JSON.stringify({ success: true, transaction: TX, network: "eip155:8453", payer: PAYER }));
    res.end(JSON.stringify({ kinds: [{ x402Version: 2, scheme: "exact", network: "eip155:8453" }], extensions: [], signers: {} }));
  }).listen(0, "127.0.0.1");
  await new Promise((r) => facilitator.once("listening", r));
  const pair = generateKeyPairSync("ed25519");   // the CDP key form: base64 of seed + public key
  const cdp = Buffer.concat([pair.privateKey.export({ format: "der", type: "pkcs8" }).subarray(-32),
    pair.publicKey.export({ format: "der", type: "spki" }).subarray(-32)]).toString("base64");
  const dir = mkdtempSync(join(tmpdir(), "cdp-"));
  writeFileSync(join(dir, "cdp.json"), JSON.stringify({ id: "test-key", privateKey: cdp }));
  const signer = offerReceiptSigner(keyFile(SEED));
  let server;
  try {
  const paywall = await buildPaywall({ keyFile: join(dir, "cdp.json"), payTo: REQUIREMENT.payTo, publicUrl: "https://modelmarket.dev",
    serviceIds: ["histor-check"], offerReceipt: signer, facilitatorUrl: `http://127.0.0.1:${facilitator.address().port}` });
  const app = express();
  app.use(paywall.middleware);
  app.post("/x402/histor-check", (_req, res) => res.json({ ok: true }));
  server = app.listen(0, "127.0.0.1");
  await new Promise((r) => server.once("listening", r));
    const answer = await fetch(`http://127.0.0.1:${server.address().port}/x402/histor-check`, { method: "POST" });
    assert.equal(answer.status, 402);
    const required = JSON.parse(Buffer.from(answer.headers.get("payment-required"), "base64").toString());
    const [offer] = required.extensions["offer-receipt"].info.offers;
    const offered = await verifyOfferSignatureJWS(offer);
    assert.equal(extractJWSHeader(offer.signature).kid, signer.kid);
    assert.deepEqual([offered.resourceUrl, offered.payTo.toLowerCase(), offered.amount, offered.network],
      [URL_, REQUIREMENT.payTo.toLowerCase(), required.accepts[0].amount, "eip155:8453"]);
    assert.ok(required.extensions.bazaar, "the Bazaar listing is still there");

    // A paid call: the receipt in PAYMENT-RESPONSE verifies and names the transaction.
    const payment = { x402Version: 2, accepted: required.accepts[0], resource: required.resource, payload: {
      signature: "0x" + "11".repeat(65), authorization: { from: PAYER, to: REQUIREMENT.payTo, value: required.accepts[0].amount,
        validAfter: "0", validBefore: String(Math.floor(Date.now() / 1000) + 300), nonce: "0x" + "22".repeat(32) } } };
    const paid = await fetch(`http://127.0.0.1:${server.address().port}/x402/histor-check`, { method: "POST",
      headers: { "PAYMENT-SIGNATURE": Buffer.from(JSON.stringify(payment)).toString("base64") } });
    assert.equal(paid.status, 200);
    const settled = JSON.parse(Buffer.from(paid.headers.get("payment-response"), "base64").toString());
    const receipt = await verifyReceiptSignatureJWS(settled.extensions["offer-receipt"].info.receipt);
    assert.deepEqual([receipt.resourceUrl.replace(/^http:\/\/[^/]+/, ""), receipt.payer, receipt.network, receipt.transaction, settled.transaction],
      ["/x402/histor-check", PAYER, "eip155:8453", TX, TX]);
  } finally { server?.close(); server?.closeAllConnections?.(); facilitator.close(); facilitator.closeAllConnections(); }
});
