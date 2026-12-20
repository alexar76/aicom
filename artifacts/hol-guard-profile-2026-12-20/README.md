# HOL Guard profile for the AIMarket oracle gateway, rebuilt against their main of 2026-12-20

Owner: «пересобери профиль под их текущий main». It replaces `../hol-guard-profile-2026-12-15/` as the set of files
for the pull request. **Nothing has been sent to HOL Guard**: the pull request is the colleague's step
(`docs/distribution/colleague-tasks.md` §222, text in `PromoMaterials/outreach/hol-guard-profile-2026-12-16/pr.md`).
Times are UTC.

## What moved since 16 December

| | 16 December | 20 December |
|---|---|---|
| Their source | `c7eb068f` | `2b16de4c10d7172fc5e70ac5be786fb76432a88a` (main at 19:02) |
| MCP profiles in their repository | 184 | 192, none for our package |
| Builder used | `hol-guard 3.62.0` | `hol-guard 3.62.0` (see below) |
| Our package | `aimarket-oracle-gateway` 0.4.0 | 0.4.0, no change in its source |
| `tools-list.json` | sha256 `08c756bb…` | sha256 `19f87fbe…` |

The inventory differs although the package did not change: the 36 tools are the same, but `mcp` 2.4.0, which `uvx`
resolves today, no longer writes `title` members into the schemas. The inventory was exported from the published
0.4.0 package this time, not from the source tree; both give the same bytes.

## What was run (gVisor container on the sandbox host, network off after the installs)

1. `extensions generate --from mcp` on the new `tools-list.json`, `validate` passed. The operation ids are the same as
   on 16 December.
2. `make_review2.py` carried the reviewed decisions over by tool name: 35 `review`, 1 `inherit`, the same evidence
   links and texts (`review-input.json`). `generate --from snapshot --review`, `validate` passed, `diff` reports that
   the two kits differ, as they should.
3. `extensions apply --repo <their main>`: plan digest `b3b00726…`, seven files to create, `pyproject.toml` and the
   staging script unchanged; written with `--expected-plan`. The files are in `pr-files/`; `pr-files.sha256` equals
   the plan's hashes.
4. `python scripts/refresh_extension_artifacts.py --check-trust` → `{"authored_trust_complete": true, "ok": true}`.
5. The profile validates against their `contracts/mcp-servers/contribution.v1.schema.json`: 0 errors.

Three of the seven files are byte for byte those of 16 December (the profile itself, the trust binding, the README).
`discovery.json`, `record.json`, `report.json` and `review.json` changed because they carry the inventory and its
hashes.

## The pre-release Builder cannot apply

The Builder that matches their main is the pre-release `3.63.0a170` (uploaded 19:02). PyPI has only its pure-Python
wheel, without the native source compiler, so `apply` refuses with `repository_conflict` ("source compiler manifest is
unavailable", `sandbox-logs/why.py`). Generation and validation with it gave the same kit. The released 3.62.0, which
ships the native part, accepts the current tree.

## Not run

- Their source-tree tests (`tests/test_guard_mcp_server_contribution.py`): they need the native build and stop at
  `generated_command_catalog_unavailable` (`sandbox-logs/pytest-main.out`), as on 16 December. Their CI builds it.
- A Builder built from their main. If their CI finds a difference between 3.62.0's output and main's, it will say so
  on the pull request.

## New on their side: the author must star the repository

Since 20 December (`2b16de4c`, CONTRIBUTING) every pull request carries the status "Repository Star Requirement": the
author must have starred `hashgraph-online/hol-guard`, or the pull request cannot merge. §222 has the step.

The sandbox folder (`/root/hol-guard-kit-20261220`, 777 MB) was removed after the files were copied.
