# WARDEN input description and HISTOR delivery link

The public MCP description now tells clients to pass `result.tools` from the target server's `tools/list` response as the `tools` argument. It describes the size range, full tool objects, required name, and optional server information used in the threat-list check. The gateway package tests passed 119 of 119.

Commit `b2d5f7ac8` was pushed to Gitea main and deployed on 7 December 2026 at 05:16:50 UTC. The running image is `okx-a2mcp:warden-scan-input-20261207` (`63b834cd5f48`). The previous image is tagged `okx-a2mcp:pre-warden-scan-input-20261207` (`5d8efd5c2a23`), and its stopped rollback container is `okx-a2mcp-security-prev-1796620577195005574`.

The running pre-change `profiles.js` matched main before the change. The new image overlays only `profiles.js` from the new main commit. The image's older `package.json` and `package-lock.json` were kept because this release updates a description and the installed `ws` already matches main at 8.23.0. Public and loopback comparisons confirmed the only MCP change was `warden_scan.description`. A free scan with the documented input returned an allow verdict, and both x402 OpenAPI associations were present.

HISTOR's normal observer read the new tool definition at 05:25:26 UTC. Public [change 292055](https://histor.modelmarket.dev/s/15a674f0502e8fdc#change-292055) has the description diff and an automatically added link to the [vet402 record](https://vet402.com/observatory/e/704f9235-b57e-4ece-9cb9-2cab488533b4) for `POST https://modelmarket.dev/x402/warden-scan`. The detail and server-history APIs returned the same link, vet402 confirmed the exact URL and HTTP method, and Chromium found the link visible in the open change card. The HISTOR audit validated the signed tree head and inclusion of the change label at leaf 4,361,381.

See the [deployment log](rollout.log), [public gateway verification](public-gateway.log), [HISTOR API verification](histor-verification.log), [public UI verification](public-ui.log), and [label audit](label-audit.log).
