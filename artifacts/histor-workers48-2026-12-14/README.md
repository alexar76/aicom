# HISTOR read workers 24 → 48 — 2026-12-14

Owner: «Yes, raise to 48» (after 0.14.11 freed the GIL: held 42 % instead of 87 %).

`HISTOR_CRAWL_WORKERS` in `/opt/histor/.env` 24 → 48 (also the nightly crawl's read pool; the remote lane's batch is
twice the workers, now 96). Same image `0902cd99` (0.14.11), so no MOMUS rebind. `workers.sh switch` ran from
`switch_when_idle.sh` (waited ~45 min for a moment without an unfinished run) at 09:39:00 UTC; checks passed, head
4,911,151 → 4,911,170. Rollback: `./workers.sh rollback` (restores 24; `.env` copy in `env.before-switch` on the host).

After (09:40–09:50 UTC): 2,304 reads in 10 minutes against 1,680–2,016 before (+~28 %); runs 23 s for 96 servers.
HISTOR at ~32 % CPU, 415 MiB of 3 GiB; no errors, no WAL waits; witnesses stored 7 lines at 4,911,526. Host: ~35 % CPU
steal, ~11 % iowait. Not 2×: each run still waits for its slowest server before the next batch starts.
