# Registry entries and tool-set declarations after the 2026-12-03 doors (owner: «Да, делай»)

On 2026-12-03 the security door gained `check_server` and the business-facts door (`/tools/mcp/symmartys`, also
`/tools/mcp/emporion`) gained `company_verify`, so the tool sets signed on 2026-11-28 no longer matched what the
servers serve. A fifth door opened: `/tools/mcp/dev` (package_check, find_server, check_server). Same method as
`../addon-declarations-2026-11-28/` (kit copied; the changes are written in `kit/build.py`'s docstring).

## Statements (addon-declaration/0.2, issued 2026-12-03T19:54:11Z by the apex host clock, valid 180 days)

| Entry | Version | Tools | Contract digest | Declaration hash |
|---|---|---|---|---|
| dev.modelmarket/coding-agents (new) | 1.0.0 | 3 | `sha256-wKCWLroAN3MHWg5a4ZYk+m0UcWfZifCEAwK8j6TeO2Y=` | `sha256:61b36b82…2a02` |
| dev.modelmarket/mcp-security | 1.0.2 | 5 | `sha256-+KfyyOeyVifSJJS7YodujZGcOfS0CUTQiuoc0AOE7F0=` | `sha256:c779562a…43b8` |
| dev.modelmarket/emporion | 1.0.2 | 9 | `sha256-w3PYxnyhDJ90JhEXVzhtEiwfLcknLFi6rwTxGzbwp+g=` | `sha256:caf440d3…0354` |
| dev.modelmarket/symmartys (first listing under this name) | 1.0.2 | 9 | the same as emporion | `sha256:e92bb298…de64` |

- Each tool list was read live and digested with the mcp-tool-set-digest/1 reference; the digest equals the one
  HISTOR computes for the same list (`POST /api/v1/check` with the tools). HISTOR's recorded readings were the
  2026-11-28 sets (it had not re-read the changed doors; it does not read unlisted ones).
- Signed on the apex host with `/opt/mcp-registry/key.pem` after `sign.sh` matched it with the published record;
  `assemble` checked all four with HISTOR's verifier: valid.
- Served at `https://modelmarket.dev/.well-known/addon-declaration/dev.modelmarket/<name>/by-hash/<hash>.json`
  (`serve.sh install`; the nginx location from 2026-11-28 was already there; the 1.0.1 files stay). Read back: 200,
  `application/json`, the same bytes. HISTOR's listing check (`histor.signed_declaration.check`) on the four
  manifests against the live files: verified, all four.
- Descriptions: mcp-security now names the server check; symmartys names the counterparty card.

## Published (registry.modelcontextprotocol.io, HTTP domain login for modelmarket.dev, mcp-publisher 1.8.1)

`mcp-publisher validate`: valid, all four. Published from `/opt/mcp-registry/entries-20261203/` on the apex host:
coding-agents 1.0.0, mcp-security 1.0.2, emporion 1.0.2, symmartys 1.0.2. Read back: each `latest`, `active`, with
its declaration pointer; weather and domains stay 1.0.1 (their tool sets did not change).

## Also done in this round

- `warden.scan@v1` on the hearth runs the WARDEN 0.42.0 bundle (main `6a2127edc`): `cli verify` ok, signature
  repeats; the six recorded cases answered live exactly as Node does.
- The hearth's catalogue: `aicom-security:hestia-hearth-warden042-20261203` (`41eb8a2c…`, only `/app/docs/agents`),
  candidate check passed (32 agents, every source matches its handler hash, warden-scan names 0.42.0); ledger dump
  `/root/hestia-backups/hestia-pg-pre-catalogue-warden042-20261203T195245Z.sql.gz`; previous container
  `hestia-hestia-1-security-prev-1796327566282910031`. Kit: `../hestia-catalogue-warden042-2026-12-03/kit/`.
- One stray request went to the live warden-scan during the check: the whole cases file (an array) in one call; it
  was refused as bad input.

## Rollback

- Registry: a later version without the pointer withdraws a declaration; nothing is deleted from the registry.
- Hearth catalogue: `cd /root/hestia-catalogue-warden042-20261203 && python3 rollout_container.py hestia-hestia-1 --rollback`.
- warden-scan: deploy the 0.35.0 handler again (`git show 652128637:hestia-agents/agents/warden-scan/handler.js`, the one before `6a2127edc`).
