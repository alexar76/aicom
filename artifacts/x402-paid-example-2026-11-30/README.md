# One paid call on modelmarket.dev with its signed records (2026-11-30)

Made for Sankalp Gilda's question in OWASP Slack (24 Nov): which signed record names an x402 settlement.
The owner ran `capture_paid_call.py --pay`; the files are what the hub answered.

| Step | Time (UTC) | What | Files |
|---|---|---|---|
| 402 | 12:03:13 | unpaid `POST /ai-market/v2/invoke` (`weather-witness`, `weather.witness@v1`): 0.002 USDC on Base; signed offer verifies under the hub's `signer_public_key` | `1-quote-and-payment-…/1-unpaid.*`, `1-offer.jws` |
| payment | 12:03 | USDC `transferWithAuthorization` over the 402's nonce, from the second payer `0x6E94…6C9c` to `0x1218…Ad0a`, block 64249106, tx `0x7818f7ba64c3358beda18bc0d6e6c926aa78738328a7c6f445a71d7b052b5220` | `2-authorization.json` |
| first redeem | 12:03 | **502**: the provider was not running on the hub's host (below) | `1-quote-and-payment-…/3-paid.*` |
| second redeem | 12:10:27 | **200** on the same payment: `PAYMENT-RESPONSE` with the transaction, the payer and the signed receipt; the receipt verifies under the hub key | `2-paid-call-…/3-paid.*`, `4-payment-response.json` |
| work receipt | 12:10 | public AWR/2 receipt `urn:uuid:c3662af5-afad-4b13-86a7-56db8d61aeb2`; its `credentialSubject.settlement.receipt` is the same JWS; `check_awr_settlement` returns no codes against the hub key; its issuer key differs from the hub key | `5-work-receipt.json` |

Payment secrets are blanked in the saved bodies. An earlier attempt at 12:00:59 sent a bare `PAYMENT-SIGNATURE`
from the deployer address and was refused (`payment_invalid`); nothing moved on chain, and its folder was not kept.

## What it showed

- The invoke route does not settle a signature. The buyer mines the transfer itself and presents the hash with
  `X-Payment-Nonce` and `X-Payment-Secret`. A stock x402 client cannot pay this route. The `/x402/*` routes (a separate
  process) take stock clients and carry no offer-receipt extension (checked on `/x402/histor-check`).
- A payment whose call failed with 502 could be redeemed seven minutes later with the same hash.

## The provider was down

`weather-witness` (systemd, port 9475) had stayed on my-vps when the apex hub moved to factory-vps; nginx on factory-vps
proxied `/providers/weather-witness/` to a local port nobody listened on, so every paid call got 502. Since when: not
established. Fixed 2026-11-30 12:07 UTC on factory-vps: system user `weather-witness`, `server.py` and the unit from
`aimarket-hub/examples/subcontract-capability/` (this repository; the copy on my-vps differed and was not compared),
`/var/lib/weather-witness` (key, daily spend) and `/etc/weather-witness.env` copied from my-vps. The owner then
disabled the unit on my-vps; its files stay there. Rollback: `systemctl disable --now weather-witness` on factory-vps,
`systemctl enable --now weather-witness` on my-vps (which does not bring the route back: nginx is on factory-vps).

## The `/x402/*` routes got the extension the same day

`okx-a2mcp` (main 5437d9e1d, live 12:21 UTC): signed offer on every 402 and signed receipt on every paid answer, the
gateway's own Ed25519 key, published in `/.well-known/x402` as `offerReceipt`.

- 12:26:29 UTC, the owner ran `capture_x402_route.py --pay`: a stock x402 payment (`PAYMENT-SIGNATURE`, the CDP
  facilitator settles) of 0.001 USDC to `/x402/histor-check`, tx
  `0x80461b47593671791855b9a6cb5f1407d49eef5434eb722ed0e67fb09384fa6e`, answer 200. Offer and receipt verify under the
  published key. Files: `3-x402-route-20261130T122629Z/`.
- That receipt carried no transaction, though the route asked for it. Fixed in main 84667735f (live 12:29 UTC,
  `okx-a2mcp:prod-20261130-84667735f`; the image before both changes is
  `okx-a2mcp:okx-list-new-20261125-blD2MjSb-mcp0728-20261126`). Covered by the test that pays the real paywall through a
  stand-in facilitator.
- 12:30:08 UTC, the owner ran the same command again: tx
  `0xa4e32ab705a9f8bd4c31af7cde40d606b6593221654d9e9bc3df0d1f71a6988b`, answer 200, and the signed receipt carries
  that transaction. Files: `4-x402-route-after-fix-20261130T123008Z/`.

## Follow-ups closed the same day

- **How long the provider was down.** nginx on factory-vps keeps 15 days of access logs. In them
  `/providers/weather-witness/invoke` was called 5 times before the fix, all 502: 20 Nov (2), 23 Nov, 28 Nov and
  30 Nov (ours). Older logs are gone, so the first failed call is not known.
- **The provider's code.** The copy on my-vps differs from this repository's `server.py` only by the refusal of
  small-order Ed25519 keys (commit 59c9c8540); the repository version is the newer one.
- **Stock x402 on the hub's invoke route: not done, by the owner's decision (30 Nov).** Someone would have to send the
  buyer's transfer: today's two transfers cost 5.0e-7 and 8.7e-7 ETH of gas (about $0.0008 and $0.0014 at $1,654 per
  ETH) against a $0.002 call. Stock clients buy the hub's capabilities through `/x402/*`.
