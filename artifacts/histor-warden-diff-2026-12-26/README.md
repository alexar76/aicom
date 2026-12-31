# Formguide contract change in WARDEN CI

HISTOR recorded [change 1049608](https://histor.modelmarket.dev/api/v1/changes/1049608) on 26 December 2026 at 11:07:49 UTC. The `get_frontier` tool changed the description of `outputSchema.properties.frontier`. Both observations used MCP `2026-07-28` and Formguide `1.0.0`.

- [Evidence JSON for the real change](formguide-evidence.json) uses the archived production change, snapshots, labels and proofs. Its links point at the existing public HISTOR endpoints. [Source manifest](source/source-manifest.json) records the source URLs and file hashes.
- [Local CI job summary](stage/ci-summary.md) and [HISTOR's replay response](stage/evidence.json) capture the local run. The job summary's loopback link was fetched while the replay server was running. The stage uses a fresh database and key. The archived source proofs verify against the production HISTOR v2 key.

From the monorepo root, with the HISTOR development environment and WARDEN's Node dependencies installed:

```bash
histor/.venv/bin/python artifacts/histor-warden-diff-2026-12-26/replay.py --source-only
npm --prefix warden run build
npm --prefix histor/scanner ci --no-audit --no-fund
histor/.venv/bin/python artifacts/histor-warden-diff-2026-12-26/replay.py --output /tmp/histor-warden-stage
```

The first command verifies the two archived content addresses, the signed head, both label inclusions and the diff without making a network request. The replay starts HISTOR on loopback, feeds it the saved tool lists and runs WARDEN's actual composite-action shell step locally. The first run passes with the reviewed snapshot. After the change, WARDEN exits `1` with `TOOL_DEF_DRIFT` and links to the evidence JSON. The script follows the link, recomputes the digests and diff, verifies both inclusions, and rejects a modified diff. The replay reads MCP metadata only.
