# ATLAS 0.5.3 production rollout on 20 December 2026

The requested old IDs were both already absent when the session began. The saved copy of `ff642deb2ac4` is `49ce69fd04f7` with its exact previous image, environment, mounts, all 156 files and no Compose labels. Its verification was repeated on 20 December.

The live source already matched main and included the GNSS counter optimization, deferred USGS history and PBKDF2 update. The installed distribution was still 0.5.2, with ten package files differing from the application tree. An offline 0.5.3 wheel was built from main and installed into an image based on the verified current image. All 127 tracked deployed files corresponded to main and the new 89 installed package files matched the application. The image retains the same settings, dependencies apart from aimarket-atlas, and data volume. The host-specific Compose settings were preserved and the release image pin was updated.

The new image passed 65 tests with one skip and the isolated image checks. The two handoffs ran from 20:34:22 through 20:36:16 UTC without a reload of Nginx. Each standby was needed for less than 50 seconds of warmup, with the old listener serving during that time. The primary is now 504c85ae61ca.

## Probes with a one-second total curl deadline

| Route | During rollout | Steady follow-up | Follow-up p95 |
| --- | ---: | ---: | ---: |
| Direct health | 255/255 | 145/145 | 8 ms |
| Local Nginx health | 255/255 | 145/145 | 138 ms |
| Local Nginx snapshot | 28/28 | 17/17 | 274 ms |
| Public desktop health | 140/141 | 81/81 | 432 ms |
| Public attested health | 143/143 | 82/82 | 84 ms |

The two cutover windows are subsets of the rollout. They extend one second before and two seconds after the recorded bounds. They passed all 68 probes. No HTTP 502 occurred. The one public desktop timeout during the rollout used 622 ms for TCP and TLS, then expired at the client. Nginx recorded the tagged disconnect as 499 with both request time and upstream time reported as 0.000 s, about 3.369 seconds after the client began. This evidence does not establish a specific network fault. No one-second timeout occurred in the separate follow-up batch. The extended desktop monitoring series is also in the JSON file.

The public signature checks used a separate nine-second request deadline and confirmed both hybrid signatures, the same pinned signing keys, all 17 tools, 1,246 stations and 74 layers. The two samples showed poll_count advancing with zero poll errors. The full public snapshot fetched in 1.366 s in the second signature check. Four SQLite quick checks passed, and account identity, schema and first radar archive entry were retained.

The verified rollback copy of the newer incumbent is fb55a122fc7a. At the end of the rollout, original 38620b353b8a remained stopped pending separate removal approval.

[Measurement details](measurements.json)

## Follow-up after retiring the previous instance

The owner approved the exact stopped container 38620b353b8a. At 20:50:43 UTC it was replaced by the verified rollback copy fb55a122fc7a. The copy has the previous image, the original volume and matching settings, and all 156 files were rechecked. It has no Compose labels. The active container 504c85ae61ca remained running, with a single ATLAS Compose instance.

The follow-up used a one-second total curl deadline with 120-second series from the desktop, attested and factory-vps.

| Probe | Successful | p95 | Maximum |
| --- | ---: | ---: | ---: |
| Public desktop health | 149/149 | 437.8 ms | 886.6 ms |
| Public attested health | 150/150 | 196.3 ms | 449.3 ms |
| Direct health | 267/267 | 5.9 ms | 222.9 ms |
| Local Nginx health | 267/267 | 170.5 ms | 328.6 ms |
| Local Nginx map | 30/30 | 330.0 ms | 332.4 ms |

All 863 checks succeeded. There were no HTTP 502 responses, timeouts or Nginx upstream errors. All 299 public health probes matched a server timing record. At the final check ATLAS reported 1,246 stations, 21 polls, zero poll errors and 769 cached readings.

[Follow-up measurements and rollback verification](post-retirement.json)
