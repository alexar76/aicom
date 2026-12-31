# Slow DNS answers 502 on six hubs · 26 December 2026 UTC

Owner: «Выкатывай». The hub check of 26 December found two `POST /ai-market/v2/invoke` answered 500 on uni.modelmarket.dev
in 12 hours (one at 07:06 UTC, out of 1,026 invoke calls): a federated call's peer name did not resolve within the outbound
guard's deadline, and `DNSCheckTimeout` (a `TimeoutError`) was caught by neither invoke branch. Another session had already
committed the fix to main and Gitea, f34202a83 (two files: `federated_delivery.py`, `local_delivery.py`; test
`tests/test_invoke_slow_dns.py`). This kit rolls that commit. It is the only hub change in main since 3.26.9's sources
(41a8cde12), so nothing in main is left out; the version stays 3.26.9.

## How

The 3.26.9 kit with two files. `build.sh` lays them as one `COPY` layer on the image each container ran, after checking that
the running copies are 3.26.9's (`expect.txt`: before = f34202a83^, after = f34202a83). `smoke.py` runs offline: a local
listing whose provider name resolves slower than the deadline must answer 502 "Provider unreachable" with the buyer's hold
released and the balance whole, and `_fed_call_peer` must catch `DNSCheckTimeout` and `DNSCheckBusy`. On the code before the
fix the local call answers 500 and the federated check fails, so the smoke fails on every old image (checked on all six).
`indep.sh` copies Independent's running venv `hub-3269-20261225` to `hub-dns502-20261226`; its drop-in (30 z) sorts after 3.26.9's.

Tests on main: `test_invoke_slow_dns.py` with the federated, local-delivery, DNS and outbound suites, 223 passed.

## Rollout

| Hub | Switched (UTC) | Rollback |
| --- | --- | --- |
| hub.modelmarket.dev | 10:40 | `modelmarket-hub-security-prev-1798281637600286748` (hunt host) |
| hunt.modelmarket.dev | 10:41 | `signal-hunt-hub-1-security-prev-1798281700532189133` |
| uni.modelmarket.dev | 10:42 | `modelmarket-hub-uni-security-prev-1798281729678732866` |
| hub.attestedmemory.net | 10:42 | `attested-memory-hub-hub-1-security-prev-1798281758171798104` |
| independentai.network/hub | 10:43 | `bash indep.sh rollback` (venv `hub-3269-20261225`) |
| modelmarket.dev | 10:44, right after a payout run, only THEMIS in its namespace | `modelmarket-hub-security-prev-1798281848510902625` |

Database copies: `/root/hub-backups/*-pre-dns502-20261226T10*`; Independent's roll makes none. The first canary attempt
stopped before touching anything (`service_env.py` was missing from the kit; added, retried).

After, 10:45 UTC: both files equal main in all six; health ok 3.26.9 everywhere; manifest, `ard.json` and
`/.well-known/ai-market.json` 200 on the six public addresses, catalogue totals unchanged (352, 309, 93, 310, 352, 352);
`POST /invoke {}` still 422; restarts 0, no tracebacks; THEMIS healthy in the new namespace; payout run 10:46:18 success.
