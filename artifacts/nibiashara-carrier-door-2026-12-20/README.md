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

## Authorized paid repeat, 2026-12-21 18:20 UTC

The owner authorized one paid repeat at $0.03 and activation only after successful paid delivery. The earlier free-taste
request had returned a rate limit lasting until 22 December 00:01 UTC. We left that endpoint alone. The dedicated paid
SKU returned a valid unpaid x402 v2 quote for 30,000 atomic USDC, Base 8453, the agreed recipient and USDOT 44110.
Before signing, Base block 73434171 confirmed the original nonce was unused, its authorization had expired and the
test payer held 371,674 atomic USDC. The original state was archived; the existing one-shot guard was used for the repeat.

- Paid request sent 18:20:45 UTC. Response 18:20:47: HTTP 503 `fulfilment_failed_before_settlement`,
  `payment_status: unverified`, `retry_payment: false`, X-Request-Id `a6d8e713eeb1d835`.
  No carrier record and no PAYMENT-RESPONSE were returned.
- At 18:22:09 UTC the previous and new authorizations were unused, balance unchanged, on both Base RPCs.
- At 18:26:10 UTC, after the new authorization's expiry bound of 18:25:45 UTC, blocks 73435963 and 73435969
  again showed both nonces unused and 371,674 units. The new authorization is expired. No USDC settled.
- Evidence: [repeat response and quote](test-20261221T182044Z/) and
  [final chain check](test-20261221T182044Z/chain-after-expiry.json). The only state files retained are the original archived
  failed authorization and the guard for the new attempt.
- The existing automatic retest was paused after this single authorized request, following its stopping condition.
  The public landing still returns 200 and [its status](https://modelmarket.dev/services/carrier-status.json) is pending.
  The activation condition was not met. No production changes were made.

## Availability monitoring resumed, 2026-12-21

The heartbeat is active again with free-taste checks only, at most once every 15 minutes after 2026-12-22 00:01 UTC.
It observes further rate limits and pauses on a valid carrier response or at 2026-12-28 00:00 UTC. No new payment is
authorized by the heartbeat. Pilot activation remains pending a separately authorized successful paid test.

## Fourth paid test, 2026-12-24 06:50:57 UTC: not settled; the failure looks regional

Craig wrote that their FMCSA source answers again (live runs at 13:03 and 17:31 UTC). The owner ran `pay_test.py --pay`: HTTP 503
`fulfilment_failed_before_settlement` after about a second, X-Request-Id `a6edacbd2df2e70b` (`nb-test-20261224T065055Z/`). At
06:57:04, after the authorization had expired, it was unused on two RPCs and the balance was 0.371674 USDC: nothing was paid.

Their free sample of the same lookup (`/free/taste/freight`, always USDOT 44110), no payment involved:

| UTC | Cloudflare location | Answer | Request ID |
| --- | --- | --- | --- |
| 06:51:44 | Amsterdam | 503 `taste_unavailable`, retry after 300 s | a6edadde6920d919 |
| 06:57:03 | Newark (from our US host) | 200, fresh Greyhound record | a6edb5a6ea643b08 |
| 06:57:03 | Amsterdam | 200, from their cache of the Newark run | a6edb5add8b49afc |

All four paid tests (20, 21, 23 and 24 December) went through Amsterdam. That fits FMCSA refusing requests that leave Cloudflare in
Europe while US ones pass. It is a guess from one fresh US success, not proof: the source may also have come back between 06:51 and
06:57.

## Paid test passed, 2026-12-24 07:26 UTC; the pilot runs 24 December to 7 January

The owner paid through our US host (`pay_test.py --via attested --pay`, Cloudflare location Newark): HTTP 200, order `ord_c8d28a3cd4e22e86`,
request ID `a6ede0d1b898443e` (`nb-test-20261224T072628Z/`). On Base: transaction
`0xacf6cfd9896a0e576306d7ace7381ed0abbd3bda8077bc8bb7cd3b23fe23f5a4`, block 74534080, 07:26:31 UTC, one transfer of 0.03 USDC from
0x6e94…6c9c to 0x403b…7055; the payer then held 0.341674.

The record against FMCSA SAFER (snapshot of 21 December): legal name, DBA, Dallas TX, 683 power units, 905 drivers, 340 vehicle and 751
driver inspections, out of service 6.8 % and 1.6 % — all equal.

So the four earlier failures went through Amsterdam and the one paid test through the US passed. That supports the regional
explanation, and it is still theirs to confirm.

Craig counts two weeks from the day the test passes: 2026-12-24 00:00 to 2027-01-07 00:00 UTC. Moved from 4 January in the gateway
(`kit-window-20261224/`), on the freight page and in `carrier-status.json`, now `verified`. The comment in the hub's
`external_services.py` still says 4 January; the hub acts on no date there, so it can wait for the next hub release.

Live since 07:30 UTC on factory-vps: gateway `okx-a2mcp:nb-window-20261224` (previous container kept as
`okx-a2mcp-security-prev-1798097381395135332`; the tool lists of all doors unchanged), seven page files (previous ones in
`/root/nb-window-20261224/before-pages`), the page generator's `carrier.py` (previous in `/root/mm-guide-prices-prev-20261224-073023`).
From outside: `check_carrier` names 2027-01-07, the five language pages show the new dates and the verified state.

## Amsterdam works too, 2026-12-24 17:57 UTC

Craig confirmed the cause the same day: his Worker ran in the Cloudflare city nearest the caller, so calls through Amsterdam reached
FMCSA from Europe, and FMCSA refuses those. He pinned the Worker to the US and asked for one more paid test through Amsterdam.

The owner paid from the Mac, without `--via`: HTTP 200, order `ord_b5a24b329b227ded`, request ID `a6f17cc4ce0303d0`, `CF-RAY` in AMS,
`Cf-Placement: remote-IAD` (`nb-test-20261224T175714Z/`). The record was fetched at 17:57:16 UTC and equals the morning's in every
other field. On Base: transaction `0xbbe8ac6d03f34be009bfbb4278a1baf3e723792aa72e14fced3ac3cf6541d670`, block 74723307, 17:57:17 UTC,
one transfer of 0.03 USDC from 0x6e94…6c9c to 0x403b…7055; the payer then held 0.311674.

He confirmed the count: 24 December to 7 January, every settled call on `carrier-authority-check-03` except our test wallet.

The freight page said a request from Europe may get an error. The owner had it removed the same evening («Убирай»): the five language
pages and the page generator's `carrier.py` now say that paid delivery was verified on 24 December with requests from the US and from
Europe. The built pages differ from the live ones in that sentence only. Previous pages on factory-vps:
`/root/nb-europe-20261224/before-pages`.
