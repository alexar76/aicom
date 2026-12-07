# HISTOR 0.14.2 in production: labelsAt (2026-12-07)

Switched 2026-12-07 06:13 UTC on the HISTOR host, as soon as the nightly crawl (run 542118, from 2026-12-06 19:20Z)
and a `remote` run had finished. MOMUS was rebound to the new image right after.

| | image |
|---|---|
| live | `histor-histor:0142-labelsat-20261207`, `sha256:2d1a072f380e…` |
| rollback | `histor-histor:pre-0142-labelsat-20261207` = the previous production image `sha256:8d65b7c87b4f…` (vet402 delivery links), `/root/histor-0142-labelsat-20261207/histor.sh rollback` on the host |

The image is the production image with the six runtime files that differed from main overlaid (`histor.sh build`
checked the production hashes first): `app.py` and `store.py` (labelsAt), `__init__.py` (0.14.2), `__main__.py` and
the new `sarif_export.py` (`histor sarif`, in main since 2026-12-05), and `digest_xcheck.py` (peer cross-checks prefer
comparable protocol revisions, 2022de733, in main since 2026-12-05). After the switch, production equals main for the
`histor/` package.

Why labelsAt was missing, and the same comparison made by another session at about 04:30 UTC:
`artifacts/histor-labelsat-2026-12-07/README.md`. That session's kit did not switch; its image
`histor-histor:labelsat-20261207` (`fa243b2e…`) is still on the host, unused (removal is the owner's call). This roll is
the one that switched.

Not carried: the scanner. Production still runs `scanner/scan.mjs` 33089e30 while main has 9486d549 (eb90f3bf3, the
ruleset's `code` field). It changes nothing until WARDEN 0.43.0; it goes in with the HISTOR roll that brings 0.43.0.
This comparison covered the `histor/` package only. Rolled the same morning at 07:05 UTC: `../histor-scanner-2026-12-07/`.

## Checks

- `histor.sh switch`: health ok on Postgres, and `/api/v1/servers/a5dc1bbcd9111e97?at=2026-12-04T17:00:00Z` answers
  `labelsAt.atOrBefore` = the labels of the read at 2026-12-04T16:40:24Z (change 274530). Restarts 0.
- Public, after the switch: the same query through https://histor.modelmarket.dev gives the observation and continuity
  labels of 16:40:24Z and `after` = the continuity label of 2026-12-05T00:27:12Z; `/health` reports version 0.14.2.
- `artifacts/amep-worked-example-2026-12-04/pair_in_label.py --server ccbc458711f6a91d --at 2026-12-06T12:00:00Z
  proje_getir 076cccdf… 3fd38dc4…` against live HISTOR picks `urn:uuid:bea1d2c6-…` (the read at 06:18:50Z, 5 h 41 min
  before) and answers found (exit 0).
- MOMUS: `scripts/ops/histor-momus/rebind.sh` → bound `sha256:2d1a072f380e…` (rebound).

## Peer cross-checks: memory limit (same morning)

`histor-peers.service` had failed on 2026-12-06 12:10 UTC: the kernel OOM-killed the digest check of CrawlCheck's feed
at its 256 MB container limit (254 MB resident), the first run after `digest_xcheck.py` changed on the host
(2026-12-05 20:55Z). `histor/deploy/peers_check.sh` now gives the `digest` and `fingerprints` runs 1 GB (the
`field-diff` runs had 2 GB already); installed as `/usr/local/sbin/histor-peers` (previous copy
`/root/histor-peers-prev-20261207`). Manual run `histor-peers --peer crawlcheck`, 06:16–06:35 UTC: exit 0, no OOM; feed 874 rows (638 agree, 40 disagree,
187 HISTOR has no digest, 7 not listed, 2 agree on another revision), list 30 rows (29 agree); reports in
`/var/lib/histor-datasets/peers/crawlcheck/2026-12-07/`. The 40 disagreements (14, 21 and 25 on 5, 4 and 3 December) are
spread over 26 servers (the most, 6, on io.github.hpower2/iafri-x402), and some CrawlCheck reads are from 06:05Z, just
after HISTOR's crawl: an off-schedule run. Whether the new revision preference moves the count is for the scheduled
12:00 UTC run to show, not this one.

The six overlaid files are main's (`git show main:histor/histor/<file>`), so the kit keeps only `histor.sh`.
