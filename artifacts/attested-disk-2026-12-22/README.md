# attested: old weather files removed, HISTOR backup quota raised, 2026-12-22

attested was at 94 % (9.7 GB free). On 15 December the disk had filled during the night and stopped Forecast Watch's
collector (fixed in main `96e9ba5fc`, deployed the same day).

## GAIA's Open-Meteo volume (owner: «Удаляй»)

`sync --past-days 2 --execute` leaves superseded chunks behind. `gaia/deploy/open-meteo-prune` deletes `chunk_<n>.om`
files that nothing has written to for 14 days, except the two newest of each variable. First run about 15:40 UTC: 175 files,
11.23 GB; the disk went to 87 % (21 GB free). (The owner was told 14 GB: that count included second-newest files, which
stay.) `gaia-open-meteo-prune.timer` repeats it daily at 01:00 UTC. The same four weather, air and sea queries gave the
same answers before and after.

**Found on the way, not caused by this:** `dwd_icon` has had no new data since 30 November. Open-Meteo's public bucket stopped updating
that folder and has `dwd_icon_global_native` beside it. The default blend is therefore empty; GAIA falls back to
ECMWF IFS (`gaia/gaia/devices/live_om.py`), so readings continue. Dropped the same day, see below.

## HISTOR's off-host repository (owner: «подними»)

Quota 80G → 92G in the forced `borg serve` command and in the repository's `storage_quota` (92000000000). Borg reads "80G"
as 80,000,000,000 bytes; 77.1 were used, so three or four nights were left, not two weeks as first reported. Append-only,
owner and mode unchanged. `histor-borg info` from the client works; the next backup is 02:06 UTC on 23 December.
At 0.6–1 GB a night, and growing with log v2's dump, 92G lasts two to three weeks: more room elsewhere is still needed.

**Rollback.** `/root/aicom-backup-authorized_keys.pre-quota92-20261222`, `/root/histor-vps-borg-config.pre-quota92-20261222`;
`systemctl disable --now gaia-open-meteo-prune.timer`. Deleted chunks are not kept.

## DWD ICON dropped from GAIA's weather sync (owner: «Отключай»), about 16:25 UTC

`dwd_icon` removed from the sync's model list on attested (`/root/aicom/gaia/docker-compose.om-node.yml`) and in the
repository; only `gaia-open-meteo-sync-1` was recreated. Beforehand a throwaway API container, with the volume read-only
and `dwd_icon` hidden, gave the same answers as the live one to six queries: the default blend was already empty, and
ECMWF by name, air quality, waves and sea temperature did not change. Afterwards GAIA's own weather and air classes, run
in the live backend, returned values for Berlin and Sydney. The deploy scripts' weather checks now ask for
`models=ecmwf_ifs025`, which is what GAIA falls back to; without it they would wait for a value the blend no longer gives.

The host file still pins the security images of 31 October; the repository keeps the upstream default (not changed here).
The model's folder (`dwd_icon`, 13 files, 3.1 GB, nothing newer than 30 November) was deleted about 17:20 UTC (owner:
«Удаляй»); the disk is at 85 %, 24 GB free, and the same weather, air and sea readings still answer.
Rollback: `docker-compose.om-node.yml.pre-drop-dwd-20261222` beside the file, then recreate `open-meteo-sync` with
`--env-file .env.gaia --no-deps`; it would download the model's files again.
