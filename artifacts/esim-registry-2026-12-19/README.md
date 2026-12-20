# eSIM price door and its registry entry · 2026-12-19

Owner, 2026-12-19: list each service on its own where agents look («Что закрыть дальше: - сделай»). The travel eSIM
comparison had no door of its own: agents found it only inside the hub.

## What is live

- **Door** `https://modelmarket.dev/tools/mcp/esim` (okx-a2mcp `prod-20261219-8c8935787`, rolled 19:28 UTC; the running
  container matched main before the roll except the three changed files; env names and mounts unchanged). One tool,
  `esim_prices(country)`: Tutu and Atli side by side for 14 destinations, each plan size in USD, the cheaper one, the
  seller links (Atli referral disclosed), when prices were read, `stale` after 36 h. Free, 30/min, 1000/day.
- **Data**: `services/guides/prices.py` writes `prices/<country>.json` with the pages twice a day (02:15, 14:15 UTC);
  nginx serves them at `/services/esim/<country>/plans.json` (`deploy/nginx/snippets/service-guides.conf`, backup
  `/root/service-guides.conf.pre-esim-20261219` on factory-vps). First check 19:27 UTC: Japan 1 GB/7 d Tutu $1.89,
  Atli $4.99.
- **Registry** `dev.modelmarket/esim` 1.0.0, active, published 19:31 UTC with the modelmarket.dev domain key.
  Signed tool-list statement (addon-declaration/0.2, issued 19:29:43 UTC, 180 days): contract
  `sha256-ZDbBcI5JRuxkIEM2CsDCmZRuV/ApWOz8WVaTjxLUMng=`, valid by HISTOR's verifier,
  served at `/.well-known/addon-declaration/dev.modelmarket/esim/by-hash/26512fa9….json`. HISTOR had not read the door
  yet, so its digest was not compared; check `/check` once HISTOR has read it.

Kit: `decl-kit/` copied from `../x402-registry-2026-12-19` (prepare → sign.sh → assemble → serve.sh install → publish on
factory-vps from `/opt/mcp-registry/entries-20261219-esim`). A change to the tool's definition needs a new version and
statement.

## Also on 2026-12-19

- `dev.modelmarket/emporion`: all 13 versions set **deprecated** ("EMPORION was renamed SYMMARTYS: use
  dev.modelmarket/symmartys. The old address keeps working."). `/tools/mcp/emporion` stays an alias of the symmartys
  profile (about 7,000 calls in two weeks to 2026-11-14). Undo: `mcp-publisher status --status active --all-versions`.
- Not done, on purpose: transcription as "our" x402 resource (Speech is Cheap lists its own endpoint on x402scan and is
  paid directly, so ours would be a false listing); a HALOWERK OCR entry (HALOWERK has its own registry entries,
  `io.github.halowerk/halowerk-mcp`, `com.halowerk/*`).
