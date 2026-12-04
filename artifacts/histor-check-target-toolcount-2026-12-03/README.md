# HISTOR /check: target.toolCount — rollout 2026-12-03

Why: minia2a.uk (an x402 marketplace) runs a page built on this API, `minia2a.uk/mcp-tool-check.html`: a visitor
types an endpoint, the browser asks `GET /api/v1/check?endpoint=…` and the page shows name, status, the scanner's
findings and, if present, the tool count. Its script reads the count as `target.toolCount`. The answer has carried
it as `observed.toolCount` since the first version (2026-09-23) and never in `target`, so their page showed no
"tools" row (noted 2026-11-24, still so in the outside-signals sweep of 2026-12-03). The other eight fields the page
reads (`match`, `note`, `query.endpoint`, `observed.lastObserved`, `patternScan`, `target.name`, `target.lastStatus`,
`target.page`) were already there.

Change (aicom main c0684cdf8, `histor/check.py`): `target.toolCount` is given whenever HISTOR holds a tool set for
the server, with the value of `observed.toolCount`, which stays. A listed server with no tool set has neither.
`docs/api*.md` show both in the example. Test `test_check_gives_the_tool_count_among_the_target_facts_too` (GET and
POST, signature, and the absent case); it fails on the old `check.py`. Full suite: 1,794 passed, 367 skipped.

Rollout: overlay of `check.py` on image 12301d60 (registry-after-sync-20261203). Tests in the new image
(`tests/test_app.py -k check`): 18 passed, 18 skipped. Switched 11:22 UTC, image ab98c76e, tag
`histor-histor:check-target-toolcount-20261203` (`switch.log`).

Checked after, from outside: `/api/v1/check` for `homouniversalis.ai/mcp` (4), `/mcp/diamond` (13) and
`io.github.alexar76/histor` (3) gives the same number in both places, the answer's signature verifies with the
issuer's key, CORS is `*`. By the page's own script (`target.toolCount !== undefined && !== null`) the row now
shows. Their page was not opened and submitted in a browser. `check.py`, `crawler.py`, `service.py` and
`revision_monitor.py` in the container equal main; the batched listing and `inspect_index` are in place.

Rollback: `/root/histor-check-target-toolcount-20261203/switch.sh rollback` (back to 12301d60); `check.py` of
`/opt/histor/histor/` as it was is in `opt-prev/` there.
