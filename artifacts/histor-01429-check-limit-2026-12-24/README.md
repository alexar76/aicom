# HISTOR 0.14.29: 120 checks a minute, and a refusal that says what to do · 24 December 2026 UTC

Owner: «Да, выкатывай» (to "raise HISTOR's check limit from 30 to 120 requests a minute and roll it out").

## Why

On 24 December, 11:27–11:31 UTC, `KitScout-Collector/0.1` (a tool search for AI clients) asked `/api/v1/check` about 162
PyPI packages, 31 to 45 a minute. 116 were answered, 46 refused with `too many checks; slow down`: no time to return,
no mention of the daily file that holds all of it. nginx in front refused bursts with 503, which reads as an outage.

## What changed

- `histor/histor/config.py`: `HISTOR_CHECK_RATE_PER_MIN` 30 → 120 (production sets none, so it takes the default). nginx
  allows 2 a second, the same pace. A hub's address keeps ten times the limit; nginx still holds it to 120 a minute.
  Fresh scans stay at 20 an hour.
- `histor/histor/app.py`: a refused check answers 429 with `Retry-After` (seconds until there is room) and names
  <https://histor.modelmarket.dev/datasets/baseline/>. A refused hub call gets `Retry-After` too.
- nginx: 429 with the same advice instead of 503, burst 10 → 30. The 429 applies to the whole site, reading pages included.
  `nginx.sh` changes only these lines of the live file, which carries the log switch and the research links that
  `histor/deploy/nginx/histor.modelmarket.dev.conf` in main does not have.
- Docs in five languages, `.env.example`, `docker-compose.yml`, `CHANGELOG.md`.

The original instance (`histor-histor-1`) is not touched.

## Rollout

| UTC | Step |
|---|---|
| 24 December 20:01 | whole suite on SQLite and PostgreSQL 18: 2,407 passed, 9 skipped, 0 failed |
| 20:02 | image `histor-log-v2:01429-20261224` = `sha256:c32fc0cc…` built on the host; live files equalled `live.sha` first |
| 20:02 | `v2.sh switch` refused: the daily crawl (since 16:39) is running. Recent crawls ended between 01:44 and 02:40 |
| 20:03 | `nginx.sh apply`: test passed, reloaded; the previous file is `nginx.before` in the kit folder on the host |
| 20:03 | from outside: public pages 200; of 70 quick checks 29 answered, 39 refused by nginx with 429 and `Retry-After: 15`, 2 by the app, which still runs 0.14.28 with its limit of 30 |
| 25 December 01:54 | the crawl finished (8,000 attempted, 246 changes), nothing else running, no open alert about HISTOR, live files equalled `live.sha` |
| 01:55 | `v2.sh switch`: healthy 0.14.29 on `c32fc0cc…` in about ten seconds, checkpoint 463,365 kept |
| 01:58 | from outside, one address: 100 checks in 55 s, all 200; then 70 at 4 a second: 43 answered, 27 refused with 429, `Retry-After` and the file's address, some by the app (120 a minute), some by nginx. Seven public pages 200 |
| 02:00 | witness push passed: 8 cosignature lines at size 463,417 |
| 02:00 | MOMUS rebound from `2861566d…` to `c32fc0cc…`, read back |

Rebind command: `HISTOR_CONTAINER=histor-log-v2-log-1 HISTOR_SSH=histor-new MOMUS_SSH=admin-vps scripts/ops/histor-momus/rebind.sh`.
Without `HISTOR_CONTAINER` the script takes `histor-histor-1`, the frozen original, whose image is a different one.

The way back: `./v2.sh rollback` and the rebind; `./nginx.sh rollback` for the nginx part.
