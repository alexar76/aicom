// One paid answer of modelmarket.dev with receipt binding version 3 (spec 7.3.9), run through the six
// delivery cases of x402-foundation/x402#2833 and their neighbours. Node 20+ alone; no code shared with the hub.
//
//   node delivery_cases.mjs <capture folder> [--live]
//
// The folder is what capture_paid_call.py leaves: 3-paid.raw (the answer's bytes as received),
// 3-paid.headers.json, 3-request.json and agent-marketplace.json (the hub's key). expected.json was
// written before the purchase. --live also asks the hub's own public verifier. Exit 0: every row as expected.
import { createHash, createPublicKey, verify } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";

const FIELDS = ["v", "hub", "receipt_nonce", "receipt_signer", "canonicalization", "input_sha256",
  "output_member", "output_media_type", "output_sha256", "client_nonce", "timestamp", "payment"];
const OTHER_NONCE = "0x6515deebaf0e4f3a6b19138cdd48bd43e1caa3f0c8340e6b9047fb9df0d23b4b"; // our call of 14 December

function jcs(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + value.map(jcs).join(",") + "]";
  return "{" + Object.keys(value).sort().map((k) => JSON.stringify(k) + ":" + jcs(value[k])).join(",") + "}";
}
const sha256 = (data) => createHash("sha256").update(data).digest("hex");
const essence = (type) => type.split(";")[0].trim().toLowerCase();

// The first thing that is wrong, or "delivery_matches".
function check({ raw, contentType, input, paymentNonce, hubKey }) {
  let answer;
  try { answer = JSON.parse(raw.toString("utf8")); } catch { return "answer_unreadable"; }
  const b = answer.receipt_binding;
  if (!b || b.v !== 3) return "no_v3_binding";
  if (!b.signature?.value) return "binding_unsigned";
  const bound = Object.fromEntries(FIELDS.map((f) => [f, b[f] ?? null]));
  const key = createPublicKey({ format: "der", type: "spki",
    key: Buffer.concat([Buffer.from("302a300506032b6570032100", "hex"), Buffer.from(hubKey, "base64")]) });
  const signed = Buffer.from("receipt_binding:3|" + sha256(jcs(bound)), "utf8");
  // The hub signs the binding. b.receipt_signer may be another key: a routed answer carries its provider's receipt.
  if (!verify(null, signed, key, Buffer.from(b.signature.value, "base64"))) return "binding_signature_invalid";
  if (b.canonicalization !== "rfc8785") return "canonicalization_unknown";
  if (b.receipt_nonce !== answer.receipt?.nonce) return "receipt_differs";
  if (b.input_sha256 !== sha256(jcs(input))) return "input_digest_differs";
  if (b.output_sha256 !== sha256(jcs(answer[b.output_member]))) return "output_digest_differs";
  if (b.payment?.nonce?.toLowerCase() !== paymentNonce.toLowerCase()) return "payment_differs";
  if (!contentType) return "media_type_unresolved";
  if (essence(contentType) !== essence(b.output_media_type)) return "media_type_differs";
  return "delivery_matches";
}

const [folder, flag] = process.argv.slice(2);
const read = (name) => readFileSync(join(folder, name));
const request = JSON.parse(read("3-request.json"));
const headers = Object.entries(JSON.parse(read("3-paid.headers.json")).headers);
const own = {
  raw: read("3-paid.raw"),
  contentType: headers.find(([k]) => k.toLowerCase() === "content-type")?.[1] ?? "",
  input: request.body.input,
  paymentNonce: request.payment_nonce,
  hubKey: JSON.parse(read("agent-marketplace.json")).signer_public_key,
};
const expected = JSON.parse(readFileSync(new URL("./expected.json", import.meta.url), "utf8"));

const text = own.raw.toString("utf8");
const answer = JSON.parse(text);
const member = answer.receipt_binding.output_member;
const edit = (change) => { const copy = structuredClone(answer); change(copy); return Buffer.from(JSON.stringify(copy)); };
function sameLength() { // one digit of the answer changed, not one byte more or less
  const start = text.indexOf(JSON.stringify(member) + ":");
  const at = start + text.slice(start).search(/[0-9]/);
  const changed = Buffer.from(text.slice(0, at) + (text[at] === "9" ? "8" : String(+text[at] + 1)) + text.slice(at + 1));
  if (changed.length !== own.raw.length || jcs(JSON.parse(changed)[member]) === jcs(answer[member])) {
    throw new Error("could not build the same-length case");
  }
  return changed;
}
const cases = {
  "as-served": own,
  "body-substituted-same-length": { ...own, raw: sameLength() },
  "body-truncated": { ...own, raw: own.raw.subarray(0, Math.floor(own.raw.length / 2)) },
  "body-truncated-still-json": { ...own, raw: edit((a) => { delete a[member][Object.keys(a[member]).at(-1)]; }) },
  "digest-bound-to-different-settlement": { ...own, paymentNonce: OTHER_NONCE },
  "digest-relabelled-to-different-settlement": { ...own, paymentNonce: OTHER_NONCE,
    raw: edit((a) => { a.receipt_binding.payment = { ...a.receipt_binding.payment, nonce: OTHER_NONCE }; }) },
  "digest-unsigned-beside-receipt": { ...own, raw: edit((a) => { delete a.receipt_binding.signature; }) },
  "content-type-mismatch": { ...own, contentType: "text/html" },
  "content-type-parameters-differ": { ...own, contentType: "application/json; charset=utf-8" },
  "content-type-unobserved": { ...own, contentType: "" },
  "hash-matches-quality-disputed": own,
};

console.log(`answer: ${own.raw.length} bytes, sha256 ${sha256(own.raw)}, Content-Type ${own.contentType}`);
let wrong = 0;
const row = (name, want, got) => {
  if (want !== got) wrong++;
  console.log(`${want === got ? "ok  " : "DIFF"} ${name.padEnd(42)} ${got}${want === got ? "" : `   expected ${want}`}`);
};
for (const [name, input] of Object.entries(cases)) row(name, expected.offline[name], check(input));

if (flag === "--live") {
  const ask = async (a, extra) => {
    const res = await fetch("https://modelmarket.dev/ai-market/v2/receipts/verify", { method: "POST",
      headers: { "content-type": "application/json" },
      body: JSON.stringify({ receipt: a.receipt, response: a, input: own.input,
        payment_nonce: own.paymentNonce, content_type: own.contentType, ...extra }) });
    const said = await res.json();
    return `receipt ${said.valid}, binding ${said.binding?.valid}`;
  };
  const other = JSON.parse(cases["body-substituted-same-length"].raw);
  row("live: as-served", expected.live["as-served"], await ask(answer, {}));
  row("live: body-substituted-same-length", expected.live["body-substituted-same-length"], await ask(other, {}));
  row("live: digest-bound-to-different-settlement", expected.live["digest-bound-to-different-settlement"],
    await ask(answer, { payment_nonce: OTHER_NONCE }));
  row("live: content-type-mismatch", expected.live["content-type-mismatch"], await ask(answer, { content_type: "text/html" }));
}
console.log(wrong ? `${wrong} row(s) differ from expected.json` : "every row as written down before the purchase");
process.exit(wrong ? 1 : 0);
