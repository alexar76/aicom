# GAIA read latency during production handoff, 14 December 2026

The [earlier rollout](../gaia-handoff-2026-12-14/README.md) avoided 502s
but an external health request took 5,989 ms. Connections queued on the
standby socket until the incumbent released the data directory. Nearly
simultaneous completion of five staggered probes and the startup timestamps
show the queue. Only about 0.56 s elapsed from lock acquisition to server
startup. Waiting for the incumbent included process shutdown.

[The new procedure](../../gaia/docs/ROLLING-DEPLOY.md) starts serving
reads during that wait and gates mutable state on exclusive ownership.
The gateway validates calls and signs responses as usual. A per-process
response marker confirms the nginx route before the incumbent stops.
The marker disappears after state initialization. Commands, ingestion
and operator routes can still wait. A crash before ownership can lose
buffered call-log entries. There is no automatic replay of requests.

## Production results

Main commit `5d730f5fd` ran on both replacement instances. The two
transfers completed at 19:12:42 and 19:15:03 UTC. The main measurement
series covers the interval between the first and last marked local GET
in each transfer, extended by three seconds at each end. Public start
times have one-second resolution. Times include connecting and TLS.
The [measurements](measurements.json) contain per-series results.

| Probe | First transfer | Second transfer | Slowest response |
| --- | ---: | ---: | ---: |
| Local nginx GET /health | 25/25 | 21/21 | 231 ms |
| Local nginx POST, Berlin place lookup | 5/5 | 4/4 | 565.3 ms |
| Public GET /health on alternating aliases | 9/9 | 8/8 | 736 ms |

All 72 returned HTTP 200 within one second. The directory transfers
including drain took 3.533 s and 2.254 s. Twelve marked local health
responses took at most 88.7 ms. The journal confirms all nine Berlin
lookups finished before the respective volume acquisitions. The [local
probe](../../scripts/ops/probe_gaia_handoff.py) checks the GeoNames ID
and zero price with a one-second curl deadline.

### Full observation period

The broader series includes startup, warmup and the settled service.
The health checks below cover different paths and overlap in time.

* Local nginx returned 1,000 of 1,001 health checks and all 41 lookups.
  A curl failure after 1,018 ms at 19:10:02 UTC preceded the first
  replacement start at 19:10:23 UTC.
* External Python clients with a one-second socket timeout got 342/343
  responses. One timed out during warmup at 19:10:54 UTC. One 200 took
  1,037 ms overall before warmup. The socket limit applies per operation.
* A supplementary external curl series used a one-second total deadline.
  It passed 119/120 including 7/7 around the second transfer. On the
  timeout at 19:13:55 UTC, establishing TLS consumed 891 ms including
  TCP and DNS. A fresh post-rollout series passed 120/120, p95 598 ms
  and maximum 794 ms.
* A separate HTTP/1.1 test opened one connection per public alias and
  reused each 60 times after the first response. All 120 reused requests
  completed in less than 500 ms. Maxima were 260.9 ms on iot and 286.4 ms
  on gaia. The socket timeout in this timing test was two seconds.

Nginx recorded 350 HTTP 200 invokes between rollout start and return to
the permanent port, then 45 more through 19:15:41 UTC. No upstream
errors or 5xx were recorded. ATLAS reported 312 successful HTTP calls
during rollout and no transport errors. HTTP status alone does not
establish source availability. GAIA recorded 21 failed outcomes during
rollout and 20 in the preceding equal duration. The longest radiation
read took 19.993 s between the transfers. A radiation read in the prior
window took 20.037 s. The handoff does not bound remote sensor latency.

USDM returned HTTP 200 with a failed outcome at 19:16:08 UTC during
catalog cooldown, then at 19:22:02 UTC during refresh. ATLAS kept 47
points and showed the stale flag. The scheduled 19:27:46 UTC read
succeeded in 36 ms. Public checks confirmed 47 points and a cleared flag.

## Verification and rollback

* 1,187 GAIA tests and 11 driver tests passed against repository sources.
  A local simulated gateway served 32 GETs and 32 weather invokes within
  500 ms each under a 6.4 s lock hold, then persisted 32 call rows. In
  the isolated image rehearsal 12 concurrent checks finished with the
  incumbent still holding the lock for another six seconds.
* Compared 118 tracked runtime files and 109 wheel entries with main.
  The four runtime changes were main, app, capabilities and actuation.
  Package versions stayed fixed. Both public aliases retained the signed
  contract and identity, 1,155 devices and 79 tools.
* Verified SQLite, stable schema, advancing log, 2,311 device files and
  one active writer. Nginx returned to the original site bytes and port
  9320. The bridge stopped outside Compose. Primary `14edbfc9d4db`
  had zero restarts. Replaced only the approved stopped `cf4f4a30e63e`
  with verified detached rollback `837df2f78c49`. Retained the original
  image, snapshot and volume. Never start the copy alongside the primary.
