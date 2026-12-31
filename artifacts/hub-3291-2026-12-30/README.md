# Hub 3.29.1 on seven hubs · 30 December 2026 UTC

Owner: «Серверы: на хабах 3.29.0. - выкати» (30 December). Release note: `aimarket-hub/docs/release-3.29.1.md`. Code: main `28d6526ff`,
seven package files against 3.29.0 as rolled that day:

| File | What changes | On modelmarket.dev before |
|---|---|---|
| `observed_sellers.py` | vet402's record in a filtered search holds only the fields sellers were asked about (`aae1d7219`) | no |
| `__init__.py` | version 3.29.1 | no |
| `peer_routing.py`, `answer_dependence.py`, `hub_routes/invoke_parts/federated_delivery.py` | each visitor has their own trial at a neighbour hub; a neighbour's 429 stays a 429 (`8f9471adb`, another session) | yes, since 13:29 |
| `landing.py`, `onboarding_copy.py` | the JobCheck example, shown on modelmarket.dev only (`38a274782`, another session) | yes, since 13:22 |

No setting, no migration, no plugin file. The delivery filter (`AIMARKET_OBSERVED_DELIVERY_FLOOR`) stays off on all hubs.
Tests before the roll: delivery filter 70 passed and 1 skipped, observed sellers 78, federated calls 147, registry entry 2.
The whole hub suite was run after the roll, see below.

Before the roll every package file of all seven hubs was compared with main (277 to 244 files each): nothing unknown.
Open alerts: the known disk warnings. "An outside buyer can no longer buy" (12:53 to 20:23) was the UNI chain outage, not the hubs.

## Rollout

| Hub | Switched (UTC) | Rollback |
| --- | --- | --- |
| MOMUS's copy (admin-vps), after a rehearsal on a copy of its data with 3.29.1 and back to 3.29.0 | 20:52:53 | `ecosystem-aimarket-hub-1-security-prev-1798663971905386118` |
| hub.modelmarket.dev (competing-lab) | 20:52:54 | `modelmarket-hub-security-prev-1798663972461746610` |
| hunt.modelmarket.dev (competing-lab) | 20:53:19 | `signal-hunt-hub-1-security-prev-1798663997445248994` |
| independentai.network/hub | 20:53:19 | `bash /root/hub-3291-20261230/indep.sh rollback` (venv `hub-3290-20261230`) |
| hub.attestedmemory.net | 20:53:20 | `attested-memory-hub-hub-1-security-prev-1798663998140104497` |
| uni.modelmarket.dev (factory-vps) | 20:53:21 | `modelmarket-hub-uni-security-prev-1798663998864952264` |
| modelmarket.dev, right after the 20:53:57 payout run, only THEMIS in its namespace | 20:54:00 | `modelmarket-hub-security-prev-1798664039087033585` (factory-vps) |

Database copies: `/root/hub-backups/*-pre-3291-20261230T205*`; Independent's roll makes none. Host copy of the kit:
`/root/hub-3291-20261230`, equal to the Mac's by hash on all five hosts before the build.

## After

- The seven files equal main in all seven hubs. On modelmarket.dev every package file and both home page files equal main.
- `snapshot.py` before and after differs only in the version on all six public hubs.
- `live_check.mjs` with `EXPECT_DEFAULT=3` on a free call: 16 of 16 on the five public hubs that have one (not uni).
- `terms_check.mjs` on a real 402: 8 of 8 on modelmarket.dev (`platon.random@v1`) and on uni.modelmarket.dev (`geo.distance@v1`).
- A search with `delivery_max_age_days=30` says the filter is not applied and holds no `delivery_record` on any public hub.
- The JobCheck example and the Probity block are on modelmarket.dev. THEMIS is healthy; the payout run of 20:54:58 finished.
- Containers healthy, no restarts, no tracebacks.
- **Left out:** `external_services.py` and `static/llms.txt` differ from main on the five other public hubs, as before this roll:
  entries added for modelmarket.dev on 20 December. They were not part of 3.29.1.

## Checked later the same evening (owner: «Чего не проверял - проверь»)

- **The whole hub suite** on main `5a0a21dec`: 5,109 passed, 57 skipped, 0 failed (four parts at once, six minutes).
- **Trials at a neighbour hub, two made-up visitors per hub, nothing paid.** The id each neighbour should record was computed
  beforehand from the hub's address and the visitor. hub.modelmarket.dev and hunt.modelmarket.dev at Independent
  (`kova.network.status@v1`), hub.attestedmemory.net and Independent at modelmarket.dev (`math.factor@v1`): eight calls answered 200,
  and the neighbours' ledgers hold exactly those eight ids with one use each. uni.modelmarket.dev at its own satellite
  (`geo.distance@v1`): two calls answered 200; the satellite keeps no such ledger. MOMUS's copy knows only the oracle
  family, which takes no trials and answers 402.
- Four calls that failed at the neighbour (below) were not counted there: `used` is 0 for all four ids.
- **A paid call with test money** on uni.modelmarket.dev (`uni-journey`, started by hand): channel opened, call paid, debit on
  chain, refund on settling, all ok. The 402 check of modelmarket.dev (`payment_canary.py` on factory-vps, as at night): ok.
- **Still not checked:** a call paid with real USDC after the roll.

Found on the way, older than this roll: `independentai.echo@v1` answers 502 "invalid provider response signature" to everyone.
Its provider (`/opt/independentai/provider/provider.py`, 1 September) signs only the result; since `634b2fbac` (25 October) a hub
accepts only a signature bound to the capability, the product and the input. Fixed on 31 December: `independent/ops/echo-provider`.
