# Azimuth: 14 days of history for two sources

Owner, 1 January 2027: «да, готовь чистку только для судов и камер», then «Удаляй и включай». **Live since 1 January 2027, 12:38 UTC.**

`observations` in the Azimuth database on `my-vps` is the fastest growing thing on that disk: 9.4 GB in 29 days. Two sources
write nine tenths of it: `digitraffic-ais` (ship positions) and `tfl-jamcams` (London cameras, which do not move). In 16 days of
the site's access log nobody asked for the history. These two keep 14 days; every other source keeps everything.

`azimuth-retention` counts and changes nothing; `azimuth-retention --apply` removes. It goes object by object along the
`(entity_id, observed_at)` index, never removes the newest observation of an object, needs 4 GB free, and ends with a plain
`VACUUM`. The table stops growing; its files do not shrink.

Counted on the live database on 1 January 2027, 11:24 UTC (cut-off 18 December, 11:24 UTC):

| Source | Objects | Rows | To remove |
|---|---|---|---|
| `digitraffic-ais` | 737 | 6,799,504 | 2,243,504 |
| `tfl-jamcams` | 500 | 1,337,179 | 490,640 |

Tested on a throwaway PostgreSQL 16: only old rows of these two went, an object with nothing but old rows kept its newest, a
third source was untouched, a second run removed nothing.

Who reads the history in the application: the trail of the selected object, the list of its observations, and the
assistant's tools. They keep working on 14 days for these two sources.

## First runs (1 January 2027, UTC)

- 12:22 to 12:31, by hand: 2,246,861 ship and 492,770 camera rows counted and removed; the two sources went from 8,124,106 to
  5,365,548 rows with new ones arriving meanwhile, the others stayed whole (893,106 before, 893,414 after). The closing `VACUUM` failed:
  a parallel vacuum wants more shared memory than the container's 64 MB. It now runs with `PARALLEL 0`.
- 12:38 to 12:42, as the service: 3,518 rows, vacuum done, exit 0. The table with its indexes stays 9.5 GB, free inside.
- Installed in `/usr/local/sbin` and `/etc/systemd/system`; timer daily at 05:30 UTC. Azimuth answered 200 throughout.

To stop it: `systemctl disable --now azimuth-retention.timer` on `my-vps`. What was removed has no copy.
