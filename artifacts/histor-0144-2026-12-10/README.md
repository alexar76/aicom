# HISTOR 0.14.4 in production, and the incident report's measures (2026-12-10)

Owner, 2026-12-10: «1 - допиши» (add the head guard to the incident report's operational changes) and «2 - поправь»
(production `/health` said 0.14.3 while 0.14.4 is on PyPI). All times UTC.

## 1. The incident report

`histor/docs/incidents/2026-12-08/index.html`, served at https://histor.modelmarket.dev/datasets/log-fork-2026-12-08/
from `/var/lib/histor-datasets/log-fork-2026-12-08/` on the HISTOR host. Its "Operational changes" section was written
before the head guard went live (06:57 on 10 December, 93f9a77f3, `../histor-host-move-2026-12-08/head-guard-rollout.md`)
and named only the disabled old service and the copy script's revoked access. It now has a second paragraph: HISTOR
signs a head only after an independent head witness on a separate host, with its own storage and key, has reserved
that root; the witness accepts only a head that extends the last one it reserved, so a machine started from a copy of
the database and key cannot get a head of its own history reserved; a restored older database, key and marker failed
at startup in a test; an unreachable witness means no new head; the protection holds while the witness's state stays
out of log restores and the retired signer stays disabled. Each sentence follows `histor/docs/operations.md`
("Independent head witness") and the rollout record.

The served `check_witnessed.py` was the pre-ruff copy (imports on one line); it is now the file in main (b5bdf7216).
The served copies before this change are in `/root/histor-report-before-20261210/` on the host, outside the served
folder. Checked from the Mac: the page carries the new paragraph, the script's sha256 is 3342a39d71d2…, and a backup
name under the dataset URL answers 404.

## 2. 0.14.4 in production

Before: production ran the head-guard image `sha256:8904376d2c59…` (built from 93f9a77f3 by replacing the files the
guard touched). All 79 `.py` files of the running package were compared with main: four differed.

| file | production had | main |
|---|---|---|
| `__init__.py` | 0.14.3 | 0.14.4 (0c073ae4a) |
| `digest_xcheck.py`, `peers.py` | before d8a015134 | d8a015134: the `histor_robots` verdict and `/datasets/peers/unread/` |
| `subregistry.py` | before 2fd34d1d0 | 2fd34d1d0: a 400 answer carries only the sentence it was raised with (CodeQL) |

d8a015134's `app.py` part (the robots statistics routes) had gone live with the head guard; its `peers.py` part had
not, so the cross-check was half live. 0.14.4 on PyPI already contains all four files.

- `histor.sh build` (this folder): checked the four production files against the sums above, tagged the production
  image `histor-histor:pre-0144-20261210`, built `histor-histor:0144-20261210` = `sha256:56e873dba70c…` with the four
  files of main overlaid; the build asserts version 0.14.4, `write_unread`, `BadRequest.reason` and imports the guard.
- `switch_when_idle.sh` as `systemd-run` unit `histor-switch-0144-idle`: HISTOR runs short `remote` runs every few
  seconds, so it polls every 3 s. Waiting from 16:27:26, switched 16:29:01, "checks passed at tree size 4677140"
  (health 0.14.4 on PostgreSQL; 410 for leaf 4,418,600; 200 for leaf 4,419,348 and for consistency from 4,419,348;
  `/api/v1/stats/robots` 200), healthy, 0 restarts, SWITCHED 16:29:37.
- After the switch the guard keeps signing: head of 16:31:19 at size 4,677,196; the witness push of 16:30 stored seven
  cosignature lines (six witnesses) at size 4,677,180, gdbsecurity still paused.
- `/usr/local/sbin/histor-peers` was the `peers_check.sh` from before d8a015134; it now equals main (sha256
  7263d569b719…), so the next run (13:00 daily) swaps the `unread/` folder in whole. Previous kept as
  `histor-peers.before-unread-20261210`.
- MOMUS: the image went to admin-vps as a file (`image.tar.gz`, sha256 74fcae65…, 136 MB, `rsync --partial` through
  the Mac), loaded and tagged `histor-histor:prod-56e873db-20261210`; `scripts/ops/histor-momus/rebind.sh` bound
  `sha256:8904376d…` → `sha256:56e873db…` (rebound). A run started by hand, `20261210T163501`, passed on image `sha256:56e873db…` (live sandbox smoke 3 of 3, development 245 attacks and holdout 24 with 0 missed, 0 false positives).

Rollback: `/root/histor-0144-20261210/histor.sh rollback` on the host (back to `sha256:8904376d…`), then put back
`histor-peers.before-unread-20261210` and rebind MOMUS.
