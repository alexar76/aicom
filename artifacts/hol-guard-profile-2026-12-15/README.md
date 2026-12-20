# HOL Guard profile for the AIMarket oracle gateway

**Superseded on 2026-12-20** by `../hol-guard-profile-2026-12-20/`: rebuilt against their main of that day. Use the
files there for the pull request.

Input prepared 2026-12-15; kit generated, reviewed, validated and applied to a copy of their source on 2026-12-16.
**Nothing has been sent to HOL Guard.** The pull request is the owner's or the colleague's step
(`docs/distribution/colleague-tasks.md` §222; text in `PromoMaterials/outreach/hol-guard-profile-2026-12-16/pr.md`).

**Why.** On 2026-11-17 the HOL Guard maintainers asked in
[aimarket-plugins#4](https://github.com/alexar76/aimarket-plugins/issues/4) whether we would contribute a profile
for the MCP tools of `aimarket-plugins`, starting with `list_oracle_capabilities`. We answered on 2026-12-05 that we
would, with a question about scope; there has been no reply since. Their request names the steps: export the complete
`tools/list` inventory, generate a review kit with their offline Builder, review each decision, validate, and open our
own draft pull request in `hashgraph-online/hol-guard`. A pull request there is "where someone asked us" under the
rule on posting in other people's repositories, and it is that day's one message.

## Server identity

| | |
|---|---|
| Package | `aimarket-oracle-gateway` on PyPI, version `0.4.0` (read from pypi.org on 2026-12-15; `pyproject.toml` agrees) |
| Launch | `uvx aimarket-oracle-gateway` (console script `aimarket_oracle_gateway.stdio_server:main`), stdio |
| `serverInfo.name` | `aimarket-oracle-gateway` |
| Environment keys it reads | `AIMARKET_HUB_URL`, `AIMARKET_ORACLE_URL`, `AIMARKET_PAYMENT_CHANNEL`, `AIMARKET_PAYMENT_CHANNEL_SECRET`, `AIMARKET_API_TOKEN`, `AIMARKET_SOURCE_HUB` (`gateway_core.py`) |
| Public source | `alexar76/aimarket-oracle-gateway` at commit `d955b60e4033d0ddd7e65175e382f49afb953c80` (0.4.0); all 36 tools are defined there, and each review entry links its definition line |

## The inventory

`tools-list.json` is the complete `tools/list` result: **36 tools**, one page (the server sets no `nextCursor`),
sha256 `08c756bb8891b291b1949c896fca53a36f4213f71047cf3138df5d3eeef9a965`. It was read from the server object of the
source tree, not from a running process. From the repository root:

```bash
uv run --no-project --python 3.12 --with-editable plugins/aimarket-oracle-gateway --with mcp python artifacts/hol-guard-profile-2026-12-15/export_tools.py > tools-list.json
```

No tool carries annotations (`readOnlyHint` and the others are absent), so a host has only the descriptions to go by.
The package description on PyPI says "35 MCP tools"; the server lists 36: 35 oracle calls and the discovery tool.

## Decisions (as generated)

| Tools | State | Why |
|---|---|---|
| the 35 oracle calls | `review`, risk classes `execution` and `network_egress` | Each sends its arguments to the configured hub or oracle URL and is a paid call; all 35 descriptions state the price (0.001 to 0.01 USDC). |
| `list_oracle_capabilities` | `inherit` | Returns the catalogue compiled into the package: no network call, no payment, no argument. |
| unknown tools (`other`) | `inherit` | The Builder's default. |

On 15 December `allow` was proposed for the discovery tool. It became `inherit`: of the 184 profiles in their
repository the ones read use `inherit` for read-only tools, and `allow` has launch-identity conditions that an
unversioned package does not meet.

## What was run (2026-12-16, gVisor container on competing-lab, `hol-guard 3.62.0` from PyPI)

Their source at commit `c7eb068f95df5edbbc8ecb63f319b1263b5cc95b`. Generation, validation and apply ran with the
container's network off. Scripts and outputs: `sandbox-logs/`.

1. `extensions generate --from mcp` on `tools-list.json` → kit, `validate` passed.
2. `make_review.py` wrote the decisions and one evidence link per tool into `review-input.json`;
   `extensions generate --from snapshot --review …` → reviewed kit, `validate` passed, `diff` reports the two kits
   differ (as they should).
3. `extensions apply --repo …`: plan digest `248f6cd8…`, seven files created, two unchanged; written with
   `--expected-plan`. The seven files are in `pr-files/` under their repository paths; `pr-files.sha256` equals the
   plan's hashes.
4. `python scripts/refresh_extension_artifacts.py --check-trust` → `{"authored_trust_complete": true, "ok": true}`.
5. The profile validates against their `contracts/mcp-servers/contribution.v1.schema.json`: 0 errors.

**Not run:** their source-tree tests (`tests/test_guard_mcp_server_contribution.py` and the rest). They need the
native Rust build; without it the module stops at `generated_command_catalog_unavailable` (`sandbox-logs/pytest.out`).
A try with the generated data of the released wheel copied in gave 41 setup errors (`sandbox-logs/pytest2.out`), so
it proves nothing either way. Their CI builds the native part on a pull request.

The generated profile keeps the Builder's default description and no icon or licence, like the four other
Builder-made MCP profiles in their repository: the file's hash is pinned in `record.json`, so it was not edited.

## Left

- The draft pull request from a fork under `alexar76` (owner or colleague, §222), on a day with no other message in
  other people's repositories.
- After a release includes the profile: turn it on and try one paid and the free tool in an agent.

The sandbox folder on competing-lab (`/root/hol-guard-kit-20261216`, 636 MB) was removed after the files were copied.
