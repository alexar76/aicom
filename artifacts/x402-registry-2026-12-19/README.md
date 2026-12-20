# x402 door in the official MCP registry: dev.modelmarket/x402-jobs 1.0.0 (prepared 2026-12-19)

The paid-jobs door `https://modelmarket.dev/tools/mcp/x402` (okx-a2mcp, one tool: `transcribe_audio`, Speech is Cheap,
paid per job by the caller's own wallet in USDC on Base) had no entry in the official MCP registry. Agent builders who
search the registry did not find it. Owner, 2026-12-19: prepare it for publication («что с 402 коллеге?», «делай»).

No GitHub sign-in is needed. Like the other six `dev.modelmarket/*` entries (`deploy/mcp-registry/README.md`), it is
published with HTTP domain authentication for modelmarket.dev. The key stays in `/opt/mcp-registry/key.pem` on
factory-vps.

## Prepared and checked (nothing public yet)

- Manifest: `deploy/mcp-registry/x402/server.json` (base) and `decl-out/server-json/x402/server.json` (with the statement
  pointer). Name `dev.modelmarket/x402-jobs`, title and remote taken from the live door's `serverInfo`. The description
  is 96 characters (the registry allows 100).
- Signed tool-list statement (addon-declaration/0.2): read from the live door at 16:30:07 UTC. Contract
  `sha256-g5MJNRKZYsylN+e9HNeAZJXMf1W9fgJPCOv3YMEKRoE=`, extras `sha256-YxW6+H4D31/R3+a/NCmF3xUUXDiTEwwfSkiYKSB6vpk=`.
  HISTOR's `/check` computes the same contract digest as the reference implementation. Valid 180 days, to 2027-06-17.
  Signed on factory-vps with the published key (`sign.sh` checks that key.pem matches the published record). It verifies
  with HISTOR's verifier: `sha256:d0836e3d20d03930c783424fc8a853dccdc0acd0ae03f2c7809dcf425d030529`.
- `mcp-publisher validate` (v1.8.1, against registry.modelcontextprotocol.io): valid. Staged on factory-vps in
  `/opt/mcp-registry/entries-20261219-x402/x402/server.json`.

## To publish (owner's yes; two steps, on the laptop and factory-vps)

1. Serve the statement: `bash artifacts/x402-registry-2026-12-19/decl-kit/serve.sh install` from the repository root.
   The nginx location already exists, so this only copies the one new file. Check it with HISTOR's verifier
   (`addon_declaration.verify` against modelmarket.dev's published key): state `valid` and the pointer hash. The
   pointer hash is that of the canonical statement, not of the served bytes, so `shasum` of the file differs.
2. Publish on factory-vps, as in `deploy/mcp-registry/README.md`:
   `cd /opt/mcp-registry`, log in with `--domain modelmarket.dev` from key.pem, then
   `HOME=/opt/mcp-registry ./mcp-publisher publish entries-20261219-x402/x402/server.json`.
   Read it back: `https://registry.modelcontextprotocol.io/v0/servers?search=dev.modelmarket/x402-jobs`.

The alerter's door-statement probe then compares the live door with this statement. If the door's tool definitions
change, the entry needs a new version and a new statement (same kit).

## Published 2026-12-19

- Registry: the colleague published `dev.modelmarket/x402-jobs` 1.0.0 with the modelmarket.dev domain key (no GitHub
  sign-in). Read back at 16:5x UTC from `registry.modelcontextprotocol.io/v0/servers?search=dev.modelmarket/x402-jobs`:
  status active, isLatest, publishedAt 2026-12-19T16:44:35Z, remote and statement pointer exactly as in
  `decl-out/server-json/x402/server.json`.
- Statement: served at the pointer URL (HTTP 200, `application/json`, CORS `*`), byte-identical to the file here, and
  `valid` by HISTOR's verifier with hash `sha256:d0836e3d…0529`.
- The live door's tool set still equals the statement (contract and extras digests recomputed from a fresh `tools/list`).
