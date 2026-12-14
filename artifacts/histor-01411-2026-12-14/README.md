# HISTOR 0.14.11 on both logs — 2026-12-14

Owner: «Yes, roll it out» (after the GIL profile; question was «would more threads/cores help?»).

Why: `py-spy --gil` at 07:53 UTC (`profile-gil-before-0753Z.txt`): the GIL was held 87 % of 30 s, 92 % of that in
`McpReader._read_sse.lines` of one read — every chunk re-scanned the pending event-stream line byte by byte in Python
(quadratic: 480 KB 4.5 s, 2.5 MB ~2 min). Fix (main 71c35ae8a): bytearray + `find` from the last position.
Tests 2,316 PostgreSQL / 1,920 SQLite.

Roll (both containers' `__init__.py` and `mcpclient.py` equal to main before the roll, `live.sha`):
- log v2 `histor-log-v2:01411-20261214` = `446e6253…` ~08:39 UTC, checkpoint unchanged.
- main `histor-histor:01411-20261214` = `0902cd99…`, switched 08:41:04 UTC, checks passed (4,907,098 → 4,907,111).
  MOMUS rebound to `0902cd99`. Witness push 08:45 UTC stored 7 cosignature lines at 4,907,370 (crawlcheck, krabbel,
  markovian, Google staging ×2, navigli, stagemole; gdbsecurity still paused). WAL standby streaming, lag 0.
- Rollback: `./histor.sh rollback` (→ `6694e382`, 0.14.10), `./v2.sh rollback` (→ `histor-log-v2:01410-20261214`).

After (`profile-gil-*.txt` of ~08:49 UTC): the GIL is held 42 % of the time, spread over many threads; no single read
dominates. Remote runs stayed ~15–17 s for 48 reads (~11,000 reads/hour): the time is now waiting for servers, with
~37 % CPU steal on the host. 64,600 servers every 6 h need ~10,800 reads/hour, so the queue only holds level
(8,876 overdue at 08:48 UTC; 15,459 come due 09:00–10:00). Next lever: more read workers (HISTOR_CRAWL_WORKERS, 24 now).
