# One real receipt binding version 3 for x402#2833, prepared 27 December 2026

viftode4 asked the whole thread on 26 December (x402-foundation/x402#2833, issuecomment-8101421203) who runs a delivery check on their
own real purchases this month, offered to run the receipt shape against six cases, and wants the expected results written down before
the run. Owner, 27 December: «Готовь».

**State: bought and checked, 27 December 17:30 UTC; the reply is not posted.** `expected.json` was committed before the purchase
(`0aa583936`) and was not changed after it.

## Result

- 0.002 USDC on Base, transaction `0x514de43a1e73a0b2c49ae7531369e91e2b91fdac49ab9fc2f5ded276f8e27244`, block 76011356. Two public nodes give
  the same receipt: one transfer of 2000 units from the payer to the hub's payTo, and the authorization nonce equals the one the binding
  names. The block was not finalized yet at 17:31 UTC.
- `capture/`: the exchange, the payment secret blanked. The answer is 20,238 bytes, SHA-256
  `2f962e845f538d126ccf76a5e99ca8c99ff4f487c0a0b2c0a69f907ff0506d3f`.
- `check-output.txt`: all 11 offline rows and all 4 rows of the live verifier as expected.
- The buyer and the seller are both ours, and the reply says so.

## The purchase (the owner runs it)

`../x402-paid-example-2026-11-30/capture_paid_call.py --pay`, the script of 14 December: `weather.witness@v1`, 0.002 USDC on Base plus gas
from the second payer `0x6E94…6C9c` to the hub's payTo `0x1218…Ad0a`. Two additions: it asks for version 3 by header, and it keeps the
answer's bytes as received (`3-paid.raw`) with the request beside them. Any other price, recipient or token stops it before signing.

## The check

`node delivery_cases.mjs <capture folder> --live`, Node alone, no code shared with the hub. Eleven rows offline (the six cases of the
thread and five neighbours) and four against the hub's public verifier.

| Case of the thread | Expected with version 3 |
|---|---|
| body-substituted-same-length | output digest differs |
| body-truncated | the answer does not parse; if the cut leaves valid JSON, the output digest differs |
| digest-bound-to-different-settlement | payment differs; renaming the payment in the binding breaks its signature |
| digest-unsigned-beside-receipt | no signature on the binding, refused |
| content-type-mismatch | the signed `application/json` against an observed `text/html`: differs |
| hash-matches-quality-disputed | matches: the binding says nothing about quality |

What version 3 does not have: a digest of the complete HTTP body (it digests the JSON value of one member, because it travels inside the
body), a byte count, and the media type the buyer observed. The buyer has to keep the last one.

## Tried before the purchase

- The x402 delivery of `receipt-binding-v3-signed.json` (test key): 11 of 11 offline rows.
- A free live answer of modelmarket.dev (`histor.changes@v1`, binding version 3, `payment` null): the binding verifies, and only the rows
  that need a payment differ, as they must.
- The payment script without `--pay`: signed offer, price and recipient as expected; no key read.
