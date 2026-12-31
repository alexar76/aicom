// The agreed-terms row for one x402 purchase on modelmarket.dev, checked by JobCheck (Peter Ansinger's
// service, asked for in x402-foundation/x402#2833, issuecomment-8178447141). Node 20+ alone, no packages.
//
//   node jobcheck_row.mjs open  <name>                    before paying: fix terms.json at JobCheck
//   node jobcheck_row.mjs check <name> <capture folder>   after paying: submit the result member, keep the record
//
// <name> is "row" for the purchase and "rehearsal" for the try on an earlier answer. The job's tokens stay
// in ~/.aicom-jobcheck-<name>.json (mode 0600) and are never written into this folder. What goes to JobCheck:
// terms.json and the `result` member of the answer. Nothing else of the answer is sent.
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
  console.error("usage: node jobcheck_row.mjs open <name> | check <name> <capture folder>");
  process.exit(2);
}
const OUT = join(HERE, name);
const TOKENS = join(homedir(), `.aicom-jobcheck-${name}.json`);
const expect = JSON.parse(readFileSync(join(HERE, "terms.json"), "utf8"));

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
    headers: { "content-type": "application/json", "user-agent": "jobcheck-row/1" } });
  const text = await answer.text();
  let doc;
  try { doc = JSON.parse(text); } catch { throw new Error(`${url} answered ${answer.status}, not JSON: ${text.slice(0, 200)}`); }
  return { status: answer.status, doc };
}

if (command === "open") {
  if (existsSync(TOKENS)) { console.error(`${TOKENS} exists: a job named ${name} is already open`); process.exit(1); }
  const before = new Date().toISOString();
  const { status, doc } = await post(SERVICE + "/v1/open", { expect });
  if (status !== 200 || !doc.job || !doc.token) { console.error("open refused:", status, JSON.stringify(doc)); process.exit(1); }
  writeFileSync(TOKENS, JSON.stringify({ job: doc.job, token: doc.token, worker_token: doc.worker_token }), { mode: 0o600 });
  chmodSync(TOKENS, 0o600);
  mkdirSync(OUT, { recursive: true });
  const { token, worker_token, ...shown } = doc;   // the tokens stay out of the folder
  const ours = sha256(jcs(expect));
  save("open.json", { asked_at: before, answered_at: new Date().toISOString(), answer: shown,
    terms_sha256_ours: ours, terms_file_sha256: sha256(readFileSync(join(HERE, "terms.json"))) });
  console.log(`job ${doc.job}, terms ${doc.terms_sha256}, our fingerprint of terms.json ${ours === doc.terms_sha256 ? "equal" : "differs: " + ours}`);
  process.exit(0);
}

// check
const { job, token } = JSON.parse(readFileSync(TOKENS, "utf8"));
mkdirSync(OUT, { recursive: true });
const raw = readFileSync(join(capture, "3-paid.raw"));
const answer = JSON.parse(raw.toString("utf8"));
const binding = answer.receipt_binding || {};
const result = answer[binding.output_member || "result"];
const ourDigest = sha256(jcs(result));

const checked = await post(SERVICE + "/v1/check", { job, token, expect, result,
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
const nonce = String(binding.payment?.nonce || "").toLowerCase();
const got = {
  "terms-fixed-before-payment": openedAt === null || paidAt === null ? "unresolved" : openedAt < paidAt ? "yes" : "no",
  "terms-fingerprint-equals-ours": record.terms_sha256 === sha256(jcs(expect)) ? "yes" : "no",
  "verdict": String(record.verdict ?? checked.doc.verdict),
  "result-fingerprint-equals-receipt": record.hirer_reported?.sha256 === binding.output_sha256 && binding.output_sha256 === ourDigest ? "yes" : "no",
  "record-signature-verifies-offline": signatureOk ? "yes" : "no",
  "record-names-the-payment": (nonce && recordText.includes(nonce)) || (tx && recordText.includes(String(tx).toLowerCase())) ? "yes" : "no",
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
const facts = { job, capture, paid_block: block, paid_at: paidAt, opened_at: record.opened_at ?? null, decided_at: record.decided_at ?? null,
  reasons: record.reasons ?? null, details: checked.doc.details ?? null,
  receipt_output_sha256: binding.output_sha256 ?? null, our_result_sha256: ourDigest,
  jobcheck_result_sha256: record.hirer_reported?.sha256 ?? null, whole_body_sha256: sha256(raw), got };
save("rows.json", facts);
writeFileSync(join(OUT, "rows.txt"), lines.join("\n") + "\n");
console.log(lines.join("\n"));
console.log(JSON.stringify({ job, paid_at: paidAt, opened_at: record.opened_at ?? null, reasons: record.reasons ?? null }));
process.exit(wrong ? 1 : 0);
