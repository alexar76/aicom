# Hub 3.23.3 on all six hubs: a request that ends holding a PostgreSQL connection gives it back · 21 December 2026 UTC

Owner, 21 December: «Разобраться, почему лежит хаб attested — да», «предотвращаем», then «выкатывай на все и проверяй».

## What happened

hub.attestedmemory.net stopped answering from 21:18 UTC on 20 December. Its container was up, but every request waited
30 s for a database connection and failed (`psycopg_pool.PoolTimeout`), so the health check (3 s) failed 1,376 times in a
row and the x402 stale-claim, A2A and verified-settlement sweeps failed too. PostgreSQL itself was fine: 8 idle hub
connections, no transaction open, 100 allowed. The hub's own pool (8 slots) was empty.

It started three minutes after a scanner from Google Cloud addresses (35.217.x.x) read `/openapi.json` and walked about
350 of the hub's routes (21:11–21:14 UTC). The hub keeps a checked-out connection per request or task (a `ContextVar`
session, `db_backend.py`). A request that wrote and finished without commit or rollback took its slot with it forever.
Rare routes hit in one burst used up all eight. Restarted at 04:1x UTC on 21 December (`docker restart`, no recreate);
health 200 again.

## The change (main 5f184673c, hub 3.23.3)

`aimarket_hub/db_backend.py`: each checked-out session carries a `weakref.finalize`. When the session object is garbage
(its request or task is over), the connection is queued; the next checkout rolls it back, returns it to the pool and
logs `PostgreSQL connection checked out by <file:line function> was never released`. A released session detaches its
finalizer, so nothing is returned twice; the callback only queues (it runs inside the garbage collector, maybe in a
thread holding the pool's lock). Three tests in `tests/test_postgres_pool_scoping.py`, shown to exhaust the fake pool
without the reclaim; full hub suite 4,565 passed.

The warning names the code that skips its commit. Fixing those call sites is the follow-up once the log shows them.

## How each hub got it

Kit `/root/hub-poolleak-20261221` on each host: `build.sh`, `roll_hub.sh`, `roll_apex.sh`, `rollout_container.py` from
the 19 December kit (backup names `pre-poolleak`, base tag `poolleak-base-20261221`). The image is the running one plus
two files (`Dockerfile`, `expect-321.txt` / `expect-322.txt` here): `db_backend.py` (`102eecfc…` → `e3a9a068…`, the same
running file on all six) and `__init__.py` (3.23.1 `b10e0a10…` or, on the apex, 3.23.2 `e689429f…` → 3.23.3
`baac4ffc…`). Everything else on each hub stayed as it was, so "3.23.3" on the five non-apex hubs means 3.23.1 plus
this fix, as 3.23.1 there already meant (see the 19 December record).

`smoke.py` passed on every new image and venv and failed on every old one ("pool exhausted"). It must run with
`PYTHONPATH=/app` in the images: run as a file, Python takes `aimarket_hub` from the image's older site-packages copy,
while the hub itself runs from `/app` (`python -m aimarket_hub serve`, workdir `/app`).

| Hub | Switched (UTC) | Database | Rollback container / backup |
|---|---|---|---|
| hub.attestedmemory.net | 05:46 | PostgreSQL | `attested-memory-hub-hub-1-security-prev-1797831961840621312`, `/root/hub-backups/attested-memory-hub-hub-1-pre-poolleak-20261221T054600Z.dump` |
| hunt.modelmarket.dev | 05:47 | PostgreSQL | `signal-hunt-hub-1-security-prev-1797832043565323087`, `…signal-hunt-hub-1-pre-poolleak-20261221T054722Z.dump` |
| hub.modelmarket.dev | 05:47 | SQLite | `modelmarket-hub-security-prev-1797832053197953646`, `…modelmarket-hub-pre-poolleak-20261221T054732Z.db` |
| uni.modelmarket.dev | 05:48 | SQLite | `modelmarket-hub-uni-security-prev-1797832117330958919`, `…modelmarket-hub-uni-pre-poolleak-20261221T054834Z.db` |
| modelmarket.dev | 05:49:3x, right after a payout run; only `themis` borrowed the netns | SQLite | `modelmarket-hub-security-prev-1797832177008552538`, `…modelmarket-hub-pre-poolleak-20261221T054935Z.db` |
| independentai.network/hub | 05:51 | PostgreSQL | `bash indep_poolleak.sh rollback` (drop-in `zzzzzzzzzzzzz-hub-poolleak-20261221.conf`; back to venv `hub-fairorder-20261219`) |

The SQLite hubs do not use the PostgreSQL pool for their main database; they got the same files so all six run one code.

## Checks after the roll

- From outside, all six answer health `ok` 3.23.3 (hunt checked on 127.0.0.1:9084); attested, hunt and Independent
  report `postgresql`.
- No traceback, `PoolTimeout` or 500 in the hubs' logs in the minutes after.
- The publisher payout run after the apex roll: `Result=success` (05:50:40 UTC).
- The alerter's `hub_up@attested` and its two related checks left the failing list; only host disks remain.
- **A miss:** the apex roll answered 502 for about six seconds (05:49:40–05:49:46 UTC) to everything behind it, PingBlip's
  feed calls (`POST /ai-market/v2/invoke`, "node") included — the owner saw "hub 502" in the game. nginx has no 503 page
  for a hub restart, unlike HISTOR's.

## Note for the next hub roll

Another session committed hub 3.24.0 (ARD 1.0, main `f0a120e1a`) after 3.23.3. The six hubs now run `db_backend.py`
`e3a9a068…` and `__init__.py` `baac4ffc…`; a 3.24.0 roll must take those as the files it replaces.
