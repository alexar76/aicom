# HISTOR 0.14.10 on both logs — 2026-12-14

Owner: «Yes, make 0.14.10» / «делай» (after the 05:30 UTC check: 9,562 servers overdue, remote runs 15–18 s since
02:00 UTC instead of 2–3 s).

Why: the night profile of 2026-12-13 21:00 UTC (60 s py-spy during the crawl,
`/root/histor-0147-20261213/night-profile-20261213T2100Z.txt`) had 28 % of all samples in `ssl.create_default_context`:
every per-read `httpx.Client` loaded the CA bundle under the GIL, and the crawl and the remote lane share the process.

Change (main 3d6a897b6): `histor/tls.py` builds one verifying context (as httpx: `SSL_CERT_FILE`, `SSL_CERT_DIR`, else
certifi); cards, robots.txt, MCP observation, declared sets and signed revisions pass it as `verify=`. 9 ms → 0.14 ms per
client on the Mac. Tests: 2,297 passed on PostgreSQL 16, 1,901 on SQLite (`tests/test_tls.py` new).

Roll (files of both containers equal to main before the roll, `live.sha`; overlay of 7 files on the running image):
- log v2: `histor-log-v2:01410-20261214` = `9d15431f…` at ~06:55 UTC, checkpoint unchanged (3 leaves).
- main: `histor-histor:01410-20261214` = `6694e382…`, switched 07:04:26 UTC by `switch_when_idle.sh`; checks passed,
  head 4,900,943 → 4,900,953. MOMUS rebound to `6694e382`.
- Rollback: `./histor.sh rollback` (back to `8130222f`), `./v2.sh rollback` (back to `histor-log-v2:0149-20261213`).

After (`profile-0716Z.txt`, 30 s at 07:16 UTC): `create_default_context` no longer appears; HISTOR at ~20 % CPU instead of
121 %. Remote runs were still ~20 s: the time is now in the servers' own answers and the WAL gate — the reverse tunnel
to the WAL host (`histor-wal-tunnel`, and v2's) timed out 5 times since 05:00 UTC ("server 108.165.236.84 not
responding"), the standby fell into catchup (flush lag 3–14 s), and the host showed 35 % CPU steal and IO pressure
during the weekly export (running since 05:00 UTC). Overdue 9,562 (05:32) → 5,665 (07:15).
