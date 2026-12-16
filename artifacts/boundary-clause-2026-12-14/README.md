# Router boundary test: one "Not for …" clause on tool_list_cost (2026-12-14)

The question (Whats360, DEV, 2026-12-14): does Glimind's router read a "do not use for" clause, or does it only score
the text? Probe, phrasings and the clause were fixed before any edit in `../glimind-router-2026-12-04/boundary_probe.py`
(main c96cc6f5d).

## Baseline and what it allows

`readings/20261214T160729Z-boundary-baseline.json` (16:07 UTC, an hour after the parameter-examples roll, 0 errors):

| candidate | on-target listed | off-target listed |
|---|---|---|
| fx_rate | 2 of 4 | 0 of 4 |
| tool_list_cost | 3 of 4 (positions 3, 0, 2) | 0 of 4 |
| eori_check | 4 of 4 | 0 of 4 |

None of the three is listed for questions on the topic its clause excludes, so there is nothing for the clause to push
away. The test is decided only one way. If tool_list_cost becomes listed for an off-target question after the edit,
the router scores the clause's words: its negation is not read. If nothing moves, reading and no effect cannot be
told apart. tool_list_cost was chosen because its clause is closest in words to its off-target phrasings ("token count
of a document" against "counting the tokens of a prompt or a document"). If the router only scores, the pull should be
strongest there. Owner's choice, 2026-12-14 («да, tool_list_cost, запускай»).

## The edit

One clause appended to tool_list_cost's description, nothing else:

> Not for counting the tokens of a prompt or a document: it measures an MCP server's tool list.

Gateway tests 127 passed on a copy of main with the new `profiles.js`. (In this worktree, one test fails only because
`@aimarket/x402-cdp` is not installed in its `node_modules`.)

## Rollout

- Gateway (factory-vps): overlay of `profiles.js` on the running `okx-a2mcp:param-examples-20261214`
  (`expect.txt` pre `2cf047c4…` -> new `7bd2bf92…`), image `okx-a2mcp:boundary-clause-20261214` =
  `sha256:69d992925a3a…`; rolled 17:06:26 UTC, healthy. The previous container is kept stopped as
  `okx-a2mcp-security-prev-1797267952340271083`. The live `tools/list` of the security door ends tool_list_cost's
  description with the clause.
- Statement for mcp-security issued from the live door, signed on the apex host, valid, served bytes equal:
  `sha256:a15b06974940098ea93c3f5f9de2277112d6cf99e316b0db37f6089d5f825d89`.
- Registry: dev.modelmarket/mcp-security 1.0.9 published 17:07 UTC from
  `/opt/mcp-registry/entries-20261214-boundary/` and read back as the latest version with the new pointer.
  `deploy/mcp-registry/security/server.json` equals what was published.

Rollback (after the test, or at once if the tool starts being picked for prompt-token questions):
`python3 /root/boundary-clause-20261214/rollout_container.py okx-a2mcp --image okx-a2mcp:param-examples-20261214
--health http://127.0.0.1:9485/health`, then mcp-security 1.0.10 with a statement for the old list.

## Readings after

A move counts only if it holds across two readings a day apart (same rule as the wording rounds).
- 2026-12-14 18:09 UTC (`../glimind-router-2026-12-04/readings/20261214T180940Z-boundary-after-1h.json`, an hour
  after the roll, 0 errors): identical to the baseline, down to the third decimal of every relevance. tool_list_cost is
  still at 3 (0.731), 0 (0.891) and 2 (0.615) on target and not listed for any off-target phrasing; the controls are
  unchanged. Since the description changed and relevance follows text similarity, identical relevances mean the
  router has most likely not re-embedded the new text yet. This reading says nothing either way; the day-later one
  (scheduled for 2026-12-15 17:10 UTC) does.
- 2026-12-15 17:15 UTC (`../glimind-router-2026-12-04/readings/20261215T171506Z-boundary-day-later.json`, a day
  after the roll, 0 errors; the live door still ends tool_list_cost's description with the clause, checked by
  `tools/list` at 17:13 UTC): identical to the baseline and to the after-1h reading in all 24 rows, listed or not,
  position, the tool's own relevance and the top relevance, to the third decimal. tool_list_cost: on target 3 (0.731),
  0 (0.891), 2 (0.615), not listed for "context cost of connecting an MCP server"; off target not listed for any of the
  four token-counting phrasings. Controls fx_rate (2/4 on, 0/4 off) and eori_check (4/4 on, 0/4 off) unchanged.
  One detail decides how to read this: the router's answers already carry the new description text (with the clause)
  in the after-1h and day-later readings, while the baseline carried the old one. So the router refreshed the text it
  shows but not the vector it ranks by; a changed description with unchanged cosine scores is only possible if the
  embedding was computed earlier and kept. That matches Glimind support's answer of 2026-12-14 (category set once at
  first indexing, from name and description). Conclusion: nothing moved off target, so by the rule fixed before the
  edit, reading and no effect cannot be told apart; and here the cause is narrower: the router does not re-embed an
  updated description, so a description edit does not reach ranking at all. The test cannot be decided with this
  router without a re-index (for example a new tool name, or Glimind's claim/re-index route, if one exists). On-target
  results also did not change.
