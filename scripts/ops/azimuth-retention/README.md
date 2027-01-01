# Azimuth: 14 days of history for two sources

Owner, 1 January 2027: «да, готовь чистку только для судов и камер». **Prepared, not installed, nothing removed.**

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

Install, on the owner's word (the kit is on the host in `/root/azimuth-retention-20270101`): run `azimuth-retention --apply` once by
hand, then put the script in `/usr/local/sbin`, the two units in `/etc/systemd/system`, and enable the timer (05:30 UTC daily).
