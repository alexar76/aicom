# WARDEN 0.43.5 in the components that depend on it — 2026-12-17

Owner: «Обнови и проверь» (after the list of what lags behind the published versions). All times are UTC.

## Who depended on which WARDEN

| Component | Pin before | Now | Note |
|---|---|---|---|
| `histor/scanner` | vendored 0.39.0 | vendored 0.43.5 | switched in production the same morning, `artifacts/histor-warden-0435-2026-12-17/` |
| `argus` (`@alexar76/argus3`, npm 0.6.3) | 0.43.0 | 0.43.5 | this change |
| `okx-a2mcp` (the A2MCP and x402 doors on modelmarket.dev) | 0.35.0 | 0.43.5 | this change |
| `argus-web/demo` | 0.43.0 | **0.43.0, left as it is** | see below |
| `warden/integrations/openclaw/warden` | `>=0.37.0` | unchanged | a range, already satisfied |

`argus-web/demo` installs the published `@alexar76/argus3@0.6.3`, which itself pins WARDEN 0.43.0. Raising the demo's
own pin alone makes npm install two copies (0.43.5 at the top, 0.43.0 nested under ARGUS); the lock generated for the
try showed exactly that. The demo moves when an ARGUS release with the new pin is on npm.

## Change

`package.json` and `package-lock.json` of `argus` and `okx-a2mcp`: only the WARDEN entry (version, registry URL,
integrity `sha512-WmQ8qx4K…`, the integrity of the release archive). npm also put `ws` before `zod` in
`okx-a2mcp/package.json`. No source file changed. ARGUS's changelog has the line under Unreleased.

What it means for okx-a2mcp's `warden_scan`: static scan ruleset 23 → 25, that is the advisory notices of ruleset 24
(a link through a URL shortener) and 25 (a tool that asks for the conversation, or tells the model not to ask the
person). No blocking rule changed between 23 and 25 according to WARDEN's changelog; that was not re-measured here.

## Checked

One gVisor container (`--runtime=runsc`, image `histor-node:22`) on the sandbox host, trees from `git archive` of
main `af90e6556`. Each tree first with the old package files, then with the new ones (`run.sh`, `results.tsv`,
`test-summaries.txt`).

| | old pin | new pin |
|---|---|---|
| `argus`: `npm ci`, typecheck, build | pass (WARDEN 0.43.0) | pass (WARDEN 0.43.5) |
| `argus`: tests | 656 passed, 28 skipped (75 files) | 656 passed, 28 skipped (75 files) |
| `okx-a2mcp`: `npm ci` | pass (WARDEN 0.35.0) | pass (WARDEN 0.43.5) |
| `okx-a2mcp`: tests | 127 of 127 | 127 of 127 |

The sandbox folder and container were removed after the run.

## Not done

- **Nothing was rolled out.** The live door still answers with the old engine: `POST
  https://modelmarket.dev/a2mcp/warden-scan` at 09:40 said `@aimarket/warden@0.35.0`, ruleset 23. It changes with the
  next `okx-a2mcp/deploy.sh`. **Rolled the same day at 09:47** by an overlay on the running image, not by `deploy.sh`:
  `artifacts/okx-a2mcp-warden-0435-2026-12-17/`. ARGUS in production (the hosted and personal agents) keeps 0.43.0 until its next roll.
- **No ARGUS release.** npm has `@alexar76/argus3@0.6.3` with the 0.43.0 pin; a release with this pin needs a version
  bump and the owner's publish.
- The 28 skipped ARGUS tests were skipped on both sides and were not looked into.
