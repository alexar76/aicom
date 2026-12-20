# eSIM door for agents: 38 countries, registry entry 1.0.1 · 2026-12-20

Owner: «Добавляй» (the 24 countries added to modelmarket.dev/services/esim that afternoon, see
`../esim-search-demand-2026-12-20/`). Times are UTC.

## What changed (main fa013db88)

- `okx-a2mcp/src/esim.js`: the country table has 38 entries; names, ISO codes and a few aliases map to the page slugs.
- `okx-a2mcp/src/mcp/profiles.js`: the door's description says 38 destinations; the parameter's description is built
  from the table, so the two cannot drift. A test compares the table with the countries `prices.py` writes files for.
- `deploy/mcp-registry/esim/server.json`: 1.0.1, "38 countries".
- Portal pages that said "14 countries" count the list. The hub's `llms.txt` no longer names a number; the apex hub
  serves the old line until its next roll.

## Before the roll

The running container (`okx-a2mcp:nb-carrier-20261220`, started 09:41 by another session) was compared with main as it
was before this change: all 38 files of `src`, `vendor`, `package.json` and the lock equal. Gateway tests 136 of 136.

## Rollout, apex host

- Overlay image `okx-a2mcp:esim38-20261220` (`sha256:bad0f864…`) built from the running image without network; two
  files differ (`src/esim.js`, `src/mcp/profiles.js`). Kit `/root/okx-esim38-20261220`.
- Swapped 18:24:10–18:24:45 with `rollout_container.py`, health `http://127.0.0.1:9485/health`.
- Doors before and after (`doors-before.txt`, `doors-after.txt` in the kit): weather, symmartys, domains, security, dev
  and x402 serve the same tools/list hashes; only esim changed, as intended. The x402 index is the same.
- From outside: `esim-prices` answers for Rwanda (1 GB: Tutu $5.49, Atli $8.99), "east timor" (the link keeps
  `%40` in the plan code), Japan; Brazil is `unknown_country`. Container healthy, no restarts, no error lines.

## Statement and registry

- New tool-set digest of the door: contract `sha256-iy2FRN+VGZ6sJvpYRuVI3AloXDiS5LxuEuJLpoj6W0M=` (the reference
  implementation and HISTOR's `/check` computed the same from the live tools/list).
- Statement issued 18:25:31, valid 180 days, signed on the host with the domain key (the key stays there), `valid` by
  HISTOR's verifier, hash `sha256:c4b6de23…`. Served at
  `/.well-known/addon-declaration/dev.modelmarket/esim/by-hash/c4b6de23….json`; the served bytes equal the signed file.
- Registry: `dev.modelmarket/esim` 1.0.1 published 18:26:31, active and latest, with the pointer to that statement.
  1.0.0 stays active, as older versions of the other doors do.
- Between 18:24 and 18:26 the door's tools/list did not match the statement of 1.0.0. No alert was raised in that time.

## Also

- Host copy of the generator brought to main again (`explore.py`; previous files
  `/root/mm-guide-prices-prev-20261220-182650`).
- Eight static pages with the old count replaced (originals `/root/mm-portal-esim38-text-fa013db88/original`).

## Not checked

- HISTOR had not yet read the door after the change; its page will show the new digest and the statement after its
  next read.
- The alerter's door-statement probe was not run by hand; it compares the door with the latest entry on its own round.

## Rollback

`cd /root/okx-esim38-20261220 && python3 rollout_container.py okx-a2mcp --image okx-a2mcp:nb-carrier-20261220 --health
http://127.0.0.1:9485/health` (previous container kept as `okx-a2mcp-security-prev-1797791050850425270`). The registry
then needs a further version with the statement of the 14-country list: a published version cannot be withdrawn.
