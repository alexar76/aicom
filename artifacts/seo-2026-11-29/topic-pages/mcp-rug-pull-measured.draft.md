<!-- DRAFT for the owner's approval (SEO plan 2026-11-29, point 4). Not published. Target queries: "MCP rug pull",
"MCP rug pull detection", "MCP tool definition changed". Destination after approval: modelmarket.dev/blog (with a cover,
the chart below, alt text) and DEV with canonical to the blog, per AGENTS.md "Blog and DEV.to editorial standard".
All numbers: HISTOR public API, window 2026-11-22T18:11Z .. 2026-11-29T18:11Z, script data/rugpull7d.py, raw rows on factory-vps
/root/seo-2026-11-29/changes-7d.json.gz. -->

# 4,282 MCP servers changed a tool description last week without changing their version

An MCP rug pull is a server that passes your review with one set of tool descriptions and later serves another.
Your client does not ask again: MCP has no rule that a changed description must come with a new version, and most
clients cache the approval, not the text. So the useful question is not whether this can happen, but how often servers
actually change what they tell the model, and how often the version stays the same when they do.

HISTOR keeps a signed log of the `tools/list` answers of every remote server in the official MCP registry and of the
npm and PyPI MCP packages it can start in a sandbox: 62,228 servers with a tool set on record on 29 November 2026.
We counted one week of its change records.

## What one week looks like

Between 22 and 29 November 2026 (UTC), HISTOR recorded 47,934 changes to tool definitions on 7,496 servers.

| What changed | Changes | Servers |
|---|---|---|
| Any field of any tool | 47,934 | 7,496 |
| A tool `description` | 38,063 | 5,973 |
| A tool `description`, and the server reported the same `serverInfo.version` before and after | 35,329 | 4,282 |
| A tool added or removed | 6,124 | — |
| A new outside address (host, e-mail, IP) appeared in a definition | 863 | — |

The server's version was known on both sides for 37,929 of the 38,063 description edits; 35,329 of them (93%) kept it.

## Most of it is not an attack

Of the 4,282 servers that edited a description at an unchanged version:

- 2,014 did it seven or more times in the week. These are mostly descriptions that carry live data: a counter, a
  date, a price, a list of available regions. HISTOR records them because the model reads them, but they are churn,
  not a switch from a safe text to a malicious one.
- 608 did it two to six times.
- 1,660 did it exactly once.

The once-in-a-week group is where a rug pull would hide: one quiet edit, same version, after users approved the
server. Most of these edits are ordinary maintenance (a typo, a clearer parameter note). A version number cannot tell
the two apart; only the text can.

## How to catch it on your side

Pin what you approved and compare what you get now. Three ways, from least to most setup:

1. Paste the old and the new `tools/list` into the [MCP rug-pull diff](https://modelmarket.dev/tools/mcp-diff): it
   shows every changed field, tool by tool.
2. Ask HISTOR whether it saw the same set at that endpoint, and since when:

   ```bash
   curl -s "https://histor.modelmarket.dev/api/v1/check?endpoint=https://www.stackerscan.com/mcp"
   ```

   The answer is signed and carries `observed.toolSetDigest`, `firstPinned`, `unchangedSince`, `observations` and
   `changes` (on 29 Nov: 6 tools, unchanged since 7 Nov, 2 changes on record since 23 Sep).
3. Put [WARDEN](https://github.com/alexar76/warden) between the client and the server: it pins the tool set on first
   contact and refuses the call when the set moves, until someone approves the new one.

## Limits of these numbers

- HISTOR sees what a server answers to its crawler. A server that shows different text to different clients is
  visible only where someone compares (the `/check` endpoint exists for that).
- "Same version" means the `serverInfo.version` the server reported; many servers never change it at all.
- One week; the counts move with the registry's growth and with a few high-churn publishers.
- Annotation-only changes are tracked in a separate digest and are not in this table.

Data: HISTOR public API, 22–29 Nov 2026. Script: aicom `artifacts/seo-2026-11-29/data/rugpull7d.py`; raw rows (31 MB) on factory-vps `/root/seo-2026-11-29/changes-7d.json.gz`. The full
dataset with weekly snapshots: [histor.modelmarket.dev/datasets/](https://histor.modelmarket.dev/datasets/).

---

<!-- Further topic pages (outlines, for approval):
2. "MCP tool poisoning scanner": the /tools/warden-scan page exists (624 words, title fits the query). Missing: a
   measured page — WARDEN pattern hits across HISTOR's 62k servers (block tier 1,270, advise-only 22,346 from
   /api/v1/stats) with examples by class. Draft after approval of this one.
3. "MCP tool list token cost": /tools/tool-list-cost exists (686 words). Missing: a ranking of the heaviest tool lists
   in the registry by tokens (HISTOR has the tool sets) — a data table people link to.
4. "MCP servers dataset": /datasets/ exists with Dataset markup. Title could carry the query words
   ("MCP servers dataset: 62k tool definitions and their changes, weekly"); and a link from the arXiv MCP dataset
   discussion only where invited. -->
