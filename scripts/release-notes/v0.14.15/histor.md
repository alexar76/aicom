# HISTOR 0.14.15 — remote reading that keeps up, a head witness, and a log that names its successor

```bash
pip install aimarket-histor==0.14.15
```

The last GitHub release was v0.14.1. This one covers 0.14.2 to 0.14.15; PyPI went from 0.14.4 straight to 0.14.15.

**Reading remote servers on time (0.14.5 to 0.14.14).** In mid-December the remote lane fell behind: on 13 December
46,642 of 63,787 remote servers were overdue. The causes were found one by one in production profiles and removed:

- Remote polling keeps pace with off-host WAL durability: a head that waits for the off-host receiver no longer
  pauses the lane for a minute, and the gate waits for the flush position, not the insert position (0.14.5).
- Choosing the next batch no longer ranks the whole queue: 77 ms in place of 0.7 s on the same data, with the same
  choice row for row (0.14.6).
- The next read after a good one is spread by ±10 % of the interval, so servers read together do not come due as one
  wave (0.14.9, `HISTOR_REMOTE_SPREAD_PCT`).
- One TLS client context for every outbound read: a client costs 0.14 ms in place of 9 ms, and what is trusted is
  unchanged (0.14.10).
- Event-stream lines are split in linear time; one large `data:` line sent in small chunks was quadratic (0.14.11).
- A remote run keeps its read pool fed until its time budget has passed (0.14.12, `HISTOR_REMOTE_RUN_S`), and a read
  and its schedule update commit in one transaction (0.14.13).
- A host serving more endpoints than a limit never gets the faster change-watching interval (0.14.14,
  `HISTOR_REMOTE_HOT_HOST_MAX`, default 50): one gateway had asked for 4,150 reads an hour against the roughly 700
  the per-host limit allows.

**The log.**

- An independent head witness guards the signing key against a stale restore: with `HISTOR_HEAD_WITNESS_URL` and
  `HISTOR_HEAD_WITNESS_VKEY` set, a witness on a separate host verifies the consistency proof and reserves each new
  root before the issuer signs it, and startup refuses a restored tree that falls behind it (0.14.4).
- Lineage leaves tie a log that ends to the log that follows (histor-tlog/2 §3.4): `histor lineage successor` and
  `histor lineage predecessor` (0.14.8).
- A proof that needs a tree node the log does not hold is refused with 410, not 500 (0.14.3).
- A witness can be paused in the witnesses file with a reason (0.14.3).

**What a reader of the log gets.**

- `/api/v1/servers/<id>?at=<time>` returns `labelsAt`: the labels of the latest read at or before a moment and of
  the first read after it (0.14.2).
- Servers closed to HISTOR by robots.txt are counted and named: `GET /api/v1/stats/robots` and
  `/api/v1/stats/robots/servers`. On 9 December 2026 that was 11,349 of 63,051 remote servers; HISTOR keeps following
  RFC 9309 (0.14.4).
- A signed statement that differs from an older reading is re-read before it stands; `/api/v1/declared` adds
  `observedAt`, `issuedAt` and `readBeforeStatement` (0.14.7).
- mcpwatch is the fifth observer in the daily cross-check (0.14.4), and `docs/who-checks.md` lists the observers,
  witnesses, implementations and specifications that check against HISTOR or name it.
- vet402 delivery links attach the record of a paid call to the public change it concerns (0.14.2).

**The scanner** vendors WARDEN 0.43.5, static scan ruleset 25: two more advisory notices, no blocking rule changed
(0.14.14).

**0.14.15 itself** is lint only: import order in two modules and in the host backup script. No behaviour changes.

Full history: `CHANGELOG.md`.
