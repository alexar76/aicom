# x402-daily: who pays x402 sellers, counted every day

Installed on admin-vps 2026-12-24 (owner: «1 2 3 делай», study 3: a month of daily counts). `daily.py` explains the
method; it is the hand-run count of `artifacts/x402-paid-volume-2026-12-21/` on a timer.

| Where | What |
|---|---|
| `/usr/local/lib/x402-daily/` | `daily.py`, `measure.py`, `analyze.py`, `pinned-sellers.json` (copies of this folder) |
| `/var/lib/x402-daily/days/<date>/` | `meta.json` (window), `payees.json`, `transfers.jsonl.xz`, `summary.json`, `batches.json`, `catalogue.json` |
| `/var/lib/x402-daily/daily.jsonl` | one line a day with the headline numbers |
| `x402-daily.timer` | 00:05 UTC every day; `x402-daily.service` retries a failed run every 20 minutes, up to 8 times |

About 14 MB a day on disk, 70–90 minutes of public-RPC reads a run, under 1.5 GB of memory.

- Look: `ssh admin-vps 'tail -3 /var/lib/x402-daily/daily.jsonl; systemctl status x402-daily.timer | head -5'`.
- A day that failed for good stays without `summary.json`; the next run finishes it first (its window is pinned in
  `meta.json`), so that calendar day is still counted but the following one is skipped. `daily.jsonl` shows the gap.
- Stop: `systemctl disable --now x402-daily.timer`. Remove: the two unit files, `/usr/local/lib/x402-daily`; the data in
  `/var/lib/x402-daily` is the study, keep it.
- First month ends with the count of 2027-01-23; the report compares days from `daily.jsonl` and the per-day files.
- The period report is `month.py ROOT` (not installed on the host; run it on a copy of `/var/lib/x402-daily`). It
  gives each day with and without the period's largest seller, the sellers paid by someone who is not a wide payer,
  and which sellers, payers and payer-seller pairs come back across days. Tried on 2026-12-21 (the hand count) and
  2026-12-24: the fall from 340,212 to 125,544 transfers is one seller (242,006 to 37,761); without it the days are
  98,206 and 87,783 transfers, $6,802 and $6,220. 458 sellers were paid on both days, 1,155 payer-seller pairs that
  are not wide were seen on both. Rules pinned by `tests/test_x402_daily_month.py`.
