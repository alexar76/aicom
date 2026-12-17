# ATLAS production update on 17 December 2026

The deployment used main `9b9603f2e` with the station card changes in
`b8e1677c8`. All 127 repository files found in the previous runtime were
compared. The five differences included the existing WARDEN description
in ecosystem_context.py and both copies of atlas.js. All 89 wheel entries
matched. The public JavaScript matched main byte for byte. All 63 focused
tests passed. The release version remains 0.5.2.

## Public station cards

Each pass used the same 37 station IDs in the same order, a persistent
HTTPS client, a six-second socket timeout and a one-second pause between
ordinary card requests. No forced refresh. Median and nearest-rank p95
include all attempts, including the time spent waiting on failures.

| Pass | HTTP 200 | Timeouts | Disconnects | Median ms | p95 ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Before | 28 | 9 | 0 | 3550.4 | 6274.5 |
| First pass | 36 | 0 | 1 | 529.5 | 834.0 |
| Warm pass | 37 | 0 | 0 | 529.4 | 840.9 |

The warm pass returned 32 cached observations and five pending cards.
All 37 were refreshing. A quick card response can precede a fresh
measurement. The first-pass disconnect affected EA Tide E70739.
The next request succeeded and the map later showed its reading.

A separate client imposed one second on each request including the wait
for a pooled connection. It started one card every 1.55 seconds and
followed the UI schedule of up to four additional reads when refreshing.
The first run timed out on four of 140 requests starting between
06:02:19.515 and 06:02:20.163 UTC during rollout verification. The timing
alone cannot establish a cause. On repeat, 156 of
156 requests returned HTTP 200 and
0 timed out. The final response still reported
refreshing for 23 cards.

## Availability and recovery

The original stopped with exit code 143. The first healthy snapshot was
ready in 54.24 seconds. External health sampling saw five HTTP 502s and
28 HTTP 200s before the body indicated readiness. The ATLAS poll counters
reset at restart. Two subsequent polls advanced without errors. Public
signatures, billing contract, station IDs and layer IDs were unchanged.

The old container `94eae9b63c30` was replaced after verification with
`bfe8ded47a78`, a stopped rollback copy without Compose labels. The
original image and volume were retained. All four SQLite databases passed
quick checks. The production container `c78e7c763b12` owns the volume,
has no restarts and is the only Compose instance.

The final station snapshot contained 33
readings for these 37 stations. See [measurements.json](measurements.json)
for the per-station state, upstream outcomes and timings. GAIA was
unchanged. Its fallback snow grid for December 15 expires at 00:00 UTC
on December 18 unless a newer grid is available.
