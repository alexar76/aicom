# dev.modelmarket/mcp-security 1.0.5: a statement for the tool list the door serves, 2026-12-07

Owner: «Yes, fix it» (20:15 UTC), after the evening signals pass found the mismatch.

## What was wrong

- 05:14 UTC: main `b2d5f7ac8` ("Clarify the warden_scan MCP input") rewrote the description of `warden_scan` in
  `okx-a2mcp/src/mcp/profiles.js`.
- 05:16 UTC: the gateway was rolled as `okx-a2mcp:warden-scan-input-20261207`. No new statement and no new registry
  version followed.
- From then on the 1.0.4 statement declared `sha256-npl6E5gZ…` while the door served `sha256-A1jfWVOD…`. HISTOR's
  `/declared` page showed the entry with `agrees: false` (seen in its check of 18:13 UTC, again at 20:13 UTC). The
  other five `dev.modelmarket/*` entries agreed throughout.

About 15 hours passed between the roll and the new statement. Nothing watches for this: the alerter has no probe that
compares a door with its statement.

## Published

| entry | version | statement (addon-declaration/0.2) | contract | extras |
|---|---|---|---|---|
| dev.modelmarket/mcp-security | 1.0.5 | `sha256:75e65991…6d62`, issued 2026-12-07T20:18:17Z, expires 2027-06-05 | `sha256-A1jfWVODweqGUYA3l5iRcXMTdY7zdWt8zO5H8bZqAZY=` | `sha256-rZwW56lxayepHK8MAa+QmWPtv76aKpjMB1NfgE+6ltc=` |

The listing differs from 1.0.4 only in the version and the statement pointer. Five tools: check_server, warden_scan,
histor_check, tool_list_cost, x402_check.

- `kit/build.py prepare`: the list read live, digested with the mcp-tool-set-digest/1 Python reference; HISTOR's
  `/api/v1/check` computes the same contract digest.
- `kit/sign.sh`: signed on the apex host; the key stays in `/opt/mcp-registry/key.pem`.
- `kit/build.py assemble`: HISTOR's verifier against the key published at modelmarket.dev: `valid`.
- `kit/serve.sh install`: the first run lost its ssh connection after the nginx backup and before the copy; the second
  run completed. Served at
  `https://modelmarket.dev/.well-known/addon-declaration/dev.modelmarket/mcp-security/by-hash/75e659912907befd58defa9277ba55510c0d17fb49822015f0a2761cd1e96d62.json`:
  200, `application/json`, the same bytes. The 1.0.1–1.0.4 files stay. The nginx location was already there;
  backup `/root/addon-declarations-20261207/modelmarket.dev.before-20261207`.
- HISTOR's listing check (`histor.signed_declaration.check`) on the new manifest against the live file: `verified`.
- `mcp-publisher validate` (1.8.1): valid. Published from `/opt/mcp-registry/entries-20261207/security/` at
  20:22:33 UTC. The registry reads 1.0.5 back as latest and active with the pointer.
- After publishing, the door read again: contract and extras equal the statement.
- `deploy/mcp-registry/security/server.json` equals what was published.

## HISTOR's page

Seen at 21:31 UTC: `https://histor.modelmarket.dev/api/v1/declared` lists `dev.modelmarket/mcp-security` **1.0.5**,
`agrees: true`, declared and observed both `sha256-A1jfWVOD…`, `checkedAt` 2026-12-07T21:25:09Z. The other five
`dev.modelmarket/*` entries agree as before (checked 21:13 UTC).

How long it took, for the next time:

- HISTOR takes a new registry version from its own mirror of the registry, which reads the upstream once an hour
  (`HISTOR_SUBREGISTRY_SYNC_S`, at :13 past the hour on this instance). The publish was at 20:22:33 UTC; the mirror's
  20:13 read was before it, so the page kept 1.0.4 and `agrees: false` through the hourly statement check of 21:13:41.
- The mirror's 21:13:34 read stored 1.0.5 (`/api/v1/subregistry`, `lastSync`); the target got the new version and
  pointer, and its statement was checked, at 21:25:09.
- From publish to page: 63 minutes this time. The wait is the time to the mirror's next read plus what followed it
  here, about 12 minutes (why the take came 12 minutes after the read was not looked into). Publishing a few minutes
  before :13 is the short wait.

## Not done here

- The same comparison as a step of the gateway roll. (The alerter probe was added on 2026-12-08, main 7c6b8a38d:
  `door_matches_statement[name]` for the six entries and `declared_index_published`, read from HISTOR's
  `/api/v1/declared`; a door pages after it has differed for two hours. Live on the alert host since 06:09 UTC,
  158 quick checks, the seven new ones green; the old file is kept beside it as
  `ecosystem_alert.py.pre-declared-20261208`. It paged once at 07:56 UTC, correctly, when HISTOR's list was unreadable
  during the host move.)
- New wording for histor_check and check_server, and `outputSchema` on the doors (growth point 2 of
  `PromoMaterials/outreach/outside-signals-2026-12-07.md`): not approved, and each needs its own version.

## Rollback

A later version: copy the previous `server.json` from git history, bump `version`, make a statement for it with this
kit, publish. Nothing is deleted from the registry. If the door's text is rolled back instead, the same applies: a
new version with a statement for that list.
