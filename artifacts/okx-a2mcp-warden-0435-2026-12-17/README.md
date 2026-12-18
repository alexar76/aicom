# okx-a2mcp on WARDEN 0.43.5 — rolled 2026-12-17

Owner: «Выкати» (2026-12-17), after the pin was raised in main (`817371b37`,
`artifacts/warden-0435-consumers-2026-12-17/`). All times are UTC.

## What changed for a caller

`warden_scan` (free MCP door, `/a2mcp/warden-scan`, its x402 twin) and the checks built on it now scan with
`@aimarket/warden@0.43.5`, static scan ruleset 25 (`sha256-7cAXZ4Ss…`). Before: 0.35.0, ruleset 23. The answer gains
the advisory notices of rulesets 24 and 25 (a link through a URL shortener; a tool that asks for the conversation or
tells the model not to ask the person). The security door's `serverInfo.description` reads "WARDEN 0.43.5".

## What ran before, compared with main

The gateway has not been built by `deploy.sh` since 4 December: eight later rollouts overlaid files on the running
image (last: `okx-a2mcp:boundary-clause-20261214`, `artifacts/boundary-clause-2026-12-14/`). Checked on the running
container before this one:

- all 35 files under `/app/src` and `/app/vendor` equal main;
- all 97 top-level production packages in `/app/node_modules` have the versions of main's lock before the pin
  (WARDEN 0.35.0 among them);
- `/app/package.json` and `/app/package-lock.json` were the files of 21 November: they lacked the `ws` 8.23.0 entry
  that the image of 5 December had already put into `node_modules`. They are main's now.

So nothing in main was waiting to be rolled except the pin. `/opt/okx-a2mcp` on the host, the folder `deploy.sh`
builds from, is still the tree of 4 December; `deploy.sh` rsyncs it before it builds, so that was left alone.

## Why not `deploy.sh`

It rebuilds the image with `npm ci` on the apex host, which had 183 MB of free memory (809 MB available) at 09:45,
and it would have been the first full rebuild in two weeks. The overlay is what the last eight rollouts used and
changes exactly one package.

## Build (`kit/`)

`build.sh` on the host: checks the running container against `expect.txt` and its WARDEN version, checks the release
archive (sha256 `c891fea9…`, the one npm serves), builds FROM the running image with the network off
(`Dockerfile`): WARDEN's folder replaced by the archive's `package/`, `package.json` and `package-lock.json` from
main, npm's hidden lock entry for WARDEN set from main's lock. Then: the image reports 0.43.5 and ruleset 25, creates
the app, and every other file under `/app/src`, `/app/vendor` and `/app/node_modules` hashes the same as in the base
(`kit/build.out`). Image `okx-a2mcp:warden-0435-20261217` = `sha256:e1fdfa7a2d9f…`.

Tried before the roll in a throwaway container with no network: `/health` says 0.43.5; a scan of three sample tools
answers with engine 0.43.5 / ruleset 25, gives `TOOL_DEF_CONVERSATION_EXPORT` on the report tool, blocks the tool that
reads an SSH key, allows the plain one.

## Rollout

`rollout_container.py okx-a2mcp --image okx-a2mcp:warden-0435-20261217 --health http://127.0.0.1:9485/health` (the
tool of the earlier rollouts, sha256 `6b51ed9b…`; dry run first), 09:46:43–09:47:17, rc 0. The container was stopped
and replaced once; the doors were away for the seconds that takes. Healthy at 09:47:57, no restart, 139 MB of 448 MB.

## Checked after

- `doors-before.txt` / `doors-after.txt` (`kit/doors.sh`, on the host): all six MCP doors (weather, symmartys,
  domains, security, dev, x402) serve the same `tools/list`, hash for hash. The signed statements of the doors
  declare these tool sets, so no new statement or registry version is needed. `/health` lists the same 13 services;
  the x402 index is byte-identical.
- From outside at 09:47: `POST https://modelmarket.dev/a2mcp/warden-scan` answers `@aimarket/warden@0.43.5`,
  ruleset 25, with the new notice on a report tool; `/tools/`, `/tools/warden-scan`, `/a2mcp`, `/.well-known/x402`
  answer 200; the security door's public `tools/list` has the same hash; `/x402/warden-scan` answers 402.
- Container log after the start: no error line.

## Rollback

On the apex host: `cd /root/okx-warden-0435-20261217 && python3 rollout_container.py okx-a2mcp --image
okx-a2mcp:boundary-clause-20261214 --health http://127.0.0.1:9485/health`. The previous container is kept stopped as
`okx-a2mcp-security-prev-1797500803988239239`.

## Afterwards: the portal roll at 10:03 UTC sits on top of this image

Checked 2026-12-17 12:00 UTC. Another session rolled the consumer portal at 10:03:29 UTC
(`/root/mm-portal-e13398a4c`, main `e13398a4c`, record in `679cae9da`). The container now runs
`portal-e13398a4c:okx-a2mcp` (`sha256:cf1e962c7c6d…`), built FROM `okx-a2mcp:warden-0435-20261217`: its history holds
this rollout's layers plus two page files (`src/mcp/pages.js`, `src/web/pages.js`), and its own build repeats the
check for WARDEN 0.43.5 and ruleset 25.

- In the running container WARDEN is 0.43.5 and the pin is 0.43.5; the scan door answers
  `@aimarket/warden@0.43.5`, ruleset 25 from outside; the container is healthy, no restarts, no error lines in its log.
- All six MCP doors, the service list and the x402 index give the same hashes as in `doors-after.txt`.
- The rollback command above is no longer the way back. Rolling to `okx-a2mcp:boundary-clause-20261214` would now
  also take the portal's pages away. To drop only WARDEN 0.43.5 a new overlay on the running image is needed; to drop
  only the portal pages, roll to `okx-a2mcp:warden-0435-20261217` (kept stopped as
  `okx-a2mcp-security-prev-1797501778716835387`).

## Not checked

- A paid x402 call end to end (no payment was made).
- The alerter's next rounds and HISTOR's next read of the doors.
- Tool pages in a browser.

## Left on the host

`/root/okx-warden-0435-20261217` (kit, archive, logs). The helper tag `okx-a2mcp-base-warden-0435-20261217:live` and
`/tmp/okx-doors-check.sh` were removed.
