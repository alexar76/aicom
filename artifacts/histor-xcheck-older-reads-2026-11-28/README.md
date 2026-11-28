# HISTOR cross-checks: older reads, retries, the unit's time limit — rollout record, 2026-11-28

Owner, 28 Nov, on the daily comparison that was stopped at its 30th minute: «ну наверное надо решить? сделай по
максимуму», then «да» to raising the limit and running the missed observers again.

## What was wrong

1. `histor-peers.service` had `TimeoutStartSec=1800`. With four observers a run takes about 55 minutes. On 28 Nov the
   run started 12:04:14Z, finished CrawlCheck at 12:17, lost the MCP Transparency Log comparison at 12:22:59Z to a
   connection reset (the app was being recreated for the ML-DSA-44 rollout of that hour) and was killed by systemd at
   12:34:14Z inside heldfast's part. ScraperWatch never ran.
2. The digest comparison judged every row against `GET /api/v1/servers/<id>`, which returns the newest 400 reads
   (100 runs). CrawlCheck's feed also carries the list before each change with its own read time, up to weeks old:
   1,156 of 5,392 rows from 7 to 28 Nov were more than eight days old when first compared. For a server read every
   half hour the page no longer reached them. Recomputed from the database (`artifacts/observer-cross-checks-2026-11-28`):
   11 published `disagree` rows and 172 `histor_no_digest` rows were reads HISTOR had agreed with; 3 `histor_no_digest`
   rows were real disagreements.
3. Listing heldfast's feed takes three GitHub API requests. An address without a token gets 60 an hour, and this
   host's address is also the exit of the owner's Mac VPN, so other sessions' GitHub reads use the same hour. The
   rerun at 18:35Z got `403 rate limit exceeded`.

## What changed (aicom b03743bb8, 8f1eddc10 and the commit with this record)

- `GET /api/v1/servers/<id>?at=<RFC 3339>`: `{server, timelineAt, timeline}` built from up to 200 reads on each side of
  the moment (`Store.history_around`). 422 for a time without a zone or unreadable, 404 for an unknown server.
- `histor/digest_xcheck.py`: a row whose window starts before the oldest read of a full page is judged against the
  `?at=` form; against a HISTOR without it the row gets the verdict `histor_out_of_reach`. Requests are retried after
  2, 10, 30 and 60 s on connection failures and 502/503/504, and a rate limit that the answer states is waited out
  (up to 65 min, twice). `histor/fingerprint_xcheck.py` uses the same request helper.
- `deploy/histor-peers.service`: `TimeoutStartSec=10800`. `deploy/peers_check.sh`: the field-level check runs first.
- Tests: 2,102 pass on SQLite and PostgreSQL 18 (1,758 on SQLite alone); ruff clean.

## What is live

| When (UTC) | What |
|---|---|
| 18:19:32 | unit and script installed (first with 7200 s), previous copies in `/root/histor-peers-timeout-20261128/prev/`; rerun of ScraperWatch, MTL and heldfast started as `histor-peers-rerun-20261128` |
| 18:20:54 | ScraperWatch 2026-11-28 published |
| 18:35:44 | MCP Transparency Log 2026-11-28 published (915 rows: 434 agree, 26 disagree, 25 of them on gateway.pipeworx.io); heldfast refused by GitHub's rate limit |
| 18:47:18–18:48:43 | first switch to `histor-histor:xcheck-older-20261128` rolled itself back: the app was fine, the kit's check of the `?at=` answer expected the timeline to begin in November and it begins on 2026-09-23 |
| 18:49:07–18:50:09 | switch with the corrected check: SWITCH-OK. Image `sha256:9d3485beb06502e0788e49677b2e1b3267214acaccd754c3283bb2da08fdcff9`, FROM `sha256:73a39271…` (`latest` before), four files; `/opt/histor/histor` updated |
| 18:50:33 | unit with 10800 s installed; rerun of CrawlCheck and heldfast on the new code started as `histor-peers-rerun2-20261128` |
| 19:01:28 | CrawlCheck 2026-11-28 published again by the new code: 847 rows, 667 agree, 16 disagree, 155 no digest. Row by row against the recomputation from the database (738 rows in both): every verdict equal; 5 rows that the 12:17Z run had as `disagree` and 30 it had as `histor_no_digest` are now `agree` |
| 19:14:27 | heldfast 2026-11-28 published by the same rerun: part 49/49, 883 files, 459 agree (8,257 tools), 0 disagree; GitHub's listing answered without a wait. All four observers have a result for 28 Nov |
| 18:51 | image copied to admin-vps, `skopos-warden-quality rebind sha256:9d3485be…`; `/var/lib/momus-quality/live-image.json` names it |

Checked after the switch: 13 routes 200; `?at=2026-11-08T00:00:00Z` on a server read every half hour returns 7 runs from
2026-09-23 to 2026-11-12; `?at=yesterday` and a time without a zone give 422; the ML-DSA-44 key file is in place and
the checkpoint carries both log lines, both verifying; the vendored scanner is 0.39.0 as before. From outside (via
factory-vps): `/api/v1/servers/094e15a2e4c4abcd?at=2026-11-08T05:24:00Z` returns the run of 257 reads that covers
that moment.

## Rollback

- App: on the HISTOR host `/root/histor-xcheck-older-20261128/switch.sh rollback` (image `73a39271…`, the four files in
  `/opt/histor/histor` restored), then on admin-vps
  `skopos-warden-quality rebind sha256:ff8a4522e025f7a33a5b9b9bbde6e76222018e2bc73cbb0df9663bdeffa51262`.
  No database step: nothing was migrated or written.
- Unit and script: copy `/root/histor-peers-timeout-20261128/prev/histor-peers` to `/usr/local/sbin/histor-peers` and
  `prev/histor-peers.service` to `/etc/systemd/system/`, then `systemctl daemon-reload`.

## Left as it is

- The daily folders of 7 to 27 Nov keep the verdicts they were published with. The recomputed verdict of every row
  is `artifacts/observer-cross-checks-2026-11-28/rejudged-2026-11-28.csv.gz`.
- The cause of the shared GitHub budget (this Mac's traffic leaves through the HISTOR host) is not changed; the run
  now waits for the hour to end.
