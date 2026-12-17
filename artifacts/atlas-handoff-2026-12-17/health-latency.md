# ATLAS health latency on 17 December 2026

The previous production restart recorded three one-second health timeouts
during warmup and a 2.904 s public response. A fresh baseline recorded four
public timeouts out of 55 before changing ATLAS. The direct host connection
returned 72/72 with a maximum of 900 ms. Nginx returned 72/72 with a maximum
of 988 ms. Three public failures reached TLS and then waited for the response.
The fourth failed to establish TCP.

ATLAS used to call the map snapshot builder from /health. A station cache
update could send the probe through station merging, source expiry checks
and layer counts. Health now uses the fleet status and the latest published
map counters. The age comes from the monotonic clock at request time.
The map and rollout driver still check fresh station and layer data.

On a local fixture with 1,162 stations and 895 attempted cache updates,
forcing a cache revision before each probe changed median handler cost from
6.58 ms to under 0.01 ms. This benchmark runs inside Python with no HTTP or
network. During the initial production rollout one later timeout occurred
on the direct, local TLS and public routes together. Host CPU pressure
rose to approximately 64% in the preceding 450 ms sampling interval.
The timestamps establish overlap. They do not identify which process caused
all of the prior timeouts. Another public request spent 934 ms connecting
and negotiating TLS before it ran out of time.

## Production checks

All four series used a single curl request with a one-second total deadline.
The local test sent direct HTTP to the selected listener and TLS through Nginx,
using the production hostname and certificate. It also checked the complete
map periodically. The public test used a new HTTPS connection from outside
the server. App and network timings are separate in the JSON summaries.
Only successful responses contribute to latency percentiles.

The initial rollout started with the previous image as the incumbent.
The control restart reused the new image on both ports, without building
images, copying databases or reloading Nginx during the test.
The cutoff for each run is the final second of the switch driver's record.
Checks after the final timestamp are separate. The cutover windows extend
one second before and two seconds after the recorded bounds. They are
subsets of the rollout totals.

| Probe | Initial rollout | Control restart | Control p95 |
| --- | ---: | ---: | ---: |
| direct /health | 238/242 | 240/240 | 8 ms |
| nginx /health | 235/242 | 240/240 | 238 ms |
| nginx /api/v1/snapshot | 27/29 | 28/28 | 772 ms |
| public /health | 130/143 | 136/137 | 579 ms |

The control restart ran from 07:29:50 to 07:31:40 UTC. No 502 appeared
in the request samples or the ATLAS upstream error log. The external
timeout at 07:31:32 UTC occurred after a 257 ms TCP and TLS setup.
It received no response headers before the one-second deadline. A local
TLS probe 119 ms earlier returned health in 41 ms. One additional
public timeout preceded the control restart and one followed it.
The local map and health series had no timeout during the control run.

The deployed image contains main commit `e7293c7fd`.
The four SQLite checks, signed manifests and subsequent polls passed.
The verified rollback copy has the previous image and volume configuration.
The host retains that copy and the stopped original pending removal approval.
