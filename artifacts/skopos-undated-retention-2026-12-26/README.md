# SKOPOS: stored requests without a time get the 90 days too · 26 December 2026 UTC

Owner: «Да, удаляй». 52,928 rows of competing-lab, all from container logs (hub.modelmarket.dev's hub, the hunt hub and its game): uvicorn
writes no time, so `prune_old_requests` skipped them. They are now judged by when they were stored. One file, `skopos/db.py`, over
`skopos-knock-20261226`.

- Tests: whole suite in four parts, 1,039 passed; `test_dashboard_snapshots` fails as it does without the change. `smoke.py` on a throwaway Postgres
  passes in the new image, fails in the old one.
- Switched 11:30:58 to 11:31:04, `metis-skopos` on skopos-vps, image `skopos-undated-20261226:skopos`. Rollback:
  `metis-skopos-security-prev-1798284658345057707`, or `rollout_container.py metis-skopos --image skopos-knock-20261226:skopos --health
  http://127.0.0.1:8502/healthz` in `/root/skopos-undated-20261226`.
- Nothing was old enough to delete yet: the oldest was stored on 29 September 20:45, so the first rows go on 28 December after 20:45 UTC.
- Not rolled: the same SKOPOS files as in `artifacts/skopos-knock-retention-2026-12-26/README.md`.
