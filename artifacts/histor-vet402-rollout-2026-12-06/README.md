# vet402 delivery links in production

On 6 December 2026 the ModelMarket gateway was deployed first, followed by HISTOR. Each image was built from its exact production predecessor with only the three changed runtime files overlaid. The gateway kept its previous stopped container, and HISTOR kept its previous image under a rollback tag. HISTOR was switched between runs.

| Service | Deployed image | Rollback |
|---|---|---|
| Gateway | `okx-a2mcp:vet402-auto-20261206` (`5d8efd5c2a23`) | Stopped `okx-a2mcp-security-prev-1796583455105790066`, image `e08a8b598323` |
| HISTOR | `histor-histor:vet402-auto-20261206` (`8d65b7c87b4f`) | `histor-histor:pre-vet402-auto-20261206` (`53b0bcd8cc85`), via `/root/histor-vet402-rollout-20261206/histor.sh rollback` on the HISTOR host |

The public [gateway OpenAPI](https://modelmarket.dev/x402/openapi.json) exposes both MCP counterparts at `https://modelmarket.dev/tools/mcp/security`. The running HISTOR worker attached the vet402 record for `POST /x402/histor-check` to public [change 266802](https://histor.modelmarket.dev/api/v1/changes/266802). The signed label and the inclusion proof pinned at tree size 4,340,550 matched their pre-deployment hashes.

There was no public change affecting `warden_scan` in the server's history. A separate process in the running HISTOR container read the production OpenAPI and vet402 GET API, then exercised the deployed lookup against both tool names on an in-memory change. It returned [the HISTOR vendor record](https://vet402.com/observatory/e/9b20da03-8a1d-4d72-905a-2ae5bd9b54c4) and [the WARDEN vendor record](https://vet402.com/observatory/e/704f9235-b57e-4ece-9cb9-2cab488533b4). Wrong URL and method probes yielded no links.

Both services passed the post-deployment checks with zero restarts. The deployed file hashes matched the workspace. MOMUS accepted the same-scanner rebind to the new HISTOR image.

The observations are in [gateway.log](gateway.log), [histor-switch.log](histor-switch.log), [public-verification.log](public-verification.log), [runtime-image-hashes.log](runtime-image-hashes.log) and [momus-rebind.log](momus-rebind.log).
