# Registry entries that list their tools in publisher metadata, against what HISTOR read (2026-11-28)

Step 4 of the plan "first publishers with a digest" (`PromoMaterials/outreach/first-publishers-2026-11-28.md`):
the publishers who already write `_meta["io.modelcontextprotocol.registry/publisher-provided"]` know the mechanism,
so a digest is one more field for them. This measures who they are and what they write about tools.

**Source.** HISTOR's PostgreSQL, read-only (`export.sql`), export 2026-11-28 20:22:52 UTC: the official registry's
latest active entries as HISTOR mirrors them (`registry_entries`, last sync 20:13 UTC), HISTOR's targets for the same
server name, and the tool list HISTOR last read from each (remote endpoint, or the package in HISTOR's sandbox).
`compare.py results/export.jsonl` writes `results/summary.json` and `results/entries.csv`. The export itself
(10 MB, the served tool lists) is not kept in the repository; rerun `export.sql` to repeat.

## Numbers

- Latest active entries with any publisher-provided metadata: **2,800**, from **1,738** namespaces (declaredlist.com
  counted 2,728 in its pass of 2026-11-22).
- Most common keys: `tools` 516 entries (398 namespaces), `categories` 309, `publisher` 278, `pricing` 252,
  `authentication` 251, `documentation` 243, `keywords` 212, `tool` 210 (209 of them the string `"mcp-publisher"`),
  `x402` 135.
- Entries whose metadata says something about their tools (`tools`, `tool_count`/`toolCount`, or a HISTOR tool-sets
  block): **576** from 455 namespaces.
  - A list of tool names (strings, or objects with `name`, often with a price): **465** entries, 359 namespaces;
    409 have a remote endpoint, 56 are packages only.
  - A count only: 92. Another shape (grouping objects, prose): 18. HISTOR's own block only: 1 (`com.rtlpdf/arabic-pdf`).
- Of the 465 name lists, HISTOR has a read for **290** (200 namespaces; 248 remote, 42 packages):

  | Names in metadata vs served | Entries |
  |---|---|
  | equal | 210 |
  | the server serves more | 53 |
  | the metadata lists more | 9 |
  | some added, some missing | 10 |
  | no name in common | 8 |

  210 equal lists come from 137 namespaces; the 80 that differ from 70. Where the server serves more, the median is
  two tools more. 173 name lists have targets HISTOR has not read (auth, failures, packages that do not start in the
  sandbox), 2 have no target.
- Count only, with a read: 34 equal, 28 different.

## Reading it

- A name list is the publisher's own description, written by hand or by a build step. In about one case in four
  (80 of 290) it no longer names what the server serves, mostly because tools were added after it was written.
  A digest computed in the publish step from the server itself cannot fall behind that way; that is what
  `histor declare` does (`histor/histor/declare_cli.py`, docs/api.md "Declaring tool sets").
- 137 namespaces list exactly the names the server serves. For them a digest is the same set in one checkable field.

## Limits

- Names only: the metadata lists rarely carry descriptions or schemas, so equal names do not mean equal definitions.
- When a server name has several targets (remote and package, or several endpoints), the entry is compared with the
  one that agrees best.
- The entry and HISTOR's read are from different times: a list written for an older release and a server that has
  since grown are counted as "the server serves more", which is what a client would meet today.
- HISTOR reads without credentials; a list that includes tools only an authenticated caller gets counts as different.
