# Ready-to-paste tool-set lines for other publishers — step 2 of the first-publishers plan, 2026-11-28

Step 1 made our own dev.modelmarket entries declare their tool sets
(`artifacts/addon-declarations-2026-11-28`). Step 2 offers the same to publishers we already talk to: a block for
their next server.json, computed for them. The letters are in PromoMaterials/outreach/warm-circle-2026-11-28/
(nothing sent).

## What `lines.py` does

For each registry name in `CONTACTS`:
1. Reads the latest listing from the official registry (`/v0/servers/<name>/versions`, `isLatest`).
2. For every remote and every npm/PyPI package in it, reads HISTOR's record
   (`/api/v1/servers/<sha256(name\nendpoint)[:16]>`).
3. For a remote, reads `tools/list` live (protocol 2025-11-25, all pages) and digests it with the
   mcp-tool-set-digest/1 Python reference. A live value that differs from HISTOR's stops the run. Packages are
   not run; their value is HISTOR's sandbox read, with the package version HISTOR ran.
4. Builds `_meta["io.modelcontextprotocol.registry/publisher-provided"]["dev.modelmarket.histor/tool-sets"]`:
   - one set per distinct contract digest;
   - a `when` for each set when the listing has more than one.
5. Adds the block to the listing's own server.json and checks the result two ways:
   - with HISTOR's parser (`histor.declared.declared_tool_sets`): every set taken, nothing ignored;
   - with `mcp-publisher validate`.

```
histor/.venv/bin/python artifacts/warm-circle-lines-2026-11-28/lines.py
```

## Result, 2026-11-28 13:39–13:41 UTC (server clock checked: Mac = factory-vps = registry `Date`)

25 entries from six publishers. Every remote read live equals HISTOR on both digests. Every block parses and
validates.

| Contact | Entries | Sets (tools) |
|---|---|---|
| CrawlCheck | io.github.emmanuelorta/crawlcheck 1.2.7 | `HeyGlmd1…` (28) |
| AgentAvow | com.agentavow/agentavow-trust 0.6.5 | remote `+XdlxF09…` (8), PyPI 0.6.6 `7zIVW8wd…` (8) |
| AgentAvow | io.github.kenneives/design-token-bridge-mcp 1.0.2 | `dtXouGqc…` (9) |
| homouniversalis | 7 × /mcp/diamond (1.13.0) | `QVU4+ZAq…` (12) |
| homouniversalis | 6 × /mcp (1.5.2) | `XjNfOFJs…` (4) |
| Xinghua | 6 × io.github.zhaoxinghua09-cell/* (PyPI) | one set each (4, 8, 7, 4, 6, 7) |
| textokit | io.github.martinPisacreta/textokit-mcp 0.1.3 | remote `aZTCzBLk…` (23), npm 0.1.2 `2yYWqBmI…` (2) |
| Agent Embassy | pro.aemb/agent-embassy 1.0.3, io.github.tacticalnoot/agent-embassy 1.0.1 | `RPaO0z5R…` (33) |

Full values: `results/lines.json`. Each listing's server.json with the block: `results/<contact>/`.

Re-run 2026-11-28 15:39–15:40 UTC, after our four dev.modelmarket 1.0.1 entries went into the registry (13:29 UTC):
every value and registry version the same; only the read times changed. `results/` now holds that run. CrawlCheck's
`/api/v1/mcp/lock` at 15:42 UTC gave the same contract and extras digests.

Findings that went into the letters:

**AgentAvow.** One version lists a remote and a PyPI package that serve different definitions:
- all eight descriptions differ, and seven input schemas;
- only the remote has output schemas.

**textokit.** The remote lists 23 tools and the npm package 2.

**CrawlCheck.**
- The server's own version runs ahead of the registry's.
- Its lock endpoint now carries the read record we suggested on 22 Nov.

**Xinghua.** His `tool_count` and tool names in publisher metadata match HISTOR on every entry that has them.

## Not computed

These have no line, so no block was built for them:
- **io.github.Paraphern/rugsnare.** The listing starts the CLI without `mcp`, and HISTOR got the usage text and
  exit 0. A server.json with `packageArguments: [{type: positional, value: mcp}]` validates; the note to him
  suggests it.
- **io.mcp-hangar/hangar.** A gateway that refuses to start without a config. Its set depends on that config.
- **heldfast and the MCP Transparency Log.** Observers with no server in the registry.

## Before sending

Re-run `lines.py`. The letters quote the values and times of this run. A changed value means a changed letter.
