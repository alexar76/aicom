# MCP Security — published limits and signed registry version 1.0.10

21 December 2026 UTC. Owner authorized the production rollout and signed Registry update. Source commit `547f7cc64` was tested (137/137) and pushed to Gitea before deployment.

## Why

[Leash Index](https://leashkit.com/dev-modelmarket-mcp-security) measures declared exposure. Its methodology makes five read-only tools contribute mass 0.75, so `round(100*(1-exp(-0.75/8))) = 9`; no MCP annotation expresses revocation, cap, expiry, or audit trail for its calculation. The security improvements expose existing enforced limits on input arrays/fields, identify the closed-world WARDEN scan accurately, explain controls in MCP instructions and the security section of the docs, and refuse long target identifiers instead of truncating before checking the threat list. The exposure remains 9 with the five read-only tools.

## Rollout

- Before: `okx-a2mcp:esim38-20261220`, image `sha256:bad0f864630ac4979943797922a2bb0e87f412a2b557e066c943f6abe93ccfda`, healthy. All 32 files in the running `/app/src` matched the pre-change main (`gw-kit/pre-roll.txt`). Only `src/mcp/{pages,profiles,server}.js` and `src/services.js` differ in the new image. `gw-kit/expect.txt` records every file's old/new SHA-256.
- Build with network off FROM the running image, all 32 hashes checked before and after. New image `okx-a2mcp:leash-security-20261221`, `sha256:a3aa513987cdf36528b0880443fb91433115ea3f593f00acdb885253153711fc`. In the isolated candidate the five annotations were read-only and the overlong WARDEN identity was refused. `decl-work/candidate.tools.json` matched the gateway's tested local manifest.
- Rollout used the pre-existing `rollout_container.py` for runtime settings, health and rollback. `gw-kit/dry-run.out` is redacted. `gw-kit/rollout.out`: healthy, previous container retained stopped as `okx-a2mcp-security-prev-1797885897335806315`. Post-roll health: healthy, restart=0. Outside `initialize` reports the shared 60/minute and 3000/day caps, body 1 MB. Free WARDEN scan allows a benign definition, rejects a 201-character server name with `bad_server`, and the actual `tools/list` matches the candidate exactly. No paid calls made.

## Signed declaration and Registry

- Five tools, contract `sha256-eiydQGg6PcqFgmGED1wsXSY6VA5swRVEwJcoaZdGQLg=`, extras `sha256-X2fxtBtGZSmWBGoQkhaNh16etRuOfBQk8+bU5vjnFr8=`. HISTOR's `/check` independently computed the same contract from the tested candidate; its recorded remote observation was older.
- Statement 1.0.10 prepared before deployment, signed using the domain key on factory-vps, locally verified against the published key, hash `sha256:d547c02ac29c0e7479c010927bdf3c877e6a3118513144ff1188f17be383b590`. The hash is over the format's signing input. The original signed static file and the served file were byte-identical; prior statements remain served.
- [Published statement](https://modelmarket.dev/.well-known/addon-declaration/dev.modelmarket/mcp-security/by-hash/d547c02ac29c0e7479c010927bdf3c877e6a3118513144ff1188f17be383b590.json). `mcp-publisher validate` passed, authenticated via domain HTTP proof, then published once. [Public Registry read-back](https://registry.modelcontextprotocol.io/v0.1/servers?search=dev.modelmarket%2Fmcp-security&version=latest) confirms 1.0.10 latest/active, `publishedAt=2026-12-21T20:46:08.353087Z`, pointer exactly as in the served declaration. Local `deploy/mcp-registry/security/server.json` updated with the validated published version.
- The freshly read public `tools/list` matches the signed contract and extras hashes. HISTOR's `DeclarationFetcher.fetch_signed` check of the new official Registry entry returned `verified` (`decl-out/histor-verifier.json`). Periodic HISTOR `/api/v1/declared` was still displaying 1.0.9 (`checkedAt` 20:08:46 UTC) at read-back; the periodic registry and remote polling are asynchronous. The authoritative Registry and signed live manifest are verified now. Leash's next scheduled read is independent of the rollout.

Rollback of code if needed: the previous container image is preserved. Use `/root/leash-security-20261221/rollout_container.py` with image `okx-a2mcp:esim38-20261220` and health URL `http://127.0.0.1:9485/health`. Since 1.0.10 was published, a rollback that changes the tool list requires a new signed declaration/version matching it. No previous manifest or container is deleted.

## Follow-up, 22 December 05:18 UTC

HISTOR's periodic declaration index now records `1.0.10` with `agrees: true`, `checkedAt` 03:08:48 UTC, `observedAt` 03:51:34 UTC. The public `tools/list` was independently reread and is identical to the post-deploy response. Both digests match the signed statement. Evidence: `decl-out/histor-declared-followup-2026-12-22.json`. The official Registry still reports 1.0.10 as latest/active. Leash Index still displays its 7 December manifest snapshot, version 1.0.5, with exposure 9/100.
