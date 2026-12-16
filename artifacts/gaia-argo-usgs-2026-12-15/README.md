# GAIA production rollout on 15 December 2026

The GAIA primary on attested runs `931e43f03` as container `6920ea4a2d42`.
All 118 tracked runtime files were compared against main. The three
differences from the running image were the USGS river device, the
Argo directory and GAIA startup. The wheel matched 109 entries. The
registry retained 1,155 devices and 79 capabilities. All 110 focused tests
passed before the rollout. The earlier full run passed 1,198 tests.

## Production call journal

The UTC windows run from 09:10:36 to 09:25:36 and from 09:31:21 to 09:46:21.
Latency is measured in GAIA, rounded to milliseconds with nearest-rank p95.
Reads include named devices on capabilities ending in `.read@v1` returning
HTTP 200, excluding ws-01, ws-02, aq-01 and em-01. A failed result inside
HTTP 200 counts as a failure. Shared devices are those present in both
windows. The intervals contain different mixes of requests.

| Cohort | Calls | Failed | At least 5 s | p95 ms | Max ms |
| --- | ---: | ---: | ---: | ---: | ---: |
| Argo before | 3 | 0 | 0 | 161 | 161 |
| Argo after | 3 | 0 | 0 | 352 | 352 |
| USGS river before | 14 | 13 | 8 | 6,006 | 6,006 |
| USGS river after | 14 | 1 | 0 | 137 | 137 |
| Hub’Eau river before | 20 | 0 | 5 | 8,086 | 9,113 |
| Hub’Eau river after | 40 | 0 | 17 | 7,988 | 12,622 |
| All reads before | 968 | 83 | 24 | 2,251 | 11,563 |
| All reads after | 949 | 88 | 22 | 2,178 | 12,622 |
| Shared devices before | 871 | 79 | 24 | 2,826 | 11,563 |
| Shared devices after | 875 | 57 | 21 | 2,215 | 12,622 |
| Successful reads before | 885 | 0 | 9 | 1,784 | 11,563 |
| Successful reads after | 861 | 0 | 17 | 1,989 | 12,622 |

Explicit connection timeouts and exhausted request budgets fell from 23
to eight. The remaining eight involved five AURN reads, SensorThings,
snow-teton and ea-tide-e73839. Some devices report empty data even when
a request takes six seconds, so these counts only include explicit reasons.
Overall failures rose from 8.6% to 9.3% as empty results increased from 17
to 38. Restricting the sample to shared device names, failures fell from
9.1% to 6.5%. Among 22 readings taking at least five seconds after rollout,
17 were successful Hub’Eau readings. Four USACE reads and one EA tide read
failed. The largest delay was 12.622 seconds at hubeau-rhone-v352-01.

All three Argo reads succeeded in 285 to 352 ms. The directory was also
fast just before deployment. An earlier read in the preceding hour took
13.531 s. The post-deployment sample covers startup and does not establish
a bound for a full hourly refresh.

The device rows show successes over attempts and the maximum latency in ms.
The bridge column covers 09:28:45 to 09:31:21. A dash means no calls.
The [measurements](measurements.json) also record the individual USGS and
Argo outcomes and group failures by the first matching reason text.
The `other` latency series excludes Hub’Eau river. The `extras` series
excludes the primary USGS device. These diagnostic subsets have different
denominators from the all-reads series.

| Device | Before | Bridge | After |
| --- | ---: | ---: | ---: |
| argo-01 | 3/3 · 161 | — | 3/3 · 352 |
| usgs-river-01 | 1/1 · 40 | — | 1/1 · 51 |
| usgs-river-colorado | 0/1 · 5,112 | 1/1 · 36 | 1/1 · 137 |
| usgs-river-columbia | 0/1 · 5,095 | 1/1 · 34 | 1/1 · 39 |
| usgs-river-hudson | 0/1 · 3,093 | 1/1 · 63 | 1/1 · 35 |
| usgs-river-kansas | 0/1 · 5,105 | 1/1 · 76 | 1/1 · 106 |
| usgs-river-mississippi-br | 0/1 · 3,096 | 1/1 · 105 | 1/1 · 51 |
| usgs-river-mississippi-stpaul | 0/1 · 5,095 | 1/1 · 159 | 1/1 · 117 |
| usgs-river-missouri | 0/1 · 5,103 | 1/1 · 80 | 1/1 · 62 |
| usgs-river-ohio | 0/1 · 6,001 | 1/1 · 137 | 1/1 · 86 |
| usgs-river-potomac | 0/1 · 3,091 | 1/1 · 74 | 1/1 · 73 |
| usgs-river-rio-grande | 0/1 · 3,093 | 0/1 · 1 | 0/1 · 1 |
| usgs-river-sacramento | 0/1 · 6,001 | 1/1 · 112 | 1/1 · 36 |
| usgs-river-snake | 0/1 · 3,123 | 1/1 · 113 | 1/1 · 50 |
| usgs-river-willamette | 0/1 · 6,006 | 1/1 · 86 | 1/1 · 108 |

The isolated preflight used temporary keys on the production host.
The startup helper loaded the index and gauges in 9.958 s. The signed
directory contained 4,418 floats and took 66.2 ms to read after warming.
The 14 river devices represent 13 station codes because two use 01646500.
The direct USGS request for Rio Grande at El Paso (08364000) returned
HTTP 200 with no series for parameters 00060 and 00065. A separate
seven-day query failed to connect. No substitute reading was signed.

Hub’Eau fetches discharge and stage sequentially with its own HTTP client
in [live_p9.py](../../gaia/gaia/devices/live_p9.py). Direct checks for Paris
from the GAIA host returned HTTP 200 in 3.28 s and HTTP 206 in 1.50 s.
The peak Paris reading in the production journal took 12.598 s.
The hour before rollout also contained Hub’Eau readings up to 17.753 s.
The deployment did not change this client.

## Handoff and recovery

Nginx logged 479 HTTP 200 and three HTTP 402 responses to invokes during
rollout. No 502 or 504 occurred. ATLAS logged 386 HTTP 200 responses during
the transition. The first map check missed USDM. Two subsequent samples
included it and the poll counter advanced without errors. Public discovery,
Ed25519 and ML-DSA-65 checks passed for both GAIA names and ATLAS.

The first drain and volume activation took 34.654 s and the second 1.380 s.
While the original closed connections the standby served traffic.
All 1,199 local TLS health checks and 94 free place lookups succeeded.
The 412 public health probes on new connections passed within 818 ms.
After switching, all 120 external curl probes with a one-second deadline
passed within 688 ms. HTTPX with pooling and retries disabled passed 682
of 682. The raw socket reuse test lost four of 683 requests on idle
connections closed during nginx reloads.

The previous container `498f43b58bcc` exited cleanly. After checking
the image, files, volume, settings and traffic, the stopped original was
replaced with the verified rollback copy `f4f4ae91aa52` without Compose
labels. The old image remains available. The primary has one volume
writer, one Compose service and zero restarts. All 2,311 device files matched.
The SQLite schema was unchanged, quick checks passed and the call journal
advanced. The online SQLite backup was staged in memory. Its Zstandard
archive is 171,178,406 bytes. Its decompressed SHA-256 matched the checked
1,293,656,064-byte snapshot. Restore by decompressing `oracle.sqlite.zst`
in the release kit's backup directory to a separate private location and
verifying it against the release kit's `sqlite-backup.json` before use.

## Earlier rollback snapshots

On 15 December, ten approved GAIA rollback snapshots from 13 and 14 December
were compressed in place, saving 10.29 GiB. Free space on the root filesystem
measured 12.75 GiB after verification. Each snapshot passed SQLite
quick_check in read-only mode with an empty write-ahead log. Before removing
each uncompressed file, the script checked Docker mounts, open files,
file identity and byte equality against the decompressed stream. The
archive digests were reread after cleanup. The live volume, device keys,
images, logs, research data and non-GAIA backups were untouched.

Each older release kit now holds `backup/oracle.sqlite.zst`. The
`archives.snapshots` entries in [measurements.json](measurements.json)
identify the release kit by `tag`. For recovery, verify the archive's
SHA-256 against `archive_sha`. Decompress to a separate private directory
with enough space for `original` bytes. Check the restored database against
`raw_sha` and run SQLite quick_check there before use. Do not copy the
empty WAL or the shared-memory sidecar.

Nginx was checked again at 2026-12-15T09:50:13Z. No 5xx responses or upstream errors
were recorded in the monitored interval.
