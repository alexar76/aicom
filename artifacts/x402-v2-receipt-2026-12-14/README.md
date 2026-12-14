# One real receipt binding version 2 (x402-paid call), 2026-12-14

For viftode4 in x402-foundation/x402#2833 (comment of 2026-12-14 12:23 UTC): he asked for one v2 receipt and its order
nonce to run two cases against the live verifier. No real v2 binding existed: hub 3.23.0 (`../hub-binding-payment-2026-12-14/`)
was rolled out without a paid call. Owner: «ну делай, деньги посмотри откуда взять…»; the owner ran the command himself.

## The call (13:21 UTC)

`uv run --project aimarket-hub python artifacts/x402-paid-example-2026-11-30/capture_paid_call.py --pay` from the
repository root (a dry run without `--pay` was checked first: signed 402, price and recipient as the script expects).

- `POST https://modelmarket.dev/ai-market/v2/invoke`, `weather-witness` / `weather.witness@v1`, input `{"city": "Berlin"}`.
- 0.002 USDC on Base from the second payer `0x6E94c380d908531f9822035d6cc4c8D2B0186C9c` (0.373674 USDC before) to the
  hub's payTo `0x1218ff36C5d2e3B6A565CdB1A8B1AcCFc606Ad0a`, tx `0x31061efff8f84452da32b223247e29e60ec8145640ed5330bccc6243522550e6`,
  block 70320625. Plus gas from the payer.
- Order nonce (EIP-3009 nonce of the hub's 402): `0x6515deebaf0e4f3a6b19138cdd48bd43e1caa3f0c8340e6b9047fb9df0d23b4b`.
- Answer 200 with `receipt_binding` `v: 2` and `payment` `{x402, eip155:8453, payer, nonce}`; the nonce equals the 402's.
- `capture/` = the script's files (payment secret blanked). Wallets were coordinated with the Multika session, which
  planned a separate top-up of 0x1218 from the PoV buyer wallet; this call used neither 0x1218 nor that wallet as a source.

## Checks against the live verifier (13:22 UTC), `verify-checks/`

| request | receipt valid | binding signature | payment_matches | binding valid |
|---|---|---|---|---|
| 1 as served, own order nonce | true | true | true | true |
| 2 own binding, nonce of the 2026-11-30 paid call `0x23ec5051…1d25` | true | true | false | false |
| 3 `payment` removed, `v` = 1 | true | false | — | false |
| 3b as 3, with the own order nonce | true | false | false | false |

`v2-receipt-sample.json` is the answer trimmed to `success`, `result`, `receipt`, `receipt_binding` (+ order nonce and
transaction); it re-verifies as valid with `payment_matches: true`. The response must keep `receipt`, or the binding
reports `receipt_matches: false`.

Reply draft (not posted; owner 14.12: post on 2026-12-15, the ACS #673 reply to Mayur on 12-16): `PromoMaterials/outreach/x402-2833-viftode4-v2-receipt-2026-12-15/reply.md`.
