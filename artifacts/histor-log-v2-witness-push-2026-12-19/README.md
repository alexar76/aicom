# HISTOR log v2: Witness Network listing and first pushes, 2026-12-19

Owner: «Да, запускай» (2026-12-19), after the listing was found.

## Listing

Rasmus Dahlberg added `logs.modelmarket.dev/log/v2` to the Witness Network staging list
`lists/staging/log-list-10qps-4klogs.1` in commit `37c08434d` (2026-12-18 22:39:47 UTC), with qpd 96 as requested
(`witness-network-list-entry.txt`). The original `histor.modelmarket.dev/log` stays on the same list with qpd 144.

## What was switched on (histor-new, 2026-12-19)

- `/opt/histor-log-v2/witnesses.json` written from the witness entries of `/etc/histor/witnesses.json` (keys `name`,
  `operator`, `url`, `vkey`, `vkeys`, `source`; the old log's pause fields left out). Copy: `witnesses.json`.
- One manual run of `histor-log-v2-witness-push.service` at 13:03 UTC (the kit from `histor/deploy/log-v2/`, installed
  on 2026-12-11 with its timer disabled). Six witnesses cosigned size 3:
  witness.stagemole.eu, markovianprotocol.com/witness, staging.witness.transparency.goog/ring-any-bells (Ed25519 and
  ML-DSA), crawlcheck.io/witness, witness.navigli.sunlight.geomys.org, krabbel.ct.ipng.ch.
- witness.gdbsecurity.com answered `404: unknown log`: it does not follow v2 yet. One refusal makes the run exit 1,
  so it was taken out of the v2 list (the list with it: `/opt/histor-log-v2/witnesses.json.with-gdb-20261219`).
  Put it back when it knows the log.
- `histor-log-v2-witness-push.timer` enabled: every 30 minutes at :00 and :30, with the persistent budget of
  96 POST attempts per witness per rolling 24 hours (`/srv/histor-log-v2/witness-push/requests.sqlite`).

## Independent check

`cosigned-size3.note` is `/api/v1/log/checkpoint/cosigned` of the v2 service (loopback 9491) after the run. Each
witness's Ed25519 cosignature (`cosignature/v1`, timestamps 2026-12-19 13:03:41–44 UTC) was verified on the Mac
against the vkeys in `witnesses.json` with `cryptography`, separately from the push tool. The transparency.goog
ML-DSA line was verified only by the push tool.

## Short run: do the witnesses accept growth? (owner: «да, сделай короткий прогон в v2»)

Until then every push carried the same size-3 head, so no witness had yet checked a consistency proof from v2.

- 13:32 UTC `histor reobserve https://modelmarket.dev/mcp` (v2's only target): no change since 12-11, no new leaf.
- 13:33–13:40 UTC, in the v2 container: `HISTOR_CRAWL_LIMIT=30 python -m histor crawl` (run from
  `/root/histor-log-v2-shortrun-20261219` on histor-new). The registry was read in full (97,967 servers) and synced
  into v2's store; only the first 30 endpoints were dialled, one `tools/list` each, robots.txt honoured: 18 ok,
  6 robots-disallowed, 6 HTTP 401. Packages were not run (v2 has no sandbox). Tree 3 → 58, memory 67 MiB.
  Stats: `short-run-crawl-stats.json`. v2's own crawl and remote polling stay off (`HISTOR_CRAWL_INTERVAL_S=0`,
  `HISTOR_REMOTE_INTERVAL_S=0`).
- 14:00 UTC timer push: all six witnesses accepted the consistency proof 3 → 58 and cosigned size 58
  (`cosigned-size58.note`, root `dpZR80aYnR1aCP7lRm8C0PFmxfKBH5Gid3wHq1Df5tA=`). Each Ed25519 cosignature
  (timestamps 14:00:16–18 UTC) verified again on the Mac against `witnesses.json`; the ML-DSA line by the tool only.

## Old log: GDB Security off its witness list

GDB's operator refused to cosign the restored old log and offered to witness the successor. The daily resume probe
only drew `403 … permanently withheld`, so on 2026-12-19 GDB left `/etc/histor/witnesses.json` (previous file:
`witnesses.json.before-gdb-removed-20261219`) and `histor/deploy/witnesses.staging.json` (main 111014ba2). Its about
page says it reads the staging 10qps list with a 24 h refresh, so v2 should reach it by itself; check on 2026-12-20
and put it back into `/opt/histor-log-v2/witnesses.json` once it answers with a cosignature instead of 404. Take the
entry from `/etc/histor/witnesses.json.before-gdb-removed-20261219` with its `min_interval_s` 1500 and without the
`paused` field (the copy in `/opt/histor-log-v2/witnesses.json.with-gdb-20261219` lacks `min_interval_s`).

## Not done

The switch itself (`artifacts/histor-lineage-2026-12-13/README.md`, steps 1–7) still needs the owner's yes. Until
then v2 stays at size 58 and the pushes re-cosign that head.

## GDB back on v2

On 2026-12-20 at 01:20 UTC `witness.gdbsecurity.com/log-list` listed `logs.modelmarket.dev/log/v2+029c1018`. GDB's
entry from `/etc/histor/witnesses.json.before-gdb-removed-20261219` (with `min_interval_s`, without `paused`) was
appended to `/opt/histor-log-v2/witnesses.json`, now 7 witnesses (previous file:
`witnesses.json.before-gdb-readd-20261219`). One manual run of `histor-log-v2-witness-push.service` at 01:21 UTC
exited 0: GDB first answered that it already holds size 58, the second request returned a cosignature, and 8
cosignature lines were stored at size 58. GDB's line was checked on the Mac against its vkey
(`a1398f73`, Ed25519 over `cosignature/v1\ntime 1797729661\n` + checkpoint body): valid, timestamp 1797729661
(2026-12-20T01:21:01Z), size 58, same root as the public `logs.modelmarket.dev/log/v2/checkpoint`. The note is
`cosigned-with-gdb.note`.
