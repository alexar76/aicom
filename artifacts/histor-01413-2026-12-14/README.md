# HISTOR 0.14.13 on both logs — 2026-12-14

Owner: «Yes, make 0.14.13». Why: thread profile at 10:55 UTC (0.14.12, `profile-threads-1054Z.txt`): read workers
93 % idle, the one storing thread (`histor-remote`) 92 % busy, ~70 % on the database — observation commit 18 %, queue
query 15 %, the schedule's separate commit 13 %.

Change (main c30db5bbe): `RemoteSchedule.record_in` runs inside `Crawler._commit`, so a read and its schedule update
are one transaction (the separate `record` stays for sandbox/internal errors and legacy reads); the lane asks the queue
for four batches at a time. Tests 2,324 PostgreSQL / 1,924 SQLite.

Roll (both containers' `__init__.py`, `crawler.py`, `remote_schedule.py` equal to main before, `live.sha`):
- log v2 `histor-log-v2:01413-20261214` = `0a0a4167…` ~11:08 UTC, checkpoint unchanged.
- main `histor-histor:01413-20261214` = `46b56476…`, container recreated 11:15:34 UTC (log line 11:17:40), checks
  passed (4,917,226 → 4,917,417). MOMUS rebound to `46b56476`. Rollback `./histor.sh rollback` (→ `5422f16c`, 0.14.12),
  `./v2.sh rollback` (→ `histor-log-v2:01412-20261214`).
- The witness push of 11:15:22 UTC started after the idle check and failed on the recreate (connection reset); the
  11:30 push stored 7 lines at 4,918,487.

Switch script (`histor.sh`, template for the next kits): a running *remote* run no longer blocks the switch (only a
crawl or the witness/peers/backup jobs do) — with 60–90 s runs "no unfinished run" waited 45 min and more, and every
switch that day already cut a remote run started between the check and the recreate (committed reads stay, in-flight
reads stay due, the run is marked interrupted). And no switch in the two minutes before the witness push timer fires.

After (11:20–11:40 UTC): 3,002 and 3,422 reads per 10 minutes (0.14.12: 2,496–2,784; morning on 0.14.9: ~1,500).
Overdue 14,739 (11:19) → 11,202 (11:41). Profile 11:41 (`profile-threads-1141Z.txt`): storing thread still ~91 % busy
(target read 15 %, blob writes 10 %, queue 10 %, commit 17 %), workers 87 % idle. Postgres CPU swings 27–290 %:
the weekly export (running since 05:00 UTC) and public page queries.
