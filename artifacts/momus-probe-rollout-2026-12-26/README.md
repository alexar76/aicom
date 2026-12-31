# MOMUS's corrected hub probe on admin-vps · 26 December 2026 UTC

Owner: «проверяй потом все вливай в мэйн и на прод». What was wrong and the tests: `artifacts/momus-hub-copy-3269-2026-12-26/README.md`.

`roll.sh build` lays `momus/momus/targets/hub.py` of MOMUS 0.2.3 (main `b1ba2fac0`) as one layer on the images `momus-backend` and
`momus-verifier` ran; both ran main's previous copy of that file. `smoke.py`, offline in the image, passes on the new images and fails on
the old ones, where a payment refusal, given-away work and a 503 were all recorded as the same pass. `roll.sh switch` ran between two
scans, 05:49:10 to 05:49:20. No setting, volume, key or network changed.

The first scheduled scan after it, 06:04:10: the hub copy answered the probe 402 (422 in every scan of the day before). The other targets' counts
are the same as in the 05:09 scan. No restarts, no tracebacks.

## Rollback

Stopped containers `momus-backend-security-prev-1798264155846215710` and `momus-verifier-security-prev-1798264150602712511`; snapshots in
`/root/security-rollbacks/`. The images they ran are also tagged `momus-hub-probe-20261226:<container>-base`.

## Left as it was

- `/health` still says 0.2.0 (`momus-verifier`: 0.1.0). Only the probe was rolled. Main also differs from the backend in `app.py`,
  `warden_feed.py`, `intel/store.py`, `engine/__init__.py`, `engine/coverage_semantic.mjs` and `engine/quality_cycle.py` (absent there); the
  verifier runs a much older tree. Both were behind before this roll.
- `/root/momus-deploy/docker-compose.prod.yml` names older images, as before: a plain `docker compose up` there would undo this roll.
