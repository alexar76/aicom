# Disk alerts 2026-12-03 (owner: «аккуратно почисти»)

Open at 17:03 UTC: attested 94 % (9.3 G free), admin-vps ("oracle") 85 % (15 G), pingblip 85 % (23 G), and the backup
receiver on attested (10 G free). Survey read-only first; AGENTS.md rules: no study data, no image/volume prune on
study or HISTOR-sandbox hosts, deletion only of what this session made or the owner names by path.

## Done

- **pingblip 85 → 82 %**: `borg compact` of all six receiver repositories through the receiver's own script
  (`AICOM_BACKUP_COMPACT=1 /usr/local/sbin/aicom-backup-maintain` as `aicom-backup`, unit
  `aicom-backup-compact-20261203`, idle I/O). Before: every repo at its 7-day peak (no lost archives). Freed 5.67 GB
  (attested 3.0, factory-vps 0.9, competing-lab 0.8, my-vps 0.8, not-my-vps 0.3, indep 0.2); `borg check
  --repository-only` passed on all six (exit 0). No archive removed. The attested repo shrank 14 % (31.4 → 27 G),
  under the 30 % that opens "received backup shrank".
- admin-vps and attested: `docker builder prune --filter until=24h` freed 16 MB and 1 MB: the cache is shared with
  images. Logged in `/var/log/aicom-disk-cleanup.log`. The hourly `aicom-disk-cleanup` had already run on all three.

## Found, for the owner's choice

**attested (95 %, 8.7 G free) — about six days to full.** 40 G of 142 G is one PostgreSQL table:
`azimuth-postgres-1`, database `azimuth`, table `observations` = 38 GB (24 GB heap), 56.2 M rows, about 2 M new
rows a day since mid-November; it was 22 GB on 11-22, so ~1.4 GB/day. The app deletes observations only when a source
snapshot is replaced (107 M inserted, 50 M deleted since 11-01); nothing removes them by age (`apps/api` has no
retention for observations). Age spread from the planner statistics: median 2026-11-21; older than 7 days ≈ 72 %,
14 days ≈ 43 % (≈ 16 GB), 30 days ≈ 6 % (≈ 2.3 GB). Some rows carry timestamps from 2007 and 2080.
Options: (a) a retention period for observations (deleted in batches, then plain VACUUM: the table stops growing
and reuses the space; the files shrink only with VACUUM FULL / pg_repack, which need free space the size of the
table); (b) move the 41 G histor-vps backup repository (`/srv/aicom-backups/histor-vps`, quota 45 G) to a host with
room. HISTOR's off-host retention stays as it is (owner, 11-14). The same disk holds `/root/mfa-study` (1.2 G, study,
not to be touched).

**admin-vps (85 %, 15 G free).** `/var/lib/momus-quality/native`: 65 folders of past MOMUS candidate builds (~160 MB
each, 7 G); 46 of them are older than 14 days (4.1 G). They are working copies of builds whose evidence is in the
repository, but which of them MOMUS still points to has to be checked before any is removed. `/root/aicom` (13 G)
stays: running services bind-mount it.

**pingblip**: `/root/mfa-study` (25 G) and `/var/lib/mfa-study-keep` are the study's; untouched.
