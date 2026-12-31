# HISTOR host disk cleanup · 26 December 2026, 10:45 UTC

The owner asked what can go from the disk without loss, got the list below with exact paths, and answered
«Да, удаляй»; on the timer: «выключить таймер histor-backup - да».

| Removed on histor-new | Size | Where it still is |
|---|---|---|
| `/var/lib/histor-datasets/2026-12-07` | 8.8 GiB | Hugging Face tag `snapshot-2026-12-07`; Zenodo 10.5281/zenodo.24925546 |
| `/var/lib/histor-datasets/2026-12-14` | 9.8 GiB | Hugging Face tag `snapshot-2026-12-14` |
| `/var/backups/histor/histor-20261224T141351Z.dump`, `keys-20261224T141351Z.tar` | 14.9 GiB | the dump and keys of 25 December beside it; both off-host backups |

Disk: 82 % (27 GB free) → 58 % (62 GB free).

`histor-backup.timer` is disabled. It dumped the original log, frozen since 20 December, every day at about 14:00 UTC.
The dump of 25 December stays as the local copy. `histor-log-v2-backup.timer` and `histor-offhost-backup.timer` run as
before; the off-host backup carries both logs. To turn it on again: `systemctl enable --now histor-backup.timer`.
`scripts/deploy_histor.sh` enables it too, so after a deploy of the original log it has to be disabled again.

## Checked before

- All 10 files in each of the two manifests equal Hugging Face's: 8 by the LFS sha256, `pattern-set.json` and
  `record-set.json` by download.
- No open files, no immutable flags, no container mount of these folders themselves (`nginx-pq` mounts the parent).
- The dump of 25 December: the table of contents and the schema read with `pg_restore`; the data was not restored.
  Both key archives had the same sha256.

## Checked after

- `/datasets/2026-12-07/…` and `/datasets/2026-12-14/…` redirect to Hugging Face and answer; `/datasets/`, `/cite/`,
  `/baseline/` and the sets of 20 and 21 December answer from the host. `/datasets/index.html` was rebuilt and lists
  those two (previous page: `/root/histor-datasets-index.before-20261226.html`).
- `histor-export-dataset --due`: not due, 2026-W52 has 2026-12-21.

## Why it mattered

The off-host backup writes about 21 GB into `/var/tmp` every night (02:04–03:00 UTC). With 27 GB free that left about
6 GB, and the alerter reported the disk at 03:05 UTC on 26 December.

Kept: the frozen log's database (44 GB, serves old records and proofs), the set of 20 December (its final snapshot,
named by the newer sets as the predecessor's), Docker images (layers shared, 64 MB reclaimable).
