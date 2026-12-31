# JobCheck's `payment` field on one x402 purchase, prepared 30 December 2026

Peter Ansinger added an optional `payment` to JobCheck after our comment of 30 December and asked whether it is enough to tell two
purchases with the same answer apart (x402-foundation/x402#2833, issuecomment-8214071620). Owner, 30 December: «делай тестовую
покупку». The owner pays.

**State: bought and checked, 30 December 2026 11:59 UTC. All twelve rows came out as `expected.json` says. The reply is not posted.**

- Transaction `0x1cade7d43c677546c746fd20b114d5780152d35cae5a215bce3e0d46933937f5`, block 77207853, 11:59:06 UTC, 34 seconds after the
  terms (jobs `ed2dc192…` and `39803048…`). Two nodes give the same transfer of 2000 units and the same nonce (`chain-check.json`; the
  block was not finalized yet).
- `capture/`: the exchange, the payment secret blanked. `payment-row/`: both signed records.
- Both jobs name the same payment and say `pass`; a second check with another payment was refused (409).

- `terms.json`: the same terms as on 29 December (`../x402-jobcheck-row-2026-12-29/terms.json`). `terms-loose.json`: one field only.
- `expected.json`: twelve rows, written before the jobs were opened.
- `jobcheck_payment.mjs`: `open` fixes both sets of terms at JobCheck before the payment; `check` sends the `result` member and the
  payment nonce of the receipt to both jobs, then tries to change the payment of the second one.
- `payment-rehearsal/`: a run on the answer of 29 December. Eleven rows as expected; `terms-fixed-before-payment` is "no", as it must
  be, because the jobs were opened after that payment.

What it is for: the record names the payment (a pass cannot be moved to another purchase), and two jobs with different terms can name
the same payment without either record saying so. JobCheck says itself that it does not look the payment up.

## The purchase (the owner runs it), from the repository root

    uv run --project aimarket-hub python artifacts/x402-paid-example-2026-11-30/capture_paid_call.py --pay

Then `node artifacts/x402-jobcheck-payment-2026-12-30/jobcheck_payment.mjs check payment-row <capture folder>`, once: verdicts are final.

## Not tried

- A nonce made from the job and the terms: our hub accepts only the nonce it issued in the 402 (`settle.py`).
- `deliver`: our hub does not call JobCheck.
- The buyer and the seller are both ours.
