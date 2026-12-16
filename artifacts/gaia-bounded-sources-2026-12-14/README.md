# GAIA source waits on 14 December 2026

## Production measurements

The GAIA call journal covers two 15-minute intervals in UTC. The first ends at
20:36:55 when deployment began. The second begins at 20:42:02 when traffic
returned to the primary port. Both use server-side latency in milliseconds.
The journal records the result inside the response as well as the HTTP status.

| Cohort | Calls | Failed | At least 5 s | p95 ms | Max ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Reads before | 932 | 103 (11.1%) | 32 | 4,010 | 20,136 |
| Reads after | 998 | 88 (8.8%) | 14 | 1,831 | 12,758 |
| Shared devices before | 871 | 84 (9.6%) | 32 | 4,094 | 20,136 |
| Shared devices after | 928 | 59 (6.4%) | 3 | 1,666 | 12,758 |
| Successful reads before | 829 | 0 (0.0%) | 22 | 2,842 | 20,026 |
| Successful reads after | 910 | 0 (0.0%) | 3 | 1,538 | 12,758 |

Reads include HTTP 200 calls on named devices with a capability ending in
`.read@v1`, excluding ws-01, ws-02, aq-01 and em-01. Shared devices restrict
the sample to names present in both periods. Counts reflect the actual mix
of requests. The two intervals are observational and their workloads differ.
Successful reads show the effect without counting quicker failures as successes.
The [measurements](measurements.json) include HTTP counts across all operations,
failure categories, probe results and image digests. The p95 is the nearest
rank over rounded milliseconds. The device rows below give successes over
attempts followed by maximum latency in ms, including failed attempts.

| Device | Before | After |
| --- | ---: | ---: |
| argo-01 | 3/3 · 320 | 3/3 · 12,758 |
| aurn-01 | 0/1 · 12,118 | 0/1 · 2,107 |
| autobahn-road-warnings-01 | 3/3 · 5,707 | 3/3 · 1,538 |
| epa-uv-01 | 3/3 · 5,685 | 2/2 · 5,679 |
| safecast-adelaide | 3/3 · 20,026 | 3/3 · 177 |
| safecast-melbourne | 3/3 · 19,903 | 3/3 · 121 |
| sta-01 | 0/1 · 20,136 | 0/1 · 2,139 |
| toronto-road-restrictions-01 | 3/6 · 5,529 | 6/6 · 974 |
| usdm-01 | 3/3 · 8,363 | 2/2 · 82 |
| usgs-river-01 | 1/1 · 4,409 | 1/1 · 49 |
| usgs-river-colorado | — | 0/2 · 5,128 |
| usgs-river-kansas | — | 0/2 · 5,118 |
| usgs-river-mississippi-br | — | 0/2 · 6,001 |
| usgs-river-mississippi-stpaul | — | 0/2 · 6,002 |
| usgs-river-missouri | — | 0/1 · 5,099 |
| usgs-river-sacramento | — | 0/2 · 6,001 |
| usgs-river-willamette | — | 0/2 · 5,113 |
| usgs-wq-01 | 3/3 · 531 | 3/3 · 837 |

## First rollout

Commit `50102d591` shares a six-second network budget across the common HTTP
read path. The connect timeout is two seconds per attempt. Device-specific
transports, decoding, signing and background refresh can take longer. A limit
on outstanding workers includes late HTTP responses. Late network workers
cannot sign, advance sequence numbers or write readings to history.
Independent requests for USGS water quality and Autobahn can run concurrently.

The gateway refreshes fixed feeds in the background. The Australian Safecast
archive refreshes after 30 minutes and expires at 60. Toronto refreshes after
four and expires at nine. The standard river station uses ten and fifteen
minutes. A cold snapshot reader waits up to three seconds. Toronto can encode
UTC as Z to keep the complete event list inside the response limit. The
gateway retries drought catalog loads on fleet polls after cooldown.

Compared 118 tracked files with main and checked 109 wheel entries. All 11
changed runtime files shipped. The deployed container `498f43b58bcc` passed
package validation, database quick check and schema comparison. The previous
image and volume remain available. Verified `04d085823bb4` without Compose
labels before removing the approved stopped `14edbfc9d4db`. The volume has
one active writer. ATLAS and GAIA manifest signatures passed verification.

Nginx logged 380 HTTP 200 invokes during deployment and no 502 or 504. The
two switch windows covered three seconds before the first standby marker
through three seconds after the last one. All 70 primary probes passed
within 515 ms. Over the longer sampling interval, two of 367 fresh external
health probes timed out outside these windows. Two additional responses
exceeded one second. The local nginx probes passed 1,090 GETs and 45 free
place lookups. On the new primary, all 120 external curl probes with a strict
one-second timeout passed.

Across the two reloads, a separate client that reused an idle socket lost
two of 122 requests and two of 240 respectively. The HTTPX pool with retries
disabled passed 240 of 240 on the second reload. A persistent connection
can still close when nginx drains old workers.

## Follow-up image

Argo took 11.5 s on the bridge and 12.8 s on the new primary. Decompressing
and parsing its global index continued after the network fetch. Seven additional
USGS river gauges accounted for 13 failed reads, ten connection timeouts and
three exhausted budgets. The seven other connection timeouts were five AURN
requests, SensorThings and snow-teton. The larger total of 88 failed reads
also includes missing and stale data. Failure categories in the JSON are
first-match text classifications of the recorded reason.

The follow-up image below was tested separately from production traffic.
Commit `931e43f03` moves index parsing into a shared refresh, preserves
the stale flag and prevents standby cache writes before volume activation.
The configured gauges share a single NWIS response. Site IDs delimit readings,
missing values are rejected and each station signs with its own key.

All 1,198 tests passed with local loopback enabled. The follow-up image
matched the three runtime differences and the registry of 1,155 devices
and 79 capabilities. In an isolated test on the production host, the startup
helper loaded the Argo index and eight gauges in 14.6 seconds. Reading 4,415
active floats took 61.1 ms and reading a gauge took at most 0.4 ms. All nine
signatures verified with temporary keys. This test used no production volume.
The initial isolated app check failed because its signing path did not point
to a private regular file. It passed with an explicit temporary signing path.
