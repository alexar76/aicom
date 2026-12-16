# Parameter examples on the MCP doors (2026-12-14)

Every parameter a model fills from the task carries an `examples` value in the doors' tool definitions (code in main
6c8a866dc, `okx-a2mcp/src/mcp/profiles.js`, test `okx-a2mcp/test/schema-examples.test.js`; gateway tests 127 passed).
Each example is a real value that the door answered live on 2026-12-14. The provider's own examples win. `requester_vat`
and the parts of a signed x402 payment have no example on purpose. The question this answers is whether agents and
routers fill arguments better when a schema shows one valid value. Before the edit, 67 of 115 tool calls through the
gateway since 2026-12-13 14:09 UTC were refused (39 input_required, 26 incomplete_input).

The roll waited for the day-later Glimind readings, so that a change in tool text could not mix into them. Glimind
answered 502 from before 08:20 UTC to 14:46 UTC. Both readings were taken at 14:46-14:59 UTC (main f7d3331c7), then
the roll.

## Rollout

- Gateway (factory-vps): the running `src/` equalled main in every file except `profiles.js` (31 files checked by
  sha256 against main f7d3331c7; dce2a6070's `pages.js` and `tools.js` were already running as
  `okx-a2mcp:blog-histor-cta-dce2a6070`). Overlay of `profiles.js` only (`gw-kit/`, `expect.txt` pre
  `4ce9d88f…` -> new `2cf047c4…`), image `okx-a2mcp:param-examples-20261214` =
  `sha256:7557ad350bec…`, built FROM `sha256:e685f1ffd7c2…`; rolled 15:02:52 UTC, healthy. The previous container
  is kept stopped as `okx-a2mcp-security-prev-1797260539217301754`. Live `tools/list` of symmartys shows the examples
  (for example `lei` `969500KMUQ2B6CBAF162`, `company_number` `923609016`).
- Statements issued 2026-12-14T15:03:09Z from the live doors' `tools/list` (`decl-kit/build.py prepare`), signed on
  the apex host (`sign.sh`; the key matched the published record), all five valid under HISTOR's verifier, served at
  `https://modelmarket.dev/.well-known/addon-declaration/` with bytes equal to `decl-out/www` (5 of 5).
- Registry: published 15:04 UTC from `/opt/mcp-registry/entries-20261214-examples/`; the registry's latest versions
  read back with the new pointers:

  | entry | version | statement |
  |---|---|---|
  | dev.modelmarket/emporion | 1.0.12 | `sha256:45c0268730383f80…5b3d` |
  | dev.modelmarket/symmartys | 1.0.11 | `sha256:50c60cb861dbfb3d…5866` |
  | dev.modelmarket/coding-agents | 1.0.4 | `sha256:a97ac76d24a112dc…eba5` |
  | dev.modelmarket/mcp-security | 1.0.8 | `sha256:5e93701a48224be6…80c5` |
  | dev.modelmarket/weather | 1.0.2 | `sha256:b7f562a43adda0df…375c` |

  `deploy/mcp-registry/*/server.json` equals what was published. domains is unchanged (domain_quote had its example).

Rollback: `python3 /root/param-examples-20261214/rollout_container.py okx-a2mcp --image
okx-a2mcp:blog-histor-cta-dce2a6070 --health http://127.0.0.1:9485/health`, then new registry versions with
statements for the old lists.

## What to read

- The gateway counters (`/tools/mcp/_counters`, localhost on factory-vps): refusals as `input_required` and
  `incomplete_input` per tool, against the 67 of 115 before. Read a day and a week after the roll.
- The Glimind boundary test (`../glimind-router-2026-12-04/boundary_probe.py`) starts with its baseline no earlier
  than an hour after this roll, so that the router has re-read these tool texts first.
