# The agreed-terms row for one x402 purchase, prepared 29 December 2026

Peter Ansinger asked `@alexar76` in x402-foundation/x402#2833 (29 December 07:44 UTC, issuecomment-8178447141) to add an agreed-terms
row to our next test purchase: fix the expected fields or schema at his JobCheck before paying, submit the `result` member afterwards,
and publish the finding even if it disagrees with our own list. Owner, 29 December: «Делаем покупку»; the owner pays.

**State: bought and checked, 29 December 2026 16:59 UTC. All seven rows came out as `expected.json` says. The reply is not posted.**

## Result

- Terms fixed at JobCheck at 16:57:46 UTC (job `773f33a7f80354c7c8453628b57926c3`, `row/open.json`), after `terms.json` and
  `expected.json` were in main (`660239aa4`).
- 0.002 USDC on Base, transaction `0xd11a50fa41c58d14bef89970d5c6d1ff3f2d8f0cd4680d81393013f6c7964878`, block 76865935, block time
  16:59:22 UTC, 96 seconds after the terms. Two public nodes give the same receipt: one transfer of 2000 units from the payer to the
  hub's payTo, and the authorization nonce equals the one the binding names (`chain-check.json`). The block was not finalized yet.
- `capture/`: the exchange, the payment secret blanked. The answer is 20,240 bytes, SHA-256
  `0d43de567865fed86b3df4a59fbcede3713cd9f9d7381f96bd771517fe3725d7`.
- `row/`: JobCheck's answers, the signed record and `rows.txt`. Verdict `pass` (`schema_matches`) at 16:59:47 UTC. JobCheck's
  fingerprint of the result, the receipt binding's `output_sha256` and our own recomputation are all
  `83c0338b44fc2d84c5eeffdbe3722c2bfa9a16cf424376cb05b94775b4923153`. The record's signature verifies offline; with the verdict
  or the digest edited it fails. The record names no payment, and `worker_reported` is null.
- `delivery-cases-output.txt`: the same answer through the check of 27 December (`../x402-v3-receipt-2026-12-27/delivery_cases.mjs
  --live`): 11 offline rows and 4 live rows as expected.
- The buyer and the seller are both ours.

## What is fixed before the purchase

- `terms.json`: what the buyer expects of `weather.witness@v1` for Berlin. It is the output schema the seller publishes
  (`aimarket-hub/examples/subcontract-capability/capability.json`) with the members a buyer needs marked as required and the city
  named. Only the rules JobCheck checks are used: type, properties, required, items, enum.
- `expected.json`: the seven rows we expect, written before the job was opened.
- `jobcheck_row.mjs`: Node alone. `open` fixes the terms at JobCheck, `check` submits the `result` member of the answer and keeps
  the signed record. The job's tokens stay in `~/.aicom-jobcheck-<name>.json`, outside this folder.

What goes to JobCheck: `terms.json` and the `result` member. The receipt, the binding and the payment are not sent.

## Rehearsal, 29 December 16:56 UTC

`rehearsal/`: the same terms against the answer of 27 December (`../x402-v3-receipt-2026-12-27/capture`), which is already public in
the thread. Six rows as expected; `terms-fixed-before-payment` is "no", as it must be: the job was opened two days after that payment.

- Verdict `pass`, reason `schema_matches`.
- JobCheck's fingerprint of the result is `dc00b64b…f142`, the `output_sha256` that receipt signs.
- The record's Ed25519 signature verifies offline under the key at `/.well-known/jobcheck-key.json`.
- The record names no payment: no nonce and no transaction.

## The purchase (the owner runs it), then the check

From the repository root, as on 14 and 27 December:

    uv run --project aimarket-hub python artifacts/x402-paid-example-2026-11-30/capture_paid_call.py --pay

Then `node artifacts/x402-jobcheck-row-2026-12-29/jobcheck_row.mjs check row <capture folder>`.

## Limits

- The buyer and the seller are both ours.
- The seller does not call JobCheck, so `worker_reported` stays empty: the record holds the buyer's report only.
- The check runs on JobCheck's side. Only the record can be verified offline.
- "Terms fixed before payment" compares JobCheck's `opened_at` with the time of the block that holds the payment, read from a public
  Base node.
