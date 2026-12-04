# ScraperWatch's 64 schema-change verdicts, set against HISTOR's record (1 December 2026)

ScraperWatch (https://scraperwatch.com) keeps a field-level change log of MCP servers and, for some input-schema
edits, a verdict on whether existing callers break (its file `f7-verdicts.csv`, 64 rows on 27 endpoint-days, sent to
us on 1 December 2026). This folder records one outside check of those rows: did HISTOR record the same edit?

**Method.** For each row, HISTOR's change records of that server (`/api/v1/servers/<id>`; for servers with more than
20 changes `/api/v1/changes?after=0&watch=<id>`) within two days of ScraperWatch's log day. A row is "input schema
change recorded" when HISTOR has a change of that tool's `inputSchema` and the arguments ScraperWatch's reason names
are in it as described: removed, added, or newly required (matched by the names in backticks; six rows without names
compared by eye). HISTOR's time is when it first read the new list, usually the day before the log day. Re-checked on
1 December 2026 against the public API: every one of the 56 rows names a HISTOR change that modifies (or adds /
removes) that tool with an `inputSchema` difference.

**Result.**

| | rows | endpoint-days |
|---|---|---|
| input schema change recorded | 56 | 24 |
| no record to compare | 8 | 3 endpoints |

The 8: dchub.cloud/mcp/claude (5 rows; HISTOR has no read of it after 15 November), mcp.astroway.info/mcp/human-design
(1 row; HISTOR's reads have failed with a protocol error since 1 November), prediction.mcp.chainaware.ai/sse (2 rows;
HISTOR has never read it).

**Not checked.** ScraperWatch's judgement itself (whether a caller breaks). This confirms the schemas before and
after, not the verdict. The `scraperwatch_result` column is ScraperWatch's, copied as given.

**Columns** of `results/scraperwatch-f7-histor-check.csv`: `day` (ScraperWatch's log day), `endpoint`, `tool`,
`scraperwatch_result`, `histor` (the outcome above), `histor_change_ids` (open one at
`https://histor.modelmarket.dev/api/v1/changes/<id>`), `histor_observed_at`, `note`.
A server's whole list of changes, oldest first: `https://histor.modelmarket.dev/api/v1/changes?after=0&watch=<server id>`.

Related: the four-observers comparison, https://modelmarket.dev/blog/four-observers-of-mcp-tool-lists-compared-daily-29-real-disagreements-and-13-our-own-check-invented/
and the daily comparison with ScraperWatch's log, https://histor.modelmarket.dev/datasets/peers/scraperwatch/
