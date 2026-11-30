# Four observers beside HISTOR: the count of 2026-11-28

Owner, 28 Nov: «Да, пиши» (the summary of where the four observers and HISTOR differ). Article draft and figures:
`PromoMaterials/devto/observer-cross-checks-2026-11-28/` (not published).

- `reports/` — the published daily reports as copied from the HISTOR host on 28 Nov at 18:10Z
  (`/var/lib/histor-datasets/peers/`, the same files as https://histor.modelmarket.dev/datasets/peers/), without the
  raw inputs; `mtl-2026-11-28.json` and `scraperwatch/2026-11-28/` are from the rerun of 18:20–18:35Z.
- `recompute/` — every compared row (`rows.json.gz`, 6,081 rows of CrawlCheck's feed and list and the MCP Transparency
  Log's first day), the two read-only queries that were run against HISTOR's Postgres in chunks (`window_query.py`: the
  reads within 24 hours of each row; `nearest_query.py`: the nearest successful read on either side at any distance),
  their raw output, and the verdicts (`judge_window.py`, `judge_full.py` → `rejudged.json.gz`).
  `revision_readings.out` and `steady.json`: HISTOR's readings under the other protocol revision for the servers of the
  13 steady disagreements.
- `summarize.py` → `results.json`: every number in the article. `make_figures.py results.json OUT` draws the figures.
- `rejudged-2026-11-28.csv.gz`: one line per compared row with the published and the recomputed verdict.

## Numbers (as corrected 2026-11-28 20:30Z)

CrawlCheck's feed, 22 daily runs (7–28 Nov): 5,383 reads of 3,252 servers, each read counted once (nine reads came up
under two addresses of one listing; the later row of each is dropped, `recompute/other_address.md`). Both sides have a
digest for 4,297: 4,268 the same (99.33%), 29 different on 23 servers. HISTOR has no digest for 1,086: robots.txt 986,
failed reads 79, no read within 24 h 14, first read later 7.

Published by the daily run and not real: 13 `disagree` rows (11 judged against a truncated history, 2 earlier reads
set beside the listing's new address) and 172 `histor_no_digest` rows; 3 `histor_no_digest` rows were disagreements.

The 29: 9 between two different HISTOR reads; 5 on three servers whose list differs on every read; 4 read on 28 Nov
with no later HISTOR read yet; 11 steady. Of the steady ones:
- 5 are the server's list under the other protocol revision: stackerscan, saber, kariaa (HISTOR's own second reading)
  and dwelldelta (22 Nov), vellum (both read by hand on 28 Nov, `recompute/live_reads_2026-11-28.json`: dwelldelta
  changes `$schema` from the 2020-12 draft to draft-07, vellum adds "Limit: 7 per session." to one description);
- 4 are on servers whose two readings differ now, the day's lists not kept: dropyour, agent-concierge ×2, dwelldelta (12 Nov);
- 1 is a list HISTOR recorded 25 times from 18 to 29 Oct and not since: boncourant, read by CrawlCheck on 10 Nov;
- 1 is open: profitcollector, 12 Nov, 25 tools at CrawlCheck where HISTOR read 31 at 13:29Z and 19:58Z (the same 31
  under both revisions on 28 Nov).

MCP Transparency Log: 27 Nov part 42/58, 933 rows, 501 agree, 4 disagree; 28 Nov part 30/59, 915 rows, 434 agree, 26
disagree, 25 of them on gateway.pipeworx.io (its shared tools' descriptions state the catalogue size, "one of 7,839
tools across 2057 verified sources", which moved twice on 28 Nov). heldfast: 27 Nov 897 files, 427 agree (5,678 tools);
28 Nov 883 files, 459 agree (8,257 tools); 0 disagree on both days. ScraperWatch, 15 runs: 2,303 change records, 1,527
the same change in HISTOR, 272 partly, 336 not seen as that change (273 on gateway.pipeworx.io); 16 likely misses on
their side.

## Not checked

- What changes on the three servers whose list differs on every read.
- The open row (profitcollector): one read, no second look possible now.
- heldfast and the MCP Transparency Log have two days each; nothing is said about trends.
