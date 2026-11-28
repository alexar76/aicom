# Our registry entries declare their tool sets — step 1 of the first-publishers plan, 2026-11-28

**Why.** On 28 November only one listing in the official MCP registry pointed at a declaration of its tool
set: `com.rtlpdf/arabic-pdf` (bcrypto0). None of ours did. The owner approved the plan in
PromoMaterials/outreach/first-publishers-2026-11-28.md («1-8 … по очереди»). Step 1 is that we declare
first.

## What was made

**dev.modelmarket/* (domain namespace): signed `addon-declaration/0.2` statements.** This is bcrypto0's
format (https://github.com/bcrypto0/addon-declaration), not HISTOR's, so the declaration is checkable by
anyone's code, and declaredlist.com lists it.

| Entry | Tools | Contract digest | Declaration hash |
|---|---|---|---|
| dev.modelmarket/domains | 1 | `sha256-Ntsd25bm6pWVt2l9z5SdWPsICMJJ8Z4IUFfLU85wfJ8=` | `sha256:d7de8928…40ee` |
| dev.modelmarket/emporion | 8 | `sha256-rsfdT6S9O2pxcBdmp4qaH39LUfhZgHS8uINCn0Mcars=` | `sha256:ec734906…1308` |
| dev.modelmarket/mcp-security | 4 | `sha256-8HFOTjtMz8c/IXz4WSX8Rk+1ohUxlM4cTGpOOxLMORc=` | `sha256:1d94542b…570a` |
| dev.modelmarket/weather | 3 | `sha256-RCJXRPTiLGIRKcysKzXRNIXUd3TvQb7gxi5/1DQCCZc=` | `sha256:bc425d08…b6fb` |

Extras digests are in the statements (`out/www/…`).

How each statement was made (`kit/build.py`, `kit/sign.sh`):
1. The tool list is read live from the server (`tools/list`, protocol 2025-11-25). It is digested with the
   mcp-tool-set-digest/1 Python reference, and the build refuses if HISTOR's recorded digests differ. All
   four were equal.
2. The statement: version **1.0.1** (the next registry version), remotes as listed, contact, issued
   2026-11-28T09:36:04Z (apex host clock), valid 180 days, key `http` / `modelmarket.dev` / ed25519 / id
   of the key at `/.well-known/mcp-registry-auth`.
3. The signing input (`spec`, LF, RFC 8785 text without `signature`) is built locally. It is signed on
   the apex host with `/opt/mcp-registry/key.pem` (`openssl pkeyutl -sign -rawin`); the key never left
   the host. `sign.sh` first checks that key.pem's public half equals the published record.
4. `assemble` checks every declaration with HISTOR's verifier (`histor.addon_declaration.verify`):
   valid, all four.

**Served** at `https://modelmarket.dev/.well-known/addon-declaration/dev.modelmarket/<name>/by-hash/<hash>.json`
since 2026-11-28 ~09:37Z (`kit/serve.sh install`):
- one nginx location on the apex host (`location ^~ /.well-known/addon-declaration/`, static, from
  `/var/www/addon-declaration/`, `application/json`, CORS `*`);
- backup at `/root/addon-declarations-20261128/modelmarket.dev.pre-addon-declaration`; `nginx -t` OK
  (warnings are the existing ones).

Checked from outside:
- the four files: 200, `application/json`, the same bytes as `out/www`;
- `/.well-known/mcp-registry-auth`, `/.well-known/agent-marketplace`, `/.well-known/ard.json` and `/`
  still 200;
- the folder: 403; an unknown file: 404.

The macOS tar added AppleDouble `._*` files on the first copy; they were deleted, and `serve.sh` now sets
`COPYFILE_DISABLE=1 --no-xattrs`.

**HISTOR's own listing check** (`histor.signed_declaration.check`, the same code HISTOR runs on each
crawl) on the four 1.0.1 manifests (`out/server-json/*/server.json`) against the live files: **verified**,
all four. `mcp-publisher validate`: valid, all four.

**io.github.alexar76/aimarket-hub** (GitHub namespace: the signed format does not cover io.github). Main's
`aimarket-hub/server.json` 3.22.5 now carries HISTOR's direct form, `dev.modelmarket.histor/tool-sets`:

| Set | Tools | Digest |
|---|---|---|
| no API key | 13 | `sha256-+tgzggq0506M928osbUhi0t1DVKtNLSEajxgP4lCjww=` |
| with an API key | 14 (adds `account_status`) | `sha256-y+0Fdv5QMU+dqMr/9+HMXYVa8cHzNU2Lq1cF3V5rYDI=` |

- The first was read live from modelmarket.dev, hub.attestedmemory.net and independentai.network: all
  three equal, and equal to HISTOR.
- The second is the live list plus `ACCOUNT_TOOL` from main's `mcp_gateway.py`. It is computed from code,
  not read live: reading it needs a key.
- `./scripts/publish_mcp_registry.sh --validate-only`: all manifests valid.

## Not done yet

- **Publishing** the four dev.modelmarket 1.0.1 manifests to the registry (on the apex host, `mcp-publisher
  login http --domain modelmarket.dev`, procedure in deploy/mcp-registry/README.md). This waits for the
  owner's word on who publishes.
- **The hub's 3.22.5 listing** with the sets is published by the owner (login alexar76), colleague task.
- **Package entries** (warden, histor, aimarket-mcp, oracle-gateway, plugins, argus3). Their tool set must
  be the one of the version being published, so it is computed at release time. That is step 4 of the
  plan (a command in the publish script).
- `dev.modelmarket/symmartys` (in deploy/mcp-registry, 0.5.0) is not in the registry. `emporion` is, under
  its old title; renaming the listing is the owner's call.

## Rollback

- `bash kit/serve.sh rollback`: nginx back from the backup. The files stay; nothing points at them until
  the listings are published.
- After publishing, a later version without the pointer withdraws the declaration.

## Files

`kit/build.py` (prepare | assemble), `kit/sign.sh`, `kit/serve.sh` (install | rollback);
`work/` (unsigned statements, signing inputs, signatures); `out/www/` (served files), `out/server-json/`
(1.0.1 manifests), `out/pointers.json`. The four manifests are also copied to `deploy/mcp-registry/*/`.
`deploy/mcp-registry/emporion/` is new: the published 1.0.0 was only on the apex host.
