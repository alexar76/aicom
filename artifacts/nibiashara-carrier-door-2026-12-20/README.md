# Ni Biashara carrier check on modelmarket.dev (2026-12-20)

Owner, 2026-12-20, after Craig (Ni Biashara) agreed to a two-week pilot: «на моделмаркет как остальные пилоты»,
«делай потом пиши ответ». Mail thread and reply draft: `PromoMaterials/outreach/nibiashara-pilot-2026-12-20/`.
All times UTC.

## Terms (Craig's mail, checked live)

- SKU `carrier-authority-check-03`, made only for this pilot, $0.03 a call (30000 atomic USDC on Base). Their
  standard `carrier-authority-check` stays $0.02. Both answer an unpaid GET with an x402 v2 quote, payee
  0x403b72e2EdbC9dB738e09D3064a6A54f8A027055 (checked 09:06).
- They count settled calls by paying wallet in their ledger; our reply proposes counting every settled call on the
  -03 SKU, minus our test wallet. Window proposed: 2026-12-21 00:00 to 2027-01-04 00:00.

## What is live

- **Door `https://modelmarket.dev/tools/mcp/x402`, tool `check_carrier`** (`okx-a2mcp/src/partners.js`, service
  `carrier-check-quote`). USDOT or MC number, digits only. Until 2027-01-04 00:00 it GETs the -03 SKU's quote with
  `X-ModelMarket-Pilot: 1`, after that the standard SKU without it. Returns price, `pay_to` and the exact GET to
  replay with `PAYMENT-SIGNATURE`. Signs nothing, holds no funds. Docs and privacy pages name Ni Biashara.
- **Catalogue entry `nibiashara-carrier-check`** on the apex hub: directory, REST search and MCP `market_search` for
  FMCSA / USDOT / carrier-check intents (en/ru/zh), GET, `per_request` 0.03, kept out by a budget under 0.03.
- **llms.txt** names `check_carrier` under "Paid jobs an agent pays itself over x402".
- **Registry entry** `deploy/mcp-registry/x402/server.json` 1.0.1 (title/description add carrier checks): NOT
  published; colleague task. The x402 door is not a signed door (`DEFAULT_DECLARED_NAMES`), so no statement.

Code: main 9af882a74, 0df94d608 (test list), 886e187fb (llms.txt, registry file).

## Rollout (factory-vps)

| | image | previous (kept stopped) |
|---|---|---|
| gateway `okx-a2mcp` | `okx-a2mcp:nb-carrier-20261220` = `sha256:0e7b0034fb38…` | `okx-a2mcp-security-prev-1797759649926570361` (`prod-20261219-8c8935787`) |
| hub `modelmarket-hub` | `modelmarket-hub:nb-carrier-20261220` = `sha256:a00cdd51b17c…`, then `nb-llms-20261220` = `sha256:08bf1a926b68…` | `modelmarket-hub-security-prev-1797760092986180783` (`hub-fairorder-20261219`), `…-1797760762695505907` (`nb-carrier`); THEMIS likewise |

- Before: all 36 files under the gateway's `/app/src` and `/app/vendor` equal main 20c4db673; all 234 hub modules
  equal main (the image also carries macOS `._*` files, harmless). Overlays FROM the running images (`kit/`,
  `hub-kit/`, `hub-llms/`: `expect.txt` checked before, new files checked after the build).
- Gateway rolled 09:40:49–09:41:24 (`rollout_container.py`, health 9485). `doors-before.txt` / `doors-after.txt`:
  only the x402 door changed (1 → 2 tools) and `/health` gained `carrier-check-quote`; the other six doors and the
  x402 index are hash-identical.
- Hub rolled 09:48:11 and 09:59:21 by `roll_apex.sh` right after a payout run (borrower: themis only; SQLite backups
  `/root/hub-backups/modelmarket-hub-pre-compactsig-20261220T094811Z.db`, `…T095921Z.db`). Hub, THEMIS and gateway
  healthy, 0 restarts; payout runs continue.
- Tests: gateway 135 passed (main checkout), hub 4608 passed / 56 skipped.

## Checked from outside

- `tools/call check_carrier {"usdot":"44110"}` at 09:41:48: 0.03 USDC, pay_to 0x403b…7055, SKU -03, GET
  `https://agents.nibiashara.biz/shelf/carrier-authority-check-03?dot=44110` with the pilot header. **This sent one
  tagged, unpaid quote request to Ni Biashara**; it settles nothing, so it is outside their counts.
- `/ai-market/v2/search`: "check a trucking company by USDOT", "FMCSA lookup", "FMCSA carrier authority" →
  `[nibiashara-carrier-check]`; "transcribe a podcast" → Speech is Cheap only; "weather in Paris" → none. Directory
  lists 8 entries. `/llms.txt` carries the new line.

## Not done / not checked

- The test payment (0.03 USDC, USDOT 44110) is the owner's; nothing was paid here. The paid answer of the -03 SKU
  (their catalog sample shows an order ticket, the $0.02 SKU a carrier record) is therefore unseen.
- Registry 1.0.1 not published.

## Test lookup (owner, 2026-12-20 17:59 UTC): not settled

`pay_test.py --pay` (first run 17:5x stopped before signing: mainnet.base.org answered 403 to the balance read; fixed
with a User-Agent and publicnode first). Second run: payer 0x6E94c380d908531f9822035d6cc4c8D2B0186C9c, 0.371674 USDC;
authorization nonce 0x79a11440fdec975ae72d31fd4a251b021ddbcc28925f5462b95c718ee0227141, valid to 18:04:17. Ni Biashara
answered 17:59:19 with HTTP 503 `fulfilment_failed_before_settlement`, `payment_status: unverified`,
`retry_payment: false`, X-Request-Id a6d08a418f4eb972, no PAYMENT-RESPONSE (`test-20261220T175916Z/`). On chain at
17:59:30 the authorization was unused and the balance unchanged; after the authorization expired (18:04:47) still unused, balance 0.371674: nothing was paid. Their free taste of the same lookup
(`/free/taste/freight`) answered 503 `taste_unavailable` at ~17:59:50, so their FMCSA side looked down. A retry needs
`~/.aicom-nibiashara-test-20261220.json` moved aside first (the script refuses to pay twice).

## Rollback

Gateway: `cd /root/nb-carrier-20261220/gw && python3 rollout_container.py okx-a2mcp --image
okx-a2mcp:prod-20261219-8c8935787 --health http://127.0.0.1:9485/health`. Hub: `bash
/root/nb-carrier-20261220/hub/roll_apex.sh hub-fairorder-20261219:modelmarket-hub` (waits for a payout run; removes the
llms.txt line too).
