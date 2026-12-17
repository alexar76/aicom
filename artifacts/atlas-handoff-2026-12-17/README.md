# ATLAS production handoffs on 17 December 2026

The earlier stop-first restart at 05:57:49 UTC took 54.24 seconds to
deliver a usable map. The outside probe recorded five HTTP 502 responses
and rejected 28 HTTP 200 responses because the service was still starting.

The [rolling procedure](../../atlas/docs/ROLLING-DEPLOY.md) keeps the old
listener serving while the new one polls the fleet. After the first poll,
the deployer compares the map inventory and checks GNSS and USDM. It
requires a unique standby marker over TLS before retiring each source.
One transfer moves traffic to a temporary port, the other returns it to
9330. Only the volume owner can activate delivery, sampling and the ledgers.

The first run removed the observed 502s. The main event loop paused during
promotion on both hops. Fresh connections took up to 3,808.7 ms and
persistent clients reached their two-second timeout twice. ATLAS reloaded
147,568,674 bytes of USGS history synchronously after taking the lock.
The file still matched the pre-deploy backup byte for byte. The second
build checks the version of the file actually read during startup and
reuses the decoded data when unchanged. A same-size replacement during
parsing is covered by a regression test.

The second run no longer saw either two-second timeout. One idle client
connection closed at the nginx reload. For the final restart nginx selected
the upstream on each request. We installed that configuration with one
reload before measuring the restart. The only difference between the
production site and the template was a host-specific SEO include, retained
in the rollout. A rehearsal with the selector in the host /run failed the
routing check and left the primary running. The driver now checks the
device and inode of /run/nginx-pq against /run inside the nginx container.
The final run reused the same two verified containers, including the same
primary ID, without reloading nginx or deleting either container.

## Measurements

[Aggregates and verification results](measurements.json) use UTC. Each rollout
starts when the switch driver records its start and ends with the final
verification, inclusive of the final second. The transfer windows
cover route selection and activation, with one second before and two seconds after the
recorded bounds to accommodate whole-second timestamps. These are subsets
of the full rollout. Baseline samples precede the start and may overlap
backup and staging. The final baseline also contains the aborted rehearsal. All counts use request start time.

The first two series use public HTTPS GET /health, with a new TLS connection
or a reused HTTP/1.1 connection respectively. The other series use the
[host probe](../../scripts/ops/probe_atlas_handoff.py) with curl through
local nginx using the production hostname, certificate and a one-second
deadline. The probe checks freshness, 1,162 stations and, on snapshots, 71
layers. All probes use a single attempt. Durations include client overhead.
The two Python timeouts apply to socket operations. A curl process error
is counted as a failure even if nginx subsequently logged success.
Local 503 responses to the deployer's direct /ready checks during warmup
are expected. The probes cover map reads and health. Writes can wait for exclusive ownership and existing streams may
reconnect.

| Observation | First rollout | History fix | Final restart |
| --- | ---: | ---: | ---: |
| Public fresh connections | 69/69 | 67/67 | 55/55 |
| Public persistent connections | 120/123 | 121/122 | 106/106 |
| Local TLS health | 219/230 | 255/256 | 210/213 |
| Local TLS map | 32/34 | 32/32 | 29/29 |
| Slowest successful public request | 3,809 ms | 1,706 ms | 2,904 ms |

During the final restart from 07:11:57 through 07:13:45 UTC the two
instances warmed for 51.935 and 51.833 seconds while their predecessors
served traffic. Routing to the prepared listener and verifying it took
89 and 104 ms. Draining and activating the writer took another 1.928 and
1.912 seconds. The two cutover windows returned 25/25 and 22/22 valid
results, with a combined maximum of 969.7 ms. The standby response
header was present on 13 local successes and three public successes.

The three failed curl probes started at 07:12:17, 07:12:27 and 07:12:33
UTC while the incumbent still served requests. Two HTTP 499 entries
appear for local health probes in the access log. The client results
count all three. No HTTP 502 or nginx upstream error was observed for
ATLAS during this restart. This is not a one-second latency guarantee.
A burst of requests to missing paths also occurred during the first
warmup. The logs do not establish the cause of the three missed deadlines.

Both image rollouts retained their previous images and verified rollback
copies without Compose labels. The final restart reused the second image
and its rollback plan. Verification included four SQLite databases,
credit account identity, radar history, the source tree, installed package,
Compose settings and the public signed manifests. Poll counters reset on
restart. Each post-check compares two samples of the new process.
The zero Docker restart count refers to automatic restarts. The measured
restart was initiated explicitly.
