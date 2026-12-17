# GAIA station latency on 16 December 2026

Production runs `fa55adf14cd9` in `6bb9e475a212` on attested.
The release compared 118 tracked runtime files with main and included
all nine differences. The installed wheel matched all 109 expected files.
The registry retained 1,155 devices and 79 tools. All 1,202 GAIA tests
and 12 handoff tests passed.

## Production readings

The GAIA call journal covers 24 hours before 12:31:25 UTC and 15 minutes
starting at 12:36:55 UTC. Latency is measured inside GAIA in milliseconds.
The p95 uses nearest rank. Success requires an OK outcome inside HTTP 200.
The Hub’Eau cohort includes only river reads. Snow refers to the six SNODAS
sites. SNOTEL is tracked separately in [measurements.json](measurements.json).
The two windows have different request mixes. The second includes a single
pass through all 37 normal ATLAS station cards without forcing a refresh.

| Source | Before OK | p95 ms | Max ms | After OK | p95 ms | Max ms |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Hub’Eau river | 1493/1496 | 7333.3 | 18823.6 | 40/40 | 281.9 | 409.2 |
| EA Tide | 230/371 | 6007.1 | 6357.5 | 5/5 | 203.1 | 203.1 |
| SNODAS | 0/436 | 2164.0 | 5323.4 | 6/6 | 106.2 | 106.2 |
| AURN | 0/403 | 2176.5 | 2684.6 | 0/5 | 601.1 | 601.1 |
| SensorThings | 0/112 | 2310.0 | 2470.8 | 0/2 | 601.6 | 601.6 |

Hub’Eau fetches stage and discharge concurrently and accepts complete
single-observation HTTP 206 pages. EA Tide uses separate background slots.
Fixed feeds reuse the original fetch time and recheck observation quality
when signing. Client waits for a cold snapshot are capped at 600 ms plus
local processing. A failed refresh has a retry interval of 120 seconds.

The AURN and SensorThings endpoints still timed out during direct TCP
connection attempts on attested. A fast failure still means no measurement.
The official NSIDC endpoint refused connections from attested. The image
contains the [SNODAS archive](https://noaadata.apps.nsidc.org/NOAA/G02158/masked/2026/12_Dec/SNODAS_20261215.tar)
retrieved over HTTPS on 16 December. Its size exceeded the former 8 MB cap.
GAIA validates the archive and samples each coordinate from the shared grid.
The fallback expires at 00:00 UTC on 18 December. Without a fresh daily
grid, reads will fail until the upstream is reachable again.

## Transport and recovery

Nginx logged 435 invokes during handoff, all HTTP 200. All 1,135 local
TLS health checks and 59 free place lookups succeeded. All 395 external
health probes on new connections completed, including one at 1,010 ms.
In separate tests with a strict one-second total deadline, 239 of 240
requests succeeded around the switches. One timed out at 12:36:43 UTC
after 763 ms through TLS setup. All 120 subsequent probes succeeded with
a maximum of 886 ms. Reusing established connections without retries lost
two of 654 pooled requests and four of 655 raw client requests around
nginx reloads. These failures are absent from HTTP 5xx counts.

The ATLAS map and public discovery signatures passed two post-release
samples. The separate station-card test on ATLAS 0.5.2 saw eight socket
timeouts at six seconds, despite faster corresponding GAIA calls. The
edge logged 15 payment-required responses after handoff by 12:52 UTC.
Other slow calls included AOML drifters and DEA hotspots.

The original exited with code zero. Rollback copy `1276a2c1de63`
retains its image and settings without Compose labels. The service has one
writer and one Compose owner. All 2,311 device files matched and SQLite
quick checks passed. The journal advanced with no schema changes. The
private release kit contains a verified zstd snapshot. The new history
policy omits large hotspot arrays from in-memory history while retaining
the full signed response. Memory usage went from
336 MiB to 698 MiB during the first 15 minutes. Long-term memory stability
remains unverified.

All 58 installed Python distributions were checked against public OSV PyPI
and Vulnesis archives dated 16 December. No version matches or unresolved
comparisons were found. The check covers Python package versions only.

## ATLAS follow-up

The running ATLAS remained unchanged during this evaluation. Main commit
`b8e1677c8` caps ordinary fixed-station card waits at 400 ms, shows the
refresh state while waiting for the paced queue, and honors short GAIA
outages. The browser uses bounded follow-up reads while the card stays
open. Operator-forced reads keep the existing policy. There were 851
passing tests and eight skips, plus a separate test of the browser handler.
Production verification of that change requires a separate ATLAS rollout.
