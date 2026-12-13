# HISTOR 0.14.7, 2026-12-13

Owner: «1-4 делай» (after the 12-13 backlog: re-read before reporting a mismatch, show read age; the backlog alert is
in `scripts/ecosystem_alert.py`, commit 0b6f2fe08; the profile is in ../histor-0146-2026-12-13/README.md).

- `Crawler.recheck_differing_doors` (run at every statement check, hourly and after registry updates): a server whose
  verified signed statement differs from HISTOR's reading and whose last read is older than that statement's check is
  moved to the front of the remote queue (`remote_schedule.next_due = now`). A difference then stands only once a read
  made after the statement confirms it.
- `/api/v1/declared` adds `observedAt`, `issuedAt`, `readBeforeStatement`; `/declared` says "HISTOR's reading predates
  this statement; a new reading is queued" and shows the read day on every row. `docs/api.md` updated.
- Tests: page + schedule on SQLite and PostgreSQL 16; full suite 2,281 passed.
- Kit: overlay `__init__.py`, `crawler.py`, `pages.py` on the running `408145e7` (files equal to main, `live.sha`);
  `switch_when_idle.sh`; then `scripts/ops/histor-momus/rebind.sh`.

## Live

- 11:53:27 UTC switched (`6906a9be`, head 4,862,660 → 4,862,669); MOMUS rebound and the image tagged
  `histor-histor:0147-20261213` on the MOMUS host. `/api/v1/declared` carries `observedAt`, `issuedAt`,
  `readBeforeStatement`; all six dev.modelmarket doors agree, none read before its statement.
- Night profile: a one-shot transient timer `histor-night-profile` at 21:00 UTC runs `night-profile.sh` (60 s of
  py-spy samples, non-blocking, plus `/api/v1/stats`) into this kit's folder on the host, to see whether the nightly
  crawl and the remote lane compete for the one core. A transient timer is lost if systemd re-executes; then run the
  script by hand.
