# GAIA production handoff on 14 December 2026

All times are UTC. The [machine-readable verification](verification.json) covers the release from main at `58037dfbb`. See the [operator guide](../../gaia/docs/ROLLING-DEPLOY.md) for staging, drain and recovery.

## Why the previous switch returned 502

The [previous rollout](../gaia-air-2026-12-14/rollout.json) stopped the sole backend at 16:45:11. The replacement did not report readiness until 16:47:23. nginx continued routing calls to the same loopback port. Its GAIA error log for that window contains 54 connection resets, one refused connection and one prematurely closed response. Those 56 upstream failures match the 56 invoke responses with status 502.

## What ran in production

GAIA validated its fleet and signing identities alongside the incumbent. A local directory lock deferred the controller, database, sampler and HTTP processing until the incumbent exited. For the first transfer a helper inside the old container held the lock for that legacy process. A temporary bridge served traffic on loopback while the permanent instance prepared. Both used the same tested image. The standby queued connections during the drain. The operator did not replay any POST.

| Transfer | Fleet preparation, s | nginx reload and routing probe, s | Drain and activation, s | Queued TLS health |
|---|---:|---:|---:|---:|
| Original to temporary bridge | 131.701 | 0.661 | 6.159 | 200 |
| Bridge to permanent backend | 135.794 | 0.633 | 1.289 | 200 |

From 18:21:59 until 18:26:35 the edge recorded 270 invoke responses, including 267 HTTP 200 and three HTTP 402. Both nginx and the container logs recorded zero 5xx. GAIA's call journal shows the three 402 responses were anonymous weather requests requiring payment. The previous hour contained 12 such responses. ATLAS independently recorded 265 successful HTTP calls to GAIA in the switch window and no poll errors. HTTP transport results alone do not describe individual source availability.

The external monitor alternated the two public hostnames roughly every second from 18:21:31 to 18:27:05. All 333 health requests succeeded, including 275 during the handoff. Median latency was 457 ms, p95 was 698 ms and the slowest check took 5,989 ms. Clients with shorter deadlines can still time out while a long call drains. This measurement applies to public traffic through nginx. The local operator port and direct Docker addresses do not provide the same guarantee.

The first post-switch map check caught USDM warming. The public card and both subsequent map checks showed 47 points. Signatures, device count, tools and the database schema matched. The release retained the original image, volume and checked backup. The approved stopped original was replaced by the verified rollback copy without Compose labels. The bridge remains stopped with no restart policy or Compose labels. The nginx site matched its original bytes and port 19320 had no listener.

Local tests passed for 1,188 GAIA cases and seven rollout cases. The separate Linux rehearsal used temporary keys and storage. All 12 queued HTTP requests succeeded in that rehearsal. Dependency versions were unchanged and pip check passed.
