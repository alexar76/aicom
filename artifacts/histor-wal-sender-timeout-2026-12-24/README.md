# HISTOR log v2: `wal_sender_timeout` from 15 s to 60 s

Status: **applied on 24 December 2026 at 14:06 UTC** (owner: «Да, поднять», then «Да, применить сейчас»).

`apply.sh apply` ran from 14:06:20 to 14:06:47 UTC: the log stopped, PostgreSQL was recreated with the new flag and
was ready at 14:06:26, the log started, the script reported `wal_sender_timeout 1min; checkpoint 415092 -> 415092;
standby streaming; 27 s`. Checked at 14:08 UTC: `SHOW wal_sender_timeout` = `1min`, the standby streaming with no lag
(connected 14:06:33), slot `histor_log_v2` active, the database container keeps its 1536m and its image, the log
container was started and not recreated (created 07:45:54, image 01427-20261224), tree 415,180 and growing, no error
lines in the log's output, seven public pages 200. nginx answered 5xx 28 times, all in minute 14:06. The live
`compose.yml` equals the kit file; the previous one is `compose.before` in the kit on the host.

At 14:08:59 UTC another session switched the log to 0.14.28 (its own record: artifacts/histor-01428-observers-2026-12-24).
That switch recreates the log container only; checked again at 14:15 UTC: 0.14.28 healthy, `wal_sender_timeout` still
`1min`, the standby on the same connection since 14:06:33. `scripts/ops/histor-momus/rebind.sh`, started here at
14:09 UTC for this change, found the new image and bound MOMUS to it (`c44bee9f…` to `2861566d…`).

**What this change does not cover.** Between 14:09:47 and 14:13:01 UTC the new log wrote six `has not flushed
through` lines while the standby stayed connected, so not every such line comes from a reconnect: in the minutes
after a start remote polling writes in bursts, and the gate's 3 s wait is shorter than the standby's flush then
(a sample at 14:15 UTC showed a flush delay of 1.7 s; twelve samples over a minute showed no backlog). The same
happened after the start of 07:46 UTC (14 lines by 08:40 UTC, one reconnect). The longer timeout removes the
reconnects and the 20 s each one adds; it does not make the standby's disk faster.

## What was seen

Check of 24 December, 09:20–09:31 UTC.

- The log v2 standby on the WAL host reconnected 30 times on 24 December (29 between 03:14 and 04:32 UTC, one at
  08:10 UTC), 13 times on 23 December, one to five times a day on 18–22 December.
- The tunnel did not restart (up since 19 December). Each time PostgreSQL on histor-new logged
  `terminating walsender process due to replication timeout`; the standby logged
  `could not receive data from WAL stream: server closed the connection unexpectedly`.
- The WAL host's kernel logged soft lockups on those nights (`CPU#2 stuck for 22s`, up to 34 s in three days): the
  provider stalls the virtual machine. With 15 s every such stall ends the stream, and the standby needs about 20 s
  more to come back.
- Effect on the log: `require_durable_wal` (histor/histor/logbook.py) waits 3 s for the receiver's flush position, so
  a remote polling run in such a gap logs `has not flushed through …; the head is published on the next attempt`
  (14 lines between 07:46 and 08:40 UTC). No entry was lost; the standby was streaming with no lag afterwards.

The gate reads `pg_stat_replication` and does not depend on the timeout. With 60 s a stall of 20–34 s no longer ends
the stream, so the gap is the stall alone. A receiver that is really gone is noticed 45 s later than before.

## What changes

`wal_sender_timeout=60s` in the `command` of the `db` service, in both compose files of main:

- `histor/deploy/log-v2/compose.yml` (the file as staged before the switch of 20 December);
- `artifacts/histor-v2-takeover-2026-12-20/compose.switch.yml` (the file production runs since the switch). Its
  `mem_limit` of the log is now 4096m, as on the host since 23 December; before this change main still said 3072m.

Before the change the live `/opt/histor-log-v2/compose.yml` (SHA-256 `2f949e8d…`) differed from the new file
(`9245cc60…`) by the timeout, its two comment lines, and two comment lines about hybrid signing that the host copy
never had.

## How it was applied

The setting is a command-line flag, so the database container is recreated and the log is down for about a minute.
The image switch kits use `up --no-deps log` and leave the database alone, so this is a step of its own. In daytime,
not during a crawl (about 16:37–02:40 UTC), a witness push or a backup; the script checks.

```bash
ssh histor-new /root/histor-wal-sender-timeout-20261224/apply.sh check
ssh histor-new /root/histor-wal-sender-timeout-20261224/apply.sh apply
```

`apply` stops the log, waits for the standby, stops PostgreSQL (up to 120 s), installs the file, starts the database,
confirms `SHOW wal_sender_timeout` = `1min`, starts the log, and requires a healthy log, a checkpoint not smaller than
before and a streaming standby; otherwise it puts the previous file back. `rollback` does the same with
`compose.before`. The log container keeps its image and settings, so it is started, not recreated.

`check` ran on the host at 14:01 UTC: both files as expected, the new file parses with the live settings, setting
15 s, standby streaming with no lag, idle.

## To check on 25 December

- Count reconnects on the WAL host the next morning:
  `docker logs --since 24h histor-log-v2-standby 2>&1 | grep -c "started streaming WAL"`.
- Count `has not flushed through` lines in the log's container output for the same night.
- The stalls themselves are the provider's; this change does not remove them.

## Also seen, not ours

`histor-log-v2-witness-push.service` ended `failed` after the 09:00 UTC run on 22, 23 and 24 December:
witness.gdbsecurity.com answered 502 at that minute. Seven of eight cosignature lines were stored each time and the
09:30 UTC run stored eight again.
