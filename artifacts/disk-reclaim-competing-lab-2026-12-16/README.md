# competing-lab disk: survey and two approved reclaims (2026-12-16)

The alerter had "The disk of competing-lab is filling up" open for three days. Survey 05:50–06:00 UTC, read only;
the owner then approved the first two rows of the list ("первые две строки"). Nothing else was removed.

## Survey (95 GB disk, 81 GB used, 8.7 GB free, 91 %)

| Path | Size | What it is |
|---|---|---|
| `/srv/aicom-backups/admin-vps` | 24.8 GB | received borg backups of admin-vps (quota 45 GB); 3.26 GB freeable by compaction, read from `hints.646` |
| `/var/lib/containerd` | 13.4 GB | Docker images: 83, of them 41 in use; Docker counts 3.9 GB reclaimable |
| `/root/mfa-study` | 12.95 GB | malware-feed study data: protected, never touched |
| `/opt/dynamis` | 6.7 GB | DYNAMIS; 5.7 GB is its model store (`store-data/blobs`), 0.7 GB is 14 `downloads.before-*` copies |
| `/var/lib/histor-sandbox/runs` | 5.6 GB | 28 run folders; 26 are dated 2026-11-13 … 12-09 (5.5 GB), two are today's |
| `/opt/aicom` | 2.6 GB | deployed monorepo slice |
| Docker build cache | 2.33 GB | all of it unused |
| `/root/mfa-study-keep-20261109` | 1.2 GB | custody copy, immutable flag: protected |
| `/var/log` | 0.8 GB | rotated logs are kept |

Growth: the backup repository takes 0.03–0.2 GB a night. Its quota (45 GB) is larger than what the disk can still
hold, so the quota does not protect this host.

## Done, with the owner's approval

1. **Build cache.** `docker builder prune -a -f` at 06:45 UTC: 2.33 GB. No container, image or volume prune was run
   (this host runs HISTOR sandbox holders).
2. **Compaction of the admin-vps repository**, as in `deploy/backup/README.md` ("Reclaiming repository space"):
   - before: the client's `aicom-borg list --json`, 26 archives, names and IDs saved; no borg process on the receiver;
   - `borg compact --info --threshold 0` 06:45:26–06:46 UTC: "freed about 3.26 GB", repository
     26,015,174,656 → 22,755,852,288 bytes; `borg check --repository-only` exit 0;
   - after: the client lists the same 26 archives with identical IDs;
   - a fresh admin-vps backup at 06:47 UTC (`files-2026-12-16T064731Z`, unit exit 0, 163,819 items); its database dump
     `var/tmp/aicom-backup/pg/logos-postgres.sql.gz` read back in full: 8,801,530 bytes, gzip intact, 29,352 lines.
   - 3.26 GB is 13 % of the repository, under the 30 % that would open the "received backup shrank" alert.

3. **Old DYNAMIS download sets**, approved later the same morning ("чисти"): the 14 folders
   `/opt/dynamis/downloads.before-0.2.1-20261212` … `-0.2.16-20261214`, removed by exact path at 07:04 UTC after
   checking that no container mounts them and no release was running: 742,658,048 bytes. The live
   `/opt/dynamis/downloads` (9 files) was not touched; the DYNAMIS containers stayed healthy and the relay answered
   200. The last of them was the copy made before agent 0.2.16, so a rollback of that release now needs a rebuild.

Result after the first two: 77 GB used, 14 GB free, 85 %; after the third, 15 GB free. The receiver keeps the logs of the run in `/root/backup-compact-20261216`.
The disk alert had not closed in the alerter's log by 06:49 UTC.

## Not done: the owner's choice

- Unused images (old hub bases, audit parents, the rollback set of 2026-10-31): up to 3.9 GB, to be removed by name.
- The 26 old `/var/lib/histor-sandbox/runs/*` folders, 5.5 GB: not established why they stay; the first are dated
  on the days of the study's repeat measurement (2026-11-13).
- Moving DYNAMIS or the backup repository to another host. Free space elsewhere at 06:45 UTC: factory-vps 27 GB
  (memory almost fully used), admin-vps 12 GB, skopos-vps 12 GB, attested 11 GB.
