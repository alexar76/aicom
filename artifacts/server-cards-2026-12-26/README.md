# Growth points of 26 December 2026: server cards, the WebMCP numbers page

Owner: «Точки роста - все делаем». Times are UTC.

## Server cards for the eight MCP doors, apex host
- `GET /tools/mcp/<name>/server-card` (SEP-2127) for weather, symmartys, emporion, domains, security, dev, x402, esim. Before: 404.
- Running files compared with main before the roll: all equal. Overlay `okx-a2mcp:server-cards-20261226` changes `src/mcp/server.js` and adds
  `src/mcp/card.js`. Kit `/root/server-cards-20261226`. Swapped 10:36:20–10:36:55 with `rollout_container.py`.
- `tools/list` of all doors, serverInfo and the x402 index are the same before and after (`doors-before.txt`, `doors-after.txt`), so the signed
  declarations stay valid.
- From outside: all eight pass the v1 schema of ext-server-card (28db12c9), name and description equal the registry's, CORS, ETag, 304, preflight 204.
  `version` is the server's own (1.1.0), as the card must agree with `serverInfo`; the registry's entry versions are 1.0.x.
- express answers 200, not 304, to `If-None-Match` with `Cache-Control: no-cache`, which `fetch()` adds itself; the card answers by its own code.
- Rollback: `python3 rollout_container.py okx-a2mcp --image okx-a2mcp:sic-window-20270105 --health http://127.0.0.1:9485/health` in the kit.

## https://histor.modelmarket.dev/web/statistics/
- Code `histor/webmcp/weblog/figures.py`; host copy before the change: `/root/histor-web-weblog-prev-20261226` on HISTOR's host.
- Reader 0.1.1 on the reading host (kit `/root/histor-web-reader-0.1.1`, previous script beside it) puts the walk's totals into the daily file; first
  reading with it: 27 December 01:00. The search for sites that was running stayed on 0.1.0.

## Not done
- `https://modelmarket.dev/mcp/server-card` (the hub): a browser's preflight with `If-None-Match` gets 400 from the hub's general CORS rule. A plain GET works.
- The outside checker `mcp-server-card-check` was not run; the same points were checked by our own script.
