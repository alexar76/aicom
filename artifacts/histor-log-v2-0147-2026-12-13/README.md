# HISTOR log v2 to 0.14.7, 2026-12-13

Owner: «Yes, upgrade v2» — before the Witness Network listing, while the successor carries no traffic.

The successor `logs.modelmarket.dev/log/v2` (compose project `histor-log-v2`, `/opt/histor-log-v2`) ran
`histor-log-v2:529254141` = the approved `e4d7fb83` build + `cosign_cli.py` of 529254141, i.e. HISTOR 0.14.4 without the
12-13 fixes. With crawls on it would have stalled like the main log on 12-13 (WAL gate on the insert LSN, minute pauses).
Its seven differing files were exactly the ones changed on 12-13 (`live.sha` = the main HISTOR's pre-change hashes;
`cosign_cli.py` already equal to main).

- 13:23:48 UTC `./v2.sh switch`: `histor-log-v2:0147-20261213` = `sha256:b7ada7f7…` (FROM the running tag, overlay
  `__init__ config crawler logbook pages remote_schedule service` of main). Only the `log` service was recreated; db,
  WAL standby and the head guard untouched. Health 0.14.7 on PostgreSQL, tree size 3, the public checkpoint byte for
  byte as before, WAL standby streaming with 0 bytes lag, no errors.
- Rollback: `./v2.sh rollback` in `/root/histor-log-v2-0147-20261213` (restores `HISTOR_IMAGE=histor-log-v2:529254141`).

Memory (owner: «сразу подними»): the `log` service's limit went 512m → 3072m at once, live with `docker update`
(no restart; swap 6 GiB) and in `compose.yml` on the host and in `histor/deploy/log-v2/compose.yml` (previous host file:
`compose.yml.before-mem` in the kit folder). The db stays at 512m. Consider `HISTOR_CRAWL_WORKERS` when crawls start.

Plan for the old log once v2 is listed and cosigned: freeze it (a final checkpoint cosigned by the witnesses, no new
entries, proofs served read-only), keep its backups, then remove its WAL standby after the final backup is verified.
