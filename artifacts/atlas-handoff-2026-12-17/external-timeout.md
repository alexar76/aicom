# ATLAS external health timeouts on 17 December 2026

At 07:31:32 UTC an outside request reached TLS but timed out after one
second. The historical Nginx log shows a public 200 for /health in that
second and the application logged completion of a nearby map snapshot.
The old probes lacked request IDs, so the historical request and the 200
could not be matched reliably.

The production site now reuses HTTP/1.1 connections to the selected ATLAS
listener for /health. Its timing log records status, request duration,
upstream timings and a validated probe ID. It omits client addresses, query
strings and credentials. Nginx reload and a tagged live probe succeeded.
See the [NGINX upstream keep-alive documentation](https://nginx.org/en/docs/http/ngx_http_upstream_module.html#keepalive).

The tagged probes confirmed distinct failure modes. Some clients closed the
connection before ATLAS sent headers, even though Nginx connected to it
within 0–12 ms. Other public probes did not establish TCP. One timed out
after 802 ms of TCP and TLS, while Nginx recorded the completed 200 in
3 ms. One origin-side pause was observed from both public probes and both
host health routes around 09:22:08 UTC.

A 65-second nonblocking profile found the event loop spending time on
cluster freshness, GNSS polygon construction and summary counters. It did
not sample the historical timeout. The GNSS summary now counts cell
states without creating geometry. Layer counters skip redundant cluster
normalization. A local fixture with 2,498 GNSS points and 8,100 D-RAP cells
returned identical counters and reduced median time from 26.7 to 9.3 ms.
The actual ASGI snapshot handler on a captured payload took a median
2.24 ms without compression on the local test environment. That check
uses the installed FastAPI route rather than a standalone encoder.

## Production and the staged release

The stopped container `cecc4be904c3` was replaced by verified copy
`1bfa6e68c5d1` without Compose labels. Its image and volume were retained.
The GNSS release at 09:31 and its retry at 09:33 stopped before switching
traffic when available memory dipped below 220,000 KiB.

A subsequent build loads the USGS station history when first requested.
The standby needs neither that 141 MiB file nor its decoded history to
prepare the map. Targeted coverage includes concurrent first access and
reading the latest version after the writer changes. An isolated standby
on factory-vps prepared the 1,162-station, 71-layer map in 49.503 seconds
with a minimum of 729,124 KiB of available host memory. It used the real
fleet and a separate data directory. It mounted only a backup of the
USGS history for reading and was stopped after verification.

The tested image and both application commits are staged. Production
still runs `ff642deb2ac4`. Replacing the unused Compose candidate
`3fc1286f57dd` requires its own approval.

## One-second checks

Each probe used one curl attempt with a one-second total deadline. External
probes ran from the desktop and attested. Local probes reached both the
backend directly and Nginx with the public hostname. Counts below cover
the complete correlated test batches, including brief changes in load.

| Route | First correlated batch | Follow-up batch | Follow-up p95 |
| --- | ---: | ---: | ---: |
| Public desktop /health | 293/300 | 74/79 | 541 ms |
| Public attested /health | 228/233 | 81/81 | 330 ms |
| Local Nginx /health | 526/529 | 140/141 | 222 ms |
| Direct /health | 528/529 | 141/141 | 6 ms |
| Local Nginx map | 57/60 | 15/16 | 980 ms |

No 502 was observed in either batch. The follow-up desktop batch had five
timeouts. Three waited on upstream headers, one matched a completed server
response, and one did not complete TCP. The independent attested batch
passed every follow-up probe. The public signed manifests remained valid,
and the incumbent completed another poll without errors.

[Timing aggregates and failure correlation](external-timeout.json)
