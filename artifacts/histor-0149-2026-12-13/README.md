# HISTOR 0.14.9 on both logs — 2026-12-13

Owner: «Yes, add spread». At 14:40 UTC the remote queue showed a due wave, not a stall: the catch-up of the morning
had read ~46k servers at full rate and next times were exactly +6 h, so up to 3,200 servers came due per 10 minutes
(16:10–17:00) against ~2,450 read per 10 minutes at 24 workers. 0.14.9 (main af7a6e771) spreads the next read after a
good one by ±10 % (hash of server and read time, `HISTOR_REMOTE_SPREAD_PCT`); failures and 429 pauses unchanged.
2,294 tests pass on SQLite and PostgreSQL.

Before the roll both containers differed from main in exactly `__init__.py`, `config.py`, `remote_schedule.py`
(same hashes in both, `live.sha`). Images FROM the running 0.14.8 images with those three files of main.

- log v2, ~14:59 UTC: `histor-log-v2:0149-20261213` = `sha256:3c6f74b5…`; checkpoint unchanged, WAL standby 0 lag.
  Rollback `./v2.sh rollback` (→ `histor-log-v2:0148-20261213`).
- main HISTOR, switched when idle at 15:00:26 UTC: `histor-histor:0149-20261213` = `sha256:8130222f…`; checks passed
  (head 4863955 → 4863961), restarts 0, no errors. Rollback `./histor.sh rollback` (→ `c2de1541…`, 0.14.8).
- MOMUS rebound to `8130222f…`; the first attempt failed in the image copy on the MOMUS host (containerd
  "lease does not exist"), the second passed.
- 15:04 UTC: normal reads since the switch got next times between 20,805 s and 23,668 s (6 h ± 10 %), all
  different; overdue 913 and falling, lastError none.

The wave already in the schedule (next times set before 15:00) still comes due as it is today; each read from now
on lands spread, so it flattens over the next cycles.

Kit on the host: `/root/histor-0149-20261213`.
