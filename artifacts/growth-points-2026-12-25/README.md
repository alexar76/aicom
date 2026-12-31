# Growth points of 25 December 2026: what was changed in code

Owner, 25 December: «Точки роста — делай которые ты». Source of the list: the outside-signals report of the same day
(`PromoMaterials/outreach/outside-signals-2026-12-25.md`, rows 2, 3, 8 and 9 of its table). Everything below is in
`main`. HISTOR 0.14.30 went out on 25 December 08:40 UTC and the nginx rule at 10:11–10:18 UTC (owner's word); the other rolls wait for theirs.

## 1. A tool list is not refused for its number of pages (WARDEN 0.44.0 unreleased, HISTOR 0.14.30)

Remark in modelcontextprotocol/python-sdk#3907 (25 December): a limit on the number of pages fails a correct server
with a long list paged small. Ours were 32 pages (WARDEN), 50 (HISTOR's reader, `histor tool-cost`, the baseline
client) and 64 (the sandbox observer).

- A page that carries tools is bounded by what was already there: the tool budget, the byte budget, unique names
  (WARDEN), the deadline. A page without a tool counts against `MAX_EMPTY_PAGES = 20`.
- `clients/python/histor_baseline.py` had no tool budget and took an empty cursor for the end of the list. It now
  refuses a list of more than 5,000 tools and an empty, repeated or non-string cursor.
- The sandbox observer and `tool-cost` refuse a cursor that comes back.
- Rows now covered by tests: 25 non-empty pages pass; 60 (70 in the sandbox) one-tool pages pass; 21 empty pages with
  fresh cursors are refused; 20 empty pages among full ones are tolerated.

Files: `warden/src/tool-list.ts`, `warden/docs/gates*.md`, `histor/histor/mcpclient.py`, `histor/histor/toolcost_cli.py`,
`histor/clients/python/histor_baseline.py`, `histor/sandbox/histor_observe.py`, and their tests.

## 2. A HISTOR server page tells the whole history (HISTOR 0.14.30)

`/s/<id>` without scripts, and its description (what a link preview shows), counted from the switch to the second log
on 20 December. Checked live on 25 December: `/s/d841733cf3760f78` said "8 changes on record since 2026-12-20" while
`/api/v1/servers/d841733cf3760f78` gave 29 changes in the earlier log since 5 December. The page now reads the two
logs together (`lineage_view.merged`, as the API does) and adds one line with what the earlier log holds and a link
to its record, in five languages.

Why it matters: the access log of 12–25 December shows `HatchFeed/1.0 (+https://agent.meta.ai; link preview)` taking
these pages 116 to 773 times a day, and Claude Code users reading HISTOR from 10 networks on 24 December.

Left out on purpose:
- The publisher's own description is not put into the preview text. It is the publisher's text, and in a preview it
  would read as HISTOR's statement about the server.
- A picture per server. It needs an image renderer in the live container; not done.

Files: `histor/histor/app.py`, `histor/histor/server_page_text.py`, `histor/tests/test_successor_instance.py`.

## 3. Every parameter of the hub's MCP tools is described (hub 3.26.9, MCP server 1.4.1)

BOTERNITY scored the hub 30 of 40 on tool definitions. Counted on the live `tools/list` on 25 December: 23 of 54
parameters had no description (`payment_channel`, `payment_channel_secret`, `payment_authorization` of
`market_invoke`, and every argument of the six `pipeline_*` tools). All 54 are described now, and so are the fields
of a graph step. `tests/test_mcp_gateway.py::test_every_tool_parameter_is_described` keeps it so. The MCP server's own
version goes from 1.4.0 to 1.4.1, because its tool definitions changed.

Left out on purpose: `outputSchema`. A tool that declares one has to return structured content that fits it, and the
hub's tools return text. Declaring it alone would make validating clients refuse the answers.

Files: `aimarket-hub/aimarket_hub/mcp_gateway.py`, `pipeline_provider.py`, `pipeline_refunds.py`, `studio_paid.py`,
`api_models.py`, `static/well-known/mcp/server-card.json`.

## 4. Hidden paths answer 404 on single-page hosts (nginx templates)

On 25 December `magic-ai-factory.com`, `oracles.`, `use.` and `warden.modelmarket.dev` answered `/.env.local`,
`/.pypirc` and `/.git/HEAD` with their home page and a 200 (a single-page fallback, or the app's catch-all). The
content was the home page each time: nothing leaked. Scanners record a 200 on such a name as an exposed file.

- New snippet `deploy/nginx/snippets/hidden-paths.conf`: a path with a segment that begins with a dot is 404, except
  `/.well-known/`.
- `seo-crawl-defaults.conf` includes it, so the 17 single-page hosts that include that file get the rule; the two
  `magic-ai-factory.com` templates include it directly.
- Tried in a throwaway nginx container on the Mac with a single-page site: `/.env` (a real file in the root),
  `/.git/HEAD`, `/app/.env` → 404; `/.well-known/agent-card.json`, `/robots.txt`, `/` → 200; `nginx -t` passes.

Not changed, and why:
- An ordinary address that does not exist still gets the home page with a 200 on these hosts. That is how a
  single-page site routes; turning it into 404 needs each app's list of routes.
- `https://warden.modelmarket.dev/versions/latest`, which the signals collector lists as an address outsiders fetch,
  is answered only by that fallback: it returns the home page, there is no such file. Left for the owner to decide.

## Tests

Run on the tree rebased onto `main` of 25 December (after the other sessions' hub 3.26.8 and WARDEN 0.44.0 commits).

- WARDEN: `npx vitest run` — 107 files, 2,846 tests passed; `tsc --noEmit` clean.
- HISTOR: the six changed test files, 483 passed and 98 skipped (the PostgreSQL halves, no `HISTOR_TEST_DATABASE_URL`);
  the full suite passed before the rebase.
- Hub: full suite, 4,802 passed, 56 skipped, in 10 min 51 s.
- nginx: `tests/test_nginx_hidden_paths.py` and `tests/test_edge_security_headers.py`, 54 passed.

A first full hub run ended with 4,380 `FileNotFoundError` at fixture setup: several sessions ran pytest at once and
share `$TMPDIR/pytest-of-<user>`, where each run rotates old folders away. The run above used its own `--basetemp`.

## Rolls that wait for the owner's word

| What | Where | Notes |
|---|---|---|
| HISTOR 0.14.30 | histor-new | **rolled out 25 December 08:40 UTC**, record `artifacts/histor-01430-whole-history-2026-12-25/README.md`; the sandbox images are still a separate roll |
| Hub 3.26.9 | six hubs | it sits on top of 3.26.8 (another session's ten fixes of the same day, not rolled either): one roll carries both; push `main` before the roll; right after the per-minute payout on factory-vps; HISTOR and other observers will record the definition change |
| nginx snippet | factory-vps, competing-lab, admin-vps | **rolled out 25 December 10:11–10:18 UTC**, record `artifacts/nginx-hidden-paths-2026-12-25/README.md`; the five sites left on competing-lab, attested and indep at 12:14 UTC; skopos-vps (nginx in a container) at 12:21 UTC |
| WARDEN | npm | goes out with 0.44.0 (colleague task §239) |
