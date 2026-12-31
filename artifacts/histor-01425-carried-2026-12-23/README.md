# HISTOR 0.14.24 and 0.14.25 on log v2: the signed daily baseline · 23 December 2026 UTC

Owner: «Порядок действий - делай», step 1 of the strategy of 23 December: a file a gateway compares with offline.

| What | Where |
|---|---|
| Writer | `histor/histor/baseline.py`, run daily at 04:40 UTC by `histor-baseline.timer` (`histor/deploy/baseline.sh`, installed as `/usr/local/sbin/histor-baseline`) |
| File, page, client | https://histor.modelmarket.dev/datasets/baseline/ |
| Report | https://histor.modelmarket.dev/datasets/pins-2026-12/ , made in `artifacts/histor-pins-month-2026-12-20/` |
| WARDEN | `scan --histor-offline`, `--histor-baseline FILE`: 0.44.0 in main, not on npm |

## Rollout

| Step | UTC | Result |
|---|---|---|
| 0.14.24 switch | 12:54 | `01424-20261223` `417c3cf5…`, checkpoint 319,360 → 319,368 |
| first file | 12:54 | 48,178 rows, 5.1 MB, verified by the published client |
| 0.14.25 switch | 13:07 | `01425-20261223` `128b6b6b…`, checkpoint 320,014 |
| second file | 13:07 | 71,421 rows, 7.1 MB, verified |
| MOMUS | after each | rebound to `417c3cf5…`, then `128b6b6b…` |

The running files were compared with main before each switch (`live.sha`).

## Why two versions in an hour

The first file left out 8,351 packages that the first log had read in the month before. Log v2 reads everything itself and
had 20,363 packages with a reading in the first log still in its queue; for 5,722 remote servers it had tried and got no
list. `/check` answered `not-observed` for all of them. 0.14.25 uses the first log's last reading until v2 has its own,
marked `log: "predecessor"`, for a remote server at most 30 days.

## Checks

- HISTOR's whole suite on SQLite and PostgreSQL, before each switch: no failures.
- `npm:dynoxide` with its set from before the switch: `different` live before, `previously-observed` after.
- LiteLLM 1.115.0 with a PostgreSQL database, in gVisor on competing-lab: three public servers compared (`same`), two
  pinned through its API and compared with what it stored. A server defined only in `config.yaml` answers 404 to a pin;
  the client says so. DNS had to be given as a file: container names and `--dns` do not resolve in gVisor there.
- WARDEN 2,667 tests.

Rollback: `HISTOR_IMAGE=histor-log-v2:01423b-20261223` in `/opt/histor-log-v2/.env`; `systemctl disable --now
histor-baseline.timer`. Kits: `/root/histor-01424-baseline-20261223`, `/root/histor-01425-carried-20261223`.
