# HISTOR off-host backup at its quota; receiver compaction; stale certbot renewals; MOMUS full run — 2026-12-05

Found in a production check (owner: «проверь у нас на проде все работает?»). Every public endpoint answered; the
alerter had only disk alerts open. Three things on the hosts were not right.

## 1. HISTOR's off-host backup failed (fixed: quota)

`histor-offhost-backup.service` on the HISTOR host failed at 03:43 UTC: `Borg archive failed (rc 2): The storage
quota (45.00 GB) has been exceeded`. The repository is on attested, `/srv/aicom-backups/histor-vps`, served
`borg serve --append-only … --storage-quota 45G`; 42 GB used. The run of 12-04 had succeeded. The alerter did not
report the failure (it does not watch this unit).

Why it filled: the repository is 25 days old (first transaction 2026-11-10) and the retention is 14 daily / 8 weekly /
6 monthly, so the client's prune has removed almost nothing yet (freeable per the repository hints: 3.7 KB). Each
night adds about 0.8 GB of new data. It keeps growing until the monthly retention fills (around May 2027).

Owner «Да, подними»: quota 45G → 80G on attested, both in the client's forced `borg serve` command
(`/srv/aicom-backups/.ssh/authorized_keys`) and in the repository's `storage_quota` (85899345920). Append-only kept;
owner and mode of both files unchanged; copies before the change: `/root/aicom-backup-authorized_keys.pre-quota80-20261205`,
`/root/histor-vps-borg-config.pre-quota80-20261205`. attested had 48 GB free (69 %). At ~0.8 GB/day 80 GB lasts
until about mid-January; the retention or the quota needs a decision before then.

A backup run was started by hand at 10:01 UTC to prove it (result below).

## 2. Receiver-side compaction, automatic and guarded (owner: «делай»)

`aicom-backup-maintain` (weekly, Sunday 12:00 UTC, as aicom-backup) compacted only when run by hand with
`AICOM_BACKUP_COMPACT=1`. Now it compacts by itself when the freeable share, read from the repository's newest hints
file (no client key), is at most 25 % (`AICOM_BACKUP_COMPACT_MAX_SHARE`); above that it compacts nothing, prints
REVIEW and exits non-zero, because that looks like a mass delete by a compromised client, which until compaction can
still be rolled back. `--plan` prints the decision; `AICOM_BACKUP_COMPACT=1` forces, `=0` turns off. Older hints
files with byte keys (pingblip's) are read too.

Plan run 10:06 UTC: histor-vps freeable 0 MiB of 42,917 (skip); pingblip 20 MiB of 5,757 (compact). The review path
and the off switch were checked with `--plan`. Source: `deploy/backup/receiver-maintain.sh` (= the installed file);
previous version on attested: `/root/aicom-backup-maintain.pre-autocompact-20261205`.

For HISTOR this frees space only once the prune starts removing archives; it does not stop the growth in §1.

## 3. certbot failed daily on factory-vps and admin-vps (fixed)

Both renewals were stale copies left after a move: `hestia.modelmarket.dev` on factory-vps (the hearth moved to
competing-lab) and `histor.modelmarket.dev` on admin-vps (HISTOR moved to its own host). The live certificates are
on the new hosts and renew there (hestia until 2027-03-04, histor until 2027-02-08). The renewal configs were moved
to `/root/letsencrypt-renewal-retired-20261205/` on each host; the certificate files stay, because the old enabled
nginx sites still reference them (`nginx -t` passes on both). `systemctl reset-failed certbot.service`. The old nginx
sites for the moved names can be removed later.

## 4. MOMUS monthly full run (owner: «да»)

`momus-quality-full.service` (admin-vps) had failed on 2026-12-01 05:00 UTC in 122 ms: the image check refused
("Production image changed outside the guarded SKOPOS path") after HISTOR switches without rebinding. MOMUS was
rebound to HISTOR's current image this morning; the full run was started at 10:02:59 UTC (up to 8 h).

## Not changed

The `aicom-hc-*-20261031` one-shot units still show failed on several hosts: candidates of the 2026-10-31 security
maintenance, not services.

## 5. The alerter pages a failed HISTOR backup the same night (owner: «добавь копию хистора в алертер»)

The alerter did watch it, through freshness only: `backup_fresh[histor-vps]` pages after 30 h without a commit,
so the 03:43 failure paged at 10:05 UTC. Now:

- the HISTOR host's status publisher reports HISTOR's own run as `own` (drop-in
  `/etc/systemd/system/aicom-backup-status.service.d/histor-own-run.conf`, source
  `deploy/backup/histor-status-own-run.conf`; it read `/var/lib/aicom-backup/last-run.json`, which that host has not);
- `scripts/ecosystem_alert.py` adds `backup_last_run[<label>]` for every host that publishes `own`: it fails as soon
  as the latest run failed and no newer commit for the label reached a receiver, with the run's error text. English
  and Russian wording. Tests: 224 passed (two new).
- Deployed on skopos-vps 10:28 UTC (`/usr/local/lib/aicom-alert/ecosystem_alert.py` = the repo file; previous copy
  `/root/ecosystem_alert.py.pre-backup-last-run-20261205`, which also lacked the repo's TLS 1.2 floor, now included).
  First scheduled run 10:35:59 UTC: 148/151, failing `backup_fresh[histor-vps]`, `backup_last_run[histor-vps]`,
  `host_disk[oracle]`.

## 6. No disk alert for a backup's temporary dump (owner: «исправь тревогу диска во время копии»)

HISTOR's nightly backup writes a database dump to `/var/tmp` for about 1.5 h; the host crossed 85 % and
`host_disk[histor-vps]` paged at 03:27 and at 11:11 UTC, both closed by themselves. `probe_fleet` now keeps, in the
alert state (`disk_high`), since when each host has been at or above 85 %: 85–95 % fails only after 3 h
(`DISK_HIGH_GRACE_S`), 95 % (or SKOPOS's "Disk almost full") fails at once. Tests 226 passed (two new).

Deployed on skopos-vps 11:47 UTC (previous file `/root/ecosystem_alert.py.pre-disk-grace-20261205`, state copy
`/root/aicom-alert-state.pre-disk-grace-20261205.json`). The open `host_disk[oracle]` alert (85 % since 05:40 UTC) was
seeded into `disk_high` with that start, so it did not flap to "recovered". First run 11:57 UTC: 150/151, failing
only `host_disk[oracle]`.
