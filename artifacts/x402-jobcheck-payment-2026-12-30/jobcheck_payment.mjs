// JobCheck's `payment` field on one x402 purchase on modelmarket.dev (Peter Ansinger, x402-foundation/x402#2833,
// issuecomment-8214071620). Made from ../x402-jobcheck-row-2026-12-29/jobcheck_row.mjs. Node 20+ alone, no packages.
//
//   node jobcheck_payment.mjs open  <name>                    before paying: open two jobs, terms.json and terms-loose.json
//   node jobcheck_payment.mjs check <name> <capture folder>   after paying: submit the result and the payment nonce to both
//
// The second job asks for one field only. Both name the same payment: does JobCheck, or a reader, notice?
// The jobs' tokens stay in ~/.aicom-jobcheck-<name>.json (mode 0600) and are never written into this folder. What goes
// to JobCheck: the terms, the `result` member of the answer and the payment nonce, which is public on the chain.
// The folder is what capture_paid_call.py leaves (3-paid.raw, checks.json). Exit 0: every row as expected.json says.
import { createHash, createPublicKey, verify } from "node:crypto";
import { chmodSync, existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const SERVICE = "https://jobcheck.ansinger.workers.dev";
const BASE_RPC = "https://mainnet.base.org";
const HERE = dirname(fileURLToPath(import.meta.url));
const [, , command, name, capture] = process.argv;
if (!["open", "check"].includes(command) || !/^[a-z0-9-]+$/.test(name || "") || (command === "check" && !capture)) {
  console.error("usage: node jobcheck_payment.mjs open <name> | check <name> <capture folder>");
  process.exit(2);
}
const OUT = join(HERE, name);
const TOKENS = join(homedir(), `.aicom-jobcheck-${name}.json`);
const terms = (file) => JSON.parse(readFileSync(join(HERE, file), "utf8"));
const expect = terms("terms.json"), loose = terms("terms-loose.json");

// Sorted keys, no spaces. For values without lone surrogates this is RFC 8785: JSON.stringify writes numbers and
// strings the way that RFC requires, and Array.prototype.sort orders keys by UTF-16 code unit.
function jcs(value) {
  if (value === null || typeof value !== "object") return JSON.stringify(value);
  if (Array.isArray(value)) return "[" + value.map(jcs).join(",") + "]";
  return "{" + Object.keys(value).sort().map((k) => JSON.stringify(k) + ":" + jcs(value[k])).join(",") + "}";
}
const sha256 = (data) => createHash("sha256").update(data).digest("hex");
const save = (file, value) => writeFileSync(join(OUT, file), JSON.stringify(value, null, 1) + "\n");

async function post(url, body) {
  const answer = await fetch(url, { method: "POST", body: JSON.stringify(body),
    headers: { "content-type": "application/json", "user-agent": "jobcheck-payment/1" } });
  const text = await answer.text();
  let doc;
  try { doc = JSON.parse(text); } catch { throw new Error(`${url} answered ${answer.status}, not JSON: ${text.slice(0, 200)}`); }
  return { status: answer.status, doc };
}

if (command === "open") {
  if (existsSync(TOKENS)) { console.error(`${TOKENS} exists: a job named ${name} is already open`); process.exit(1); }
  const jobs = {}, shown = {};
  for (const [which, want] of [["main", expect], ["loose", loose]]) {
    const asked = new Date().toISOString();
    const { status, doc } = await post(SERVICE + "/v1/open", { expect: want });
    if (status !== 200 || !doc.job || !doc.token) { console.error("open refused:", status, doc.error ?? ""); process.exit(1); }
    jobs[which] = { job: doc.job, token: doc.token, worker_token: doc.worker_token };
    writeFileSync(TOKENS, JSON.stringify(jobs), { mode: 0o600 });
    chmodSync(TOKENS, 0o600);
    const { token, worker_token, ...rest } = doc;   // the tokens stay out of the folder
    const ours = sha256(jcs(want));
    shown[which] = { asked_at: asked, answered_at: new Date().toISOString(), answer: rest, terms_sha256_ours: ours };
    console.log(`${which}: job ${doc.job}, terms ${doc.terms_sha256}, our fingerprint ${ours === doc.terms_sha256 ? "equal" : "differs: " + ours}`);
  }
  mkdirSync(OUT, { recursive: true });
  save("open.json", shown);
  process.exit(0);
}

// check
const jobs = JSON.parse(readFileSync(TOKENS, "utf8"));
const { job, token } = jobs.main;
mkdirSync(OUT, { recursive: true });
const raw = readFileSync(join(capture, "3-paid.raw"));
const answer = JSON.parse(raw.toString("utf8"));
const binding = answer.receipt_binding || {};
const result = answer[binding.output_member || "result"];
const ourDigest = sha256(jcs(result));

const nonce = String(binding.payment?.nonce || "").toLowerCase();
if (!/^0x[0-9a-f]{64}$/.test(nonce)) { console.error("the receipt binding names no payment nonce; nothing was sent"); process.exit(1); }
const checked = await post(SERVICE + "/v1/check", { job, token, expect, result, payment: nonce,
  about: "x402 purchase on modelmarket.dev, weather.witness@v1" });
save("check-answer.json", { status: checked.status, answer: checked.doc });
const read = await post(SERVICE + "/v1/record", { job, token });
save("record-answer.json", { status: read.status, answer: read.doc });
const signed = read.doc.signed || checked.doc.signed || {};
const record = signed.record || {};
const keyDoc = await (await fetch(SERVICE + "/.well-known/jobcheck-key.json")).json();
save("jobcheck-key.json", keyDoc);

// The signature: Ed25519 over "jobcheck/v1", a newline, and the record with sorted keys and no spaces.
let signatureOk = false;
try {
  const key = createPublicKey({ format: "der", type: "spki",
    key: Buffer.concat([Buffer.from("302a300506032b6570032100", "hex"), Buffer.from(keyDoc.key, "hex")]) });
  const value = signed.signature || signed.sig || "";
  const bytes = /^[0-9a-f]+$/.test(value) ? Buffer.from(value, "hex") : Buffer.from(value, "base64");
  signatureOk = verify(null, Buffer.from("jobcheck/v1\n" + jcs(record), "utf8"), key, bytes);
} catch (error) { signatureOk = false; }

// When the payment entered the chain, from a public Base node; checks.json holds the block number.
let paidAt = null, block = null, tx = null;
try {
  const checks = JSON.parse(readFileSync(join(capture, "checks.json"), "utf8"));
  block = checks.block; tx = checks.transaction_sent;
  const node = await post(BASE_RPC, { jsonrpc: "2.0", id: 1, method: "eth_getBlockByNumber", params: ["0x" + block.toString(16), false] });
  paidAt = parseInt(node.doc.result.timestamp, 16);
} catch (error) { paidAt = null; }

const openedAt = typeof record.opened_at === "number" ? (record.opened_at > 1e11 ? record.opened_at / 1000 : record.opened_at) : null;
const recordText = JSON.stringify(record).toLowerCase();

// The second job: other terms, the same result, the same payment. Then the same check again with another payment.
const second = jobs.loose;
const looseCheck = await post(SERVICE + "/v1/check", { job: second.job, token: second.token, expect: loose, result, payment: nonce });
const other = "0x" + "0".repeat(63) + "1";
const again = await post(SERVICE + "/v1/check", { job: second.job, token: second.token, expect: loose, result, payment: other });
const looseRead = await post(SERVICE + "/v1/record", { job: second.job, token: second.token });
save("loose.json", { check: { status: looseCheck.status, answer: looseCheck.doc }, check_again_with_another_payment: { status: again.status, answer: again.doc },
  record: { status: looseRead.status, answer: looseRead.doc } });
const looseRecord = looseRead.doc.signed?.record || {};
const got = {
  "terms-fixed-before-payment": openedAt === null || paidAt === null ? "unresolved" : openedAt < paidAt ? "yes" : "no",
  "terms-fingerprint-equals-ours": record.terms_sha256 === sha256(jcs(expect)) ? "yes" : "no",
  "verdict": String(record.verdict ?? checked.doc.verdict),
  "result-fingerprint-equals-receipt": record.hirer_reported?.sha256 === binding.output_sha256 && binding.output_sha256 === ourDigest ? "yes" : "no",
  "record-signature-verifies-offline": signatureOk ? "yes" : "no",
  "record-names-the-payment": (nonce && recordText.includes(nonce)) || (tx && recordText.includes(String(tx).toLowerCase())) ? "yes" : "no",
  "named-payment-equals-receipt-nonce": record.hirer_reported?.payment === nonce ? "yes" : "no",
  "second-job-names-the-same-payment": looseRecord.hirer_reported?.payment === nonce && looseRecord.job !== record.job ? "yes" : "no",
  "second-job-verdict": String(looseRecord.verdict),
  "payment-can-be-changed-after-the-check": looseRecord.hirer_reported?.payment === other ? "yes" : "no",
  "record-shows-that-the-payment-is-named-elsewhere": recordText.includes(second.job) || looseRecord.hirer_reported?.payment_seen !== undefined ? "yes" : "no",
  "seller-reported-to-jobcheck": record.worker_reported ? "yes" : "no",
};
const expected = JSON.parse(readFileSync(join(HERE, "expected.json"), "utf8")).rows;
let wrong = 0;
const lines = [];
for (const [row, want] of Object.entries(expected)) {
  const ok = got[row] === want;
  if (!ok) wrong += 1;
  lines.push(`${ok ? "as expected" : "DIFFERS    "}  ${row}: ${got[row]}${ok ? "" : ` (expected ${want})`}`);
}
const facts = { job, second_job: second.job, payment_nonce: nonce, capture, paid_block: block, paid_at: paidAt, opened_at: record.opened_at ?? null, decided_at: record.decided_at ?? null,
  reasons: record.reasons ?? null, details: checked.doc.details ?? null,
  receipt_output_sha256: binding.output_sha256 ?? null, our_result_sha256: ourDigest,
  jobcheck_result_sha256: record.hirer_reported?.sha256 ?? null, whole_body_sha256: sha256(raw), got };
save("rows.json", facts);
writeFileSync(join(OUT, "rows.txt"), lines.join("\n") + "\n");
console.log(lines.join("\n"));
console.log(JSON.stringify({ job, paid_at: paidAt, opened_at: record.opened_at ?? null, reasons: record.reasons ?? null }));
process.exit(wrong ? 1 : 0);
