# HISTOR 0.14.8 on both logs — 2026-12-13

Owner: «выкати 0.14.8 на оба журнала». 0.14.8 = lineage leaves (histor-tlog/2 §3.4, `histor lineage`), nothing
written to either log. Before the roll both containers differed from main (0b515bb52) in exactly `__init__.py`,
`__main__.py`, `labels.py`, `logbook.py` (same hashes in both, `live.sha`) and lacked `lineage.py`; no open alerts.
Both images built FROM the running image with those five files of main overlaid.

- log v2 (`/opt/histor-log-v2`), 13:5x UTC: `./v2.sh switch` → `histor-log-v2:0148-20261213` = `sha256:4b826777…`
  (`image-id.v2`). Health 0.14.8, tree 3, public checkpoint unchanged, memory limit 3 GiB kept, WAL standby
  streaming at 0 lag, no errors. Rollback: `./v2.sh rollback` (back to `histor-log-v2:0147-20261213`).
- main HISTOR, switched when idle at 13:52:03 UTC (`switch_when_idle.sh`, `switch.log`):
  `histor-histor:0148-20261213` = `sha256:c2de1541…` (`image-id.histor`). Checks passed: health 0.14.8 on PostgreSQL,
  consistency from 4419348, a newer signed head 4863410 → 4863412 within three minutes; restarts 0, no errors.
  Rollback: `./histor.sh rollback` (needs `image-id` = the histor one, as on the host) → `sha256:6906a9be…` (0.14.7).
- MOMUS rebound to `c2de1541…` (scripts/ops/histor-momus/rebind.sh, "rebound": WARDEN unchanged).

Kit on the host: `/root/histor-0148-20261213`.
