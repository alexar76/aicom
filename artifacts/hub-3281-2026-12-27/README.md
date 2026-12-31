# Hub 3.28.1 on seven hubs · 27 December 2026 UTC

Owner: «выкатывай на прод». The release is everything in main's hub package since 3.28.0 as rolled this morning
(`c9b8162e9`), five files of main `227f8b6d7`:

| File | What changes |
|---|---|
| `observed_sellers.py`, `hub_routes/catalog.py` | a delivery-floor search leaves out every route of a seller without its own agreement to outside records (`seller_not_agreed`); the vet402 reader neither reads nor keeps records for them |
| `hub_routes/federation.py` | admin-only `POST`/`DELETE /ai-market/v2/federation/observed-sellers/delivery-record`; re-posting a listing keeps the agreement as it was |
| `database.py` | `set_observed_seller_consent`, `delete_observed_delivery_records_for` |
| `__init__.py` | version 3.28.1 |

Why: YuTao (Insight, PriorSeal) declined on 27 December that vet402's counts or dates stand next to his routes, while
staying listed. Being listed is no longer taken as that agreement. Nobody has it on any hub, so nothing appears next to
anyone's routes. `AIMARKET_OBSERVED_DELIVERY_FLOOR` stays off everywhere. No setting, no migration, no plugin file.
Release note: `aimarket-hub/docs/release-3.28.1.md`.

## How

The 3.28.0 kit without the plugin. `sync_tree.sh` (BASE `c9b8162e9`) writes `expect.txt`; before each build the running
files must be 3.28.0's, after it main's. `smoke.py` runs offline in the image: two listed sellers with the same fresh
vet402 record, one agreed; a 30-day floor keeps the agreed seller's route with its record and leaves the other out (also
with the include flags), the reader reads only the agreed one, withdrawal takes the route out and deletes its record. It
fails on 3.28.0 (version and missing names), checked on every image and on Independent's old venv.

Before the roll: open alerts were the long-standing disk warnings only (factory, competing-lab, attested, pingblip).

## Rollout

| Hub | Switched (UTC) | Rollback |
| --- | --- | --- |
| MOMUS's copy (admin-vps), after a rehearsal on a copy of its data with 3.28.1 and back to 3.28.0 | 09:27:46 | `ecosystem-aimarket-hub-1-security-prev-1798363661540476515` |
| hub.modelmarket.dev (competing-lab) | 09:28:07 | `modelmarket-hub-security-prev-1798363679506907534` |
| hunt.modelmarket.dev | 09:28:24 | `signal-hunt-hub-1-security-prev-1798363695030812528` |
| uni.modelmarket.dev | 09:28:53 | `modelmarket-hub-uni-security-prev-1798363724466562890` |
| hub.attestedmemory.net | 09:29:06 | `attested-memory-hub-hub-1-security-prev-1798363736106900286` |
| independentai.network/hub | 09:29:13 | `bash /root/hub-3281-20261227/indep.sh rollback` (venv `hub-3280-20261227`) |
| modelmarket.dev, right after the 09:29:28 payout run, only THEMIS in its namespace | 09:29:40 | `modelmarket-hub-security-prev-1798363769907703962` (factory-vps) |

Database copies: `/root/hub-backups/*-pre-3281-20261227T09*`; Independent's roll makes none. Host copy of the kit:
`/root/hub-3281-20261227`. The first copy of the kit carried macOS `._*` files (tar from the Mac); they were deleted on
every host before any build, and the kit's files were compared by hash with the Mac's on all five hosts.

## After

- Files equal main in all seven (5 of 5); health `ok` 3.28.1; restarts 0, no tracebacks in the first minutes.
- `snapshot.py` before and after (`before.txt`, `after.txt`) differs only in the version on all six public hubs.
- Payout run 09:30:30 finished successfully; THEMIS healthy in the new namespace.
- The new endpoints answer 401 without the admin token. The public listing shows `consent.delivery_record`
  `{"recorded": false}` for all four sellers on modelmarket.dev. A search with `delivery_max_age_days` still says the
  floor is off, and unfiltered results are unchanged.
- `live_check.mjs` on a real free call: 16 of 16 on modelmarket.dev, hub.modelmarket.dev, hunt.modelmarket.dev,
  hub.attestedmemory.net and independentai.network/hub, with `EXPECT_DEFAULT=3`: these hubs set
  `AIMARKET_RECEIPT_BINDING_VERSION=3`, so without it the first row fails by design.
- **Not checked on a delivered answer:** uni.modelmarket.dev (no free capability there) and MOMUS's copy.
