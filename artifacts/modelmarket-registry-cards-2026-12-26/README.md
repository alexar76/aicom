# ModelMarket MCP cards

- `dev.modelmarket/esim` 1.0.2 goes straight to the [country comparison](https://modelmarket.dev/services/esim).
- `dev.modelmarket/x402-jobs` 1.0.2 goes to the [transcription and FMCSA section](https://modelmarket.dev/tools/mcp#x402), with a separate link for each task. A quote and a provider payment are separate steps.
- `io.github.alexar76/aimarket-hub` source metadata points to the [first-call guide](https://modelmarket.dev/developers#start). The GitHub-backed listing follows its established publication workflow.

The remote MCP URLs are unchanged. The two domain-owned cards carry fresh version-bound declarations verified against the domain's public key and the tool lists served by production. HISTOR independently computed the same contract digests. The directory cannot edit the previous versions in place. The approved declarations and final publishing manifests are stored in this directory.

The gateway suite passed all 141 tests with local test-server access. Direct checks covered all three documentation targets, both links on the x402 card and each manifest's description limit.

Production: the documentation-only gateway image `okx-a2mcp:card-docs-9b63891e7` is healthy. The deployment compared `pages.js` with the preceding `main` and verified the resulting bytes. The previous container is `okx-a2mcp-security-prev-1798310493930645495`; the rollout kit is `/root/modelmarket-card-docs-20261226.J6fcHl` on factory-vps.

The official Registry accepted both 1.0.2 records via domain authentication. Reading `/versions/latest` confirmed the new links and `isLatest: true` for both. The two public declarations matched the files in this record byte for byte. The GitHub-backed Hub entry still reported 3.26.6 with no website URL at that check.
