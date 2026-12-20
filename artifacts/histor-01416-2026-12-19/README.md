# HISTOR 0.14.16 live · 19 December 2026 UTC

The owner asked how to improve the gap between remote re-reads, then said: «Что можно улучшить: — да».

## Why

`/api/v1/stats` reported a mean remote gap of 15.1 hours against a six-hour cadence. Measured on production that day,
before the change, nothing was behind:

- The 30,946 readable endpoints on the normal cadence were read every 6.0 hours, and 90 % of them within 6.5 hours.
- The 2,500 frequent endpoints were read every 0.5 hours.
- Only 56 reads were overdue.

The mean was pulled up by 36,000 endpoints whose reads fail on purpose-built backoffs:

| Reason | Endpoints |
|---|---:|
| Want a login (HTTP 401) | 15,416 |
| Closed to HISTOR by robots.txt | 13,353 |
| Gone or broken (404, 410, 5xx, protocol, a name that no longer resolves such as `server.smithery.ai`) | the rest |

## What changed (main 60950884b)

- **Gap figures.** `remotePolling.lastGapMeanSeconds` and `lastGapMaxSeconds` are now measured over readable endpoints
  only. Two new fields:
  - `readable`: endpoints whose last read succeeded.
  - `failing`: `total`, and `byStatus` by the status of the last read.
- **Weekly re-reads after refusals.** An endpoint that refused three reads in a row with a login or robots.txt is asked
  once a week instead of every day (`HISTOR_REMOTE_REFUSED_INTERVAL_S`, default 604800). That saves about 29,000
  daily requests that could not succeed.
- **`dns` status.** A host name that does not resolve is recorded as `dns`, not as `blocked-address`.
- **Lint files.** The two lint-only files of 0.14.15 (`lineage.py`, `signed_revisions.py`) went in too, so the running
  package equals main.

## Rollout

| Part | Image | Switched (UTC) | Checks | Rollback |
|---|---|---|---|---|
| Main log `histor-histor-1` | `sha256:4b3afaeb…` (from `2f76be25…`) | 16:48 | health 0.14.16; a newer signed head (5,415,654 → 5,415,688) with a consistency proof; the new stats fields | `./histor.sh rollback` in `/root/histor-01416-20261219` |
| Log v2 `histor-log-v2-log-1` | `histor-log-v2:01416-20261219` `sha256:362c94c0…` (from `01414`) | 16:50 | health 0.14.16; checkpoint unchanged (58) | `./v2.sh rollback` |
| MOMUS | rebound to `sha256:4b3afaeb…` with `scripts/ops/histor-momus/rebind.sh` | 16:52 | the vendored WARDEN is unchanged | — |

Before each build, the seven running files equalled `live.sha`, which matches main except for the three files of
0.14.15. Each new image carries `new.sha`.

After the roll:
- `remotePolling` reads `readable` 33,445, a mean gap of 5.6 h, `failing` 36,717 (`http-401` 15,978,
  `robots-disallowed` 13,358, …), and 54 overdue.
- The container has had no restarts and no tracebacks, and no units have failed.
- The alerter shows only the four disk alerts of other hosts, as before.

`blocked-address` endpoints become `dns` as they are read again. The weekly interval applies at each endpoint's next
refusal.
