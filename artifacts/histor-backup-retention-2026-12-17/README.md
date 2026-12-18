# HISTOR off-host backup: shorter retention · 17 December 2026 UTC

Owner, 17 December, after a survey of the receiver's disk: shorten the retention. Done for the client side; the receiver has not compacted yet, so nothing is gone for good. The retention is not what fills the receiver: one snapshot is.

## The receiver before the change (attested, 20:16 UTC, read only)

| What | Size |
|---|---|
| disk | 141 GiB of 157 used, 9.4 GiB free |
| `/srv/aicom-backups/histor-vps` (HISTOR's off-host backup, quota 80 GiB) | 73.5 GiB |
| Docker images (206, 63 in use) | about 28 GB |
| Docker volumes (15.3 GiB of it `gaia_open_meteo_data`) | about 22 GB |
| Docker build cache | 6.3 GB |
| `/srv/aicom-backups/pingblip` (quota 10 GB) | 5.7 GiB |
| `/root` (1.2 GiB of it `mfa-study`) | 4.2 GiB |

The alerter's “backup receiver is running out of disk” opened and closed five times in the day before. `aicom-disk-cleanup` already runs every hour there. The weekly maintenance could free 678 MiB. The repository went from 44 GiB to 60 GiB to 73.5 GiB between 6, 13 and 17 December.

## What changed

- `histor/deploy/histor_offhost_backup.py` keeps 7 daily, 4 weekly and 2 monthly archives on the main receiver, one constant (main 541b82652). It kept 14, 8 and 6. The secondary receiver keeps its two newest as before.
- On the HISTOR host the script is its running version with that one change: `/usr/local/sbin/histor-offhost-backup` was the file of c11db6f8a (676935ea…) and is now 0f4b6896…; the previous file is beside it as `histor-offhost-backup.before-retention-20261217`. Installed 20:28 UTC.
- Since 20:36 UTC the host runs main's two files (owner, the same evening: do it properly). df40aa17c of 14 December had moved the receivers' addresses out of the mirrored tree into two host-only files and made both scripts fail closed without them; the files had never been created, so the host had stayed on the script of 10 December. `/etc/histor-backup/reviewed-repo` and `/etc/histor-backup/secondary-repo` now exist (one line each, mode 600, written on the host from the settings and the wrapper that were already there; the addresses did not leave it). Before the install the new wrapper listed the second receiver's archives and the new script accepted the settings. Installed: `/usr/local/sbin/histor-offhost-backup` 5ca6ab0d… and `/usr/local/sbin/histor-borg-secondary` 428a8406…, both equal to main; the files they replaced are beside them as `*.before-main-20261217`. Both installed wrappers list the archive of 17 December on their receivers. Not seen yet: a whole nightly run with them, due 18 December about 02:00 UTC; the alerter pages a failed run.
- The new rule was applied by hand at 20:28 UTC with the script's own command, after a dry run that listed the same result. Six archives were marked for removal: 4, 5, 7, 8, 9 and 10 December. Eleven remain: 11 to 17 December, 6 December, 29 and 22 November as weeklies, 30 November as the monthly.
- The receiver is append-only for clients. The six archives are gone for good only when the receiver compacts: by itself on Sunday 20 December at 12:00 UTC (the released share is 5 %, under the 25 % guard), or by hand before. Until then the prune can be undone by rolling the repository back (deploy/backup/README.md, “Undo a malicious prune”).

## What it gives, and what it does not

The receiver's plan after the prune: 4,368 MiB freeable of 75,221 MiB. That is all the shorter retention releases now.

The reason is in the archives themselves (`borg info`, compressed size of one archive, and the part no other archive shares):

| Archive | Compressed | Only in this archive |
|---|---|---|
| 22 November | 15.9 GiB | 3.7 GiB |
| 29 November | 22.6 GiB | 1.5 GiB |
| 30 November | 23.0 GiB | 1.2 GiB |
| 6 December | 30.8 GiB | 2.0 GiB |
| 11 December | 39.0 GiB | 0.5 GiB |

All eleven archives together hold 69.2 GiB of distinct data. The archive of 17 December was 53.7 GB before compression; the two newest archives did not answer `borg info` within four minutes each and are not in the table. One snapshot has grown from 16 GiB to 39 GiB and more in under four weeks, so most of the repository is the newest snapshot and not history: a retention of a single archive would still need most of the quota, and the snapshot keeps growing by about a gigabyte a day.

With compaction the repository is near 71 GiB of the 80 GiB quota. Each further night adds 1 to 2.4 GiB, and three nights this month added 8 to 11 GiB. The receiver has 9.6 GiB free, so the quota cannot be raised there. Shorter retention buys days. The receiver needs more room, or the snapshot has to get smaller, and that decision is open.

## Where the nightly gigabytes come from

Looked at after the owner asked whether one to two gigabytes a day is not too much. It is, for what the database gains:

- The local dump (`pg_dump -Fc`) was 15.04 GB on 16 December and 15.23 GB on 17 December: the database grows by about 0.2 GB a day in that form. It is 42 GB on disk (`blobs` 17 GB, `labels` 12 GB, `observations` 4.8 GB).
- The off-host archive of 17 December is 53.7 GB before compression: 18.5 GB is its own dump (plain SQL through `gzip -1 --rsyncable`), 33.7 GiB is `/var/lib/histor-datasets`, the weekly open-data snapshots, and the rest is megabytes.
- The host keeps the four newest weekly snapshots, each one file of 5.6 to 9.3 GiB and larger every week. A new one enters the backup each week: those are the nights of 8 to 11 GiB (1, 7 and 14 December). The quieter nights' gigabyte is the part of the 18.5 GB dump that differs from the night before.
- The snapshots are public at `/datasets/<date>/`, and the export script says each stays on Hugging Face byte for byte. That holds up to 7 December (nine dated tags there). The snapshot of 14 December is not on Hugging Face: its upload stopped at `missing dataset schema: /usr/local/lib/histor-dataset/dataset_schema.py`. On this host that folder holds only a nested `histor-dataset` folder, dated the day before the move. Until that is repaired the off-host backup is the only copy of that snapshot outside the host.

### The Hugging Face upload, repaired 20:41–20:46 UTC

Owner: fix it. Two things were missing on the host since the move of 8 December, and the upload needs both:

- The three dataset modules sat one folder too deep (`/usr/local/lib/histor-dataset/histor-dataset/`). `dataset.py`, `dataset_index.py` and `dataset_schema.py` are now where `scripts/deploy_histor.sh` puts them; they equal main, the nested copies and the files in the running image. The nested folder is left as it was.
- There was no Python environment for the upload and no `python3.12-venv` to make one. Installed from Ubuntu: `python3.12-venv`, `python3-pip-whl`, `python3-setuptools-whl` (three new packages, none upgraded or removed, no service restarted). The script then built `/opt/histor-hf/venv` itself with its pinned `huggingface_hub` 2.1.1.

`histor-upload-hf /var/lib/histor-datasets/2026-12-14` ran as a one-off unit and ended without an error in under three minutes. Hugging Face now has the tag `snapshot-2026-12-14` (ten dated tags). The eight large files under it have the sizes and SHA-256 of the snapshot's signed manifest, `toolsets.jsonl.gz` (9,712,354,620 bytes) among them. Next week's snapshot uploads by itself again.

Found on the way and not repaired: the Kaggle upload has neither its settings (`/etc/histor-kaggle`) nor its environment on this host, so the first snapshot of January will not reach Kaggle. Its access token would have to be put on the host again.

So the room goes to two things that could both be smaller: public weekly files that are stored again inside the encrypted backup, and a plain-text dump that changes more from night to night than the data does. Neither was changed here.

## 18 December: the first whole night, and the weekly snapshots left out

- The nightly run of 18 December, 02:01–02:46 UTC, was the first with main's script, the two address files and the new retention. It ended without an error or a warning on both receivers: archive `files-2026-12-18T024211Z`, 54.1 GB before compression, 817 MB of new data. The retention dropped the archive of 11 December by itself; eleven archives remain. The repository on the receiver was 74.2 GiB at 03:52 UTC, 5.8 GiB under its quota, with 8.6 GiB free on the receiver's disk.
- Owner, 17 December: leave the weekly snapshots out. `histor_offhost_backup.py` excludes the dated folders of `/var/lib/histor-datasets` (main c30267b63; on the host since 03:52 UTC, b623862c…, the previous file beside it as `.before-exclude-20261218`). A dry run on the host with the same pattern excluded exactly the four folders 2026-11-23, 2026-11-30, 2026-12-07 and 2026-12-14 and kept the other 8,953 entries of that directory: the peer cross-checks, the feeds, the dated studies, the samples and the `latest` link.
- What to expect. The next archive (19 December, about 02:00 UTC) should be near 20 GB before compression in place of 54 GB, and the weekly jump of 8 to 11 GiB should not come on 21 December. Nothing is released at once: the snapshots already in the repository stay as long as an archive that holds them does. The dailies go within a week; the weeklies of 22 and 29 November and of 6 December and the monthly of 30 November hold older snapshots until they age out, the last one at the end of January. Each release becomes real at the receiver's Sunday compaction.
- Not seen yet: a night with the exclusion.

## Not done

- No compaction: it is the step that cannot be undone.
- Nothing was deleted on the receiver's disk; no Docker image, volume or cache was touched.
- Why the snapshot grows this fast was not looked into.
