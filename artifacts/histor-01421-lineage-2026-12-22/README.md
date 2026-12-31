# HISTOR 0.14.21 on log v2: a server's history across the switch · 22 December 2026 UTC

Owner: «если можно исправляем», «выкатывай на прод и проверяй что все в полной мере отдается».

## Why

Emmanuel (CrawlCheck) wrote on 21 December that HISTOR's history seemed to restart on 20 December at about 16:34 UTC.
That day's cross-check of CrawlCheck's feed (`/datasets/peers/crawlcheck/2026-12-21/`) showed 46 disagreements and
510 rows with no HISTOR reading, and their own server showed `firstPinned` on 20 December. Cause: log v2 started its
own history at the switch. Its `firstPinned`, `unchangedSince` and `changes` began then, and the cross-check
(`histor/digest_xcheck.py`, run by histor-peers) judged reads from before the switch against v2's timeline alone. The
original log's history was never lost. It is frozen at 5,503,829 and served under `/log/`.

## What changed (main, HISTOR 0.14.21)

- Migration 028 `predecessor_servers`. `histor lineage import-predecessor-servers` imports, once, the original's
  per-server record from its signed final snapshot of 2026-12-20. It checks the manifest's Ed25519 signature under
  the original log's did:key, that the manifest names v2's origin as successor, and the sha256 of `servers.jsonl.gz`.
- `histor.lineage_view`. The server list and record, `/check`'s `observed` and the subregistry's `observed` block
  give `firstPinned`, `unchangedSince` and `changes` across both logs. `thisLog` holds v2's own values. The record's
  `predecessor` gives the original's values beside its link. No existing field changes shape.
- `digest_xcheck`: a read from before v2's first one is judged against the original's timeline
  (`predecessor.record?at=`).

## Rollout

| Step | UTC | Result |
|---|---|---|
| build | 04:16 | `histor-log-v2:01421-20261222` `sha256:2bec6f26…` FROM 0.14.20 `histor-log-v2:01420-20261222` (`e921e404…`, session "concent" at 04:02, running files = main, checked by `live.sha`) plus ten files (`new.sha`) |
| switch | 04:18:54 | healthy, 0.14.21, checkpoint 205,212 → 205,212, migration 028 applied |
| import | 04:20 | dry run, then for real: 78,546 servers (those the original ever pinned), tree head 5,503,829; temporary folder on the data bind removed |
| xcheck | 04:22 | `/opt/histor/histor/digest_xcheck.py` (histor-peers' `HISTOR_PEERS_DIGEST_MODULE`) replaced. Previous: `2022de733` of 5 Dec, kept as `digest_xcheck.py.before`. New: main's, which also carries the `histor_robots` verdict of `d8a015134` (9 Dec) that had not reached the host |
| MOMUS | 04:23 | `rebind.sh` with `HISTOR_CONTAINER=histor-log-v2-log-1`: bound `2bec6f26…` (was `e921e404…`) |

Rollback: `./v2.sh rollback` (image back to 01420; the imported table is then unused), `./v2.sh rollback-xcheck`.

## Checks

- Tests: 2,360 passed, 9 skipped on SQLite and PostgreSQL 18. Ruff clean. New tests: the import and its four
  refusals, the API across the switch, the view's rules, and the cross-check following the predecessor.
- Live, CrawlCheck's server `5a5b50f1ee6c3444`: firstPinned 2026-10-10T16:20:03Z, unchangedSince
  2026-12-16T07:19:56Z, changes 17, badge "changed 2026-12-16". All the same as the original log's own record. The
  same values come from the list, `/check` and the subregistry; `thisLog` gives 2026-12-20T17:00:55Z.
- Across v2's database (04:30 UTC): 44,549 servers pinned by v2, 43,266 of them also in the original. 38,814 hold
  the original's last set, so their history continues unchanged. 353 hold another set and recorded no change in v2,
  so changes = the original's + 1. Checked on com.framekeep/public and com.nomads/mcp: the tool descriptions really
  changed. 4,109 changed in v2 since, so changes = the original's + v2's. 35,280 servers the original pinned are not
  yet pinned by v2 (mostly unreadable now: 401, robots.txt). They show the original's firstPinned and unchangedSince
  with no current digest; the original's last digest and its time are under `predecessor` in the record. In a sample
  of 25 servers from the list, firstPinned equalled the original's own record in all 25.
- Cross-check rerun on CrawlCheck's feed of 21 December with the new module against live v2: agree 231 → 525,
  histor_no_digest 510 → 14, disagree 46 → 29 (28 on 20 December, before the fix), histor_robots 223 (that verdict
  is new on the host).
- Routes `/`, `/s/<id>`, `/badge/<id>.svg`, `/api/v1/stats`, `/api/v1/changes`, `?at=`, `/zh`: 200 in 0.2 to 0.9 s.
  List page of 200 rows: 0.94 s. v2: 0 restarts, no tracebacks. Alerter: nothing new.

## Still needs the original instance

The summary fields no longer read the original log. The pre-switch timelines, changes, labels and proofs still come
from it: `/log/api/v1/servers/<id>`, change ids of up to six digits, old cursors, and the cross-check's
`predecessor.record`. Keep `histor-histor-1` and its PostgreSQL running and reachable under `/log/`. It also serves the
witness and the receipts log.
