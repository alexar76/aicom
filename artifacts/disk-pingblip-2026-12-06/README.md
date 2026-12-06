# pingblip disk, 2026-12-06: receiver compacted (owner: «Yes, compact it»)

The alerter has had `host_disk[pingblip]` open since 2026-12-05 16:11 UTC; it was the only failing probe of 199.
Before: 86 %, 22,040 MB free.

## Checks first (the receiver's own rule: compact only after checking that no repo just lost its archives)

- `/var/www/aicom-backup-status/status.json` (14:37 UTC): every repository had received last night's backup
  (01:42–03:23 UTC). Size against its 7-day peak: attested 28,550 / 31,352 MB, competing-lab 5,997 / 6,744, my-vps
  3,381 / 3,974, indep 3,209 / 3,347, factory-vps and not-my-vps at their peaks. Each drop matches what the
  2026-12-03 compaction freed, inside the 7-day window. No sign of lost archives.
- No borg process, no repository lock. All six repositories `append_only = 0`. The receiver's own `aicom-backup` runs
  at 21:45 EST and the clients at night, so nothing overlapped.

## Run

`AICOM_BACKUP_COMPACT=1 /usr/local/sbin/aicom-backup-maintain` as `aicom-backup`, in the transient unit
`aicom-backup-compact-20261206` (Nice 10, idle I/O, the maintain unit's `HOME` and `BORG_BASE_DIR`), as on
2026-12-03. Result: success, exit 0. `borg check --repository-only` passed on all six; no archive was removed.

After: 23,013 MB free. Freed ~0.97 GB, much less than the 5.67 GB of 2026-12-03, because the clients pruned little
in three days. Sizes after: attested 27G, not-my-vps 15G, factory-vps 12G, competing-lab 5.6G, indep 3.0G, my-vps
2.9G. The disk still shows 86 % (130,492 MB used of 153,505 MB = 85.01 %), so the alert stays open by a few MB, and
the nightly backups will grow it again.

Not touched: `/root/mfa-study` and `/var/lib/mfa-study-keep` (study data), the HISTOR sandbox and its images (no
prune on this host), rotated logs.

## What would actually make room (owner's choice)

- Retention on the clients' side (how many daily/weekly archives each host keeps); then a compaction frees it.
  HISTOR's off-host retention is never shortened (owner, 2026-11-14), and it lives on attested, not here.
- Move one receiver repository (not-my-vps 15G or factory-vps 12G) to a host with room.
- Stopped containers (2.6 GB per `docker system df`), surveyed 15:00 UTC; only by exact name, with the owner's approval:
  - `sec-next-build-1796475689049788789` (765 MB), `sec-next-build-1796474706957788790` (1.22 GB),
    `sec-next-build-1796474476807868681` (596 MB): build containers from the 2026-12-05 pingblip rebuild, exited 0
    26 h before. Together ~2.6 GB, enough to bring the disk to about 84 %.
  - `pingblip-pingblip-1-security-prev-…`, `pingblip-forge-1-security-prev-…`, `pingblip-world-1-security-prev-…`:
    the game's rollback containers from the same rebuild (a few MB each; the images are shared). Keep.
  - `mfa-study-hold-mfa-malcontent-1-27-1`: the study's holder container. Never remove (AGENTS.md).
- Top level: /srv 64G (receiver), /root 25G (study), /opt 5.3G, /var/log 286M, journal 149M.

## Removed by name (owner: «Yes, remove those three»), ~15:02 UTC

`docker rm sec-next-build-1796475689049788789 sec-next-build-1796474706957788790 sec-next-build-1796474476807868681`.
No `-v` was given, so images and volumes stay. Checked first: Next.js build containers, exited 0 on 12-05 at
12:44–13:06 UTC, no mounts, no running container sharing their namespaces, and no colleague task for pingblip dated
12-05 or 12-06.

- Disk after: 84 %, 25,470 MB free (+2.46 GB; 128,035 MB used).
- Kept: the three `*-security-prev-*` rollback containers and `mfa-study-hold-mfa-malcontent-1-27-1`. The game,
  the study holders, the HISTOR sandbox holders and the mfa timers are all running. pingblip.com, world. and forge.
  answer 200.
- Alerter: it reads disk from the SKOPOS agent's report (every 5 min). The run at 15:15:57 UTC was `quick: 151/151 ok`,
  "✔ The disk of pingblip has room again (was broken for 23h)".
