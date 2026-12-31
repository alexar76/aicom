# SKOPOS: refused connection attempts are deleted after 90 days · 26 December 2026 UTC

Owner: «Да, введи». `port_knock_events` (address, time, port; 2.38 million rows, 1.8 GB, since 27 September) had no end date.
`prune_old_knocks` in `skopos/security/store.py` uses `http_retention_days` (90) and runs in the hourly pass of the API server and at the end of a
collector cycle. Attempts without a time are judged by when they were stored. New index `idx_port_knock_ts` (118 MB).

- Tests: whole suite in four parts, 1,040 tests. The one failure outside the new tests (`test_dashboard_snapshots`, IndexError) is the same without
  the change. The two new tests failed at first through mistakes of their own, were corrected and pass with their two files (34 passed).
- `build.sh`: running files checked first; `smoke.py` on a throwaway Postgres passes in the new image, fails in the old one.
- Index built `CONCURRENTLY` in 7.7 s before the roll. Switched 11:18:44 to 11:18:52, container `metis-skopos` on skopos-vps, image
  `skopos-knock-20261226:skopos`. Rollback: `metis-skopos-security-prev-1798283924860372237`, or in `/root/skopos-knock-20261226`
  `python3 rollout_container.py metis-skopos --image skopos-queries-20261221:skopos --health http://127.0.0.1:8502/healthz`.
- After: 44 rows older than 90 days before, 0 after, 2,381,698 left; healthz ok, restarts 0, new requests stored at 11:19:53.

**Left out of the roll:** other SKOPOS files that main has and this container does not: `app_auth.py`, `ssh.py`, `ssh_setup.py`, `traffic.py`, `ui.py`,
`node_agent/skopos_node.py`, `security/auto_scan.py`, `security/tls_certs.py`, and six in `remediation/` (the repair loop, another session's work,
live on admin-vps). `docker-compose` on the host still names an older image, as before.

**Open:** 52,927 stored requests of competing-lab have no time; `prune_old_requests` leaves such rows alone, so they would stay for good.
The oldest were stored on 29 September. Done the same day: `artifacts/skopos-undated-retention-2026-12-26`.
