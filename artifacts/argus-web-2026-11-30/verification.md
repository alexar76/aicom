# ARGUS Web verification · 2026-11-30

- Six HTTP regression tests passed. They cover separate keys, missing and incorrect credentials, cross-origin submissions, input limits, redirect handling, quota enforcement and upstream response limits.
- Docker Desktop 29.2.1 on macOS ARM64 built and started both distroless runtime images. The base manifest includes Linux ARM64 and AMD64. Compose validated the personal, public demo, Linux host and shared-network configurations. Windows and Linux hosts were not tested directly.
- In the desktop browser, the personal chat accepted a synthetic web key, the public chat accepted a question without a key, and both rendered answers and token counters. The personal upstream was an HTTP fixture. The public stack ran ARGUS 0.6.2 against an OpenAI-compatible test fixture that asserts the outgoing model request has no tools.
- Final runtime smoke test returned 401 on the personal endpoint without a key, then 200 with a key. The public endpoint returned 200 at /argus/chat/ask through a local Nginx proxy. Demo assets loaded through the same prefix. The final runtime reported Node v22.23.5 and UID 65532.
- The satellite script selected alexar76/argus-web in dry-run. A local export using the mirror's rsync policy passed its structured secret check. The export includes all five README files, the dotenv template and the demo lockfile.

## Security tools

| Tool | Final result |
|---|---|
| Vulnesis CLI v0.0.1, official Vulnetix distribution, community mode | 165 packages assessed, no SCA or SAST findings. The earlier SAST pass identified the form method, demo bind default and missing health checks. The code now explicitly uses POST, defaults the isolated runner to loopback outside Compose and defines both image health checks. |
| MOMUS Vulnetix-class rules and Gitleaks 8.30.1 | Zero findings and zero secret leaks. |
| npm audit, demo production lockfile | Zero reported vulnerabilities. |
| Trivy 0.76, local runtime images | Both final images had zero critical findings. Each contains the same Debian 13 packages and had 2 high, 35 medium, 17 low and 2 unknown findings, with no fixes recorded for those rows. The high findings were in Debian libssl3t64 3.5.9-1~deb13u1. Trivy reported zero findings for the detected Node package groups in the final demo image. |

The initial Node slim runtime included Debian 12 and a global npm installation. Trivy reported 1 critical OS finding and multiple fixable findings in OS and bundled npm packages. The final distroless runtime omits npm and reduces the Debian package inventory from 88 to 14. The two remaining high findings concern OpenSSL QUIC handling. The chat listens with Node HTTP on TCP and uses HTTP(S) for upstream requests. This is a review of the configured request path. It does not substitute for a patch from Debian. [CVE-2026-107494](https://security-tracker.debian.org/tracker/CVE-2026-107494) · [CVE-2026-124709](https://security-tracker.debian.org/tracker/CVE-2026-124709)

These initial scans used local source, public advisory lookups and local image archives. The initial browser and Docker tests used fixtures.

## Live deployment

- The demo is public at [magic-ai-factory.com/argus/chat/](https://magic-ai-factory.com/argus/chat/). The ARGUS landing links to it. The site proxies only the web gateway on loopback. The separate runner calls the official DeepSeek Chat Completions API with `deepseek-flash` in text mode. The server mounts the API credential as a read-only secret only in the runner. The local-model candidate is stopped.
- The AMD64 runner uses ARGUS 0.6.2 and WARDEN 0.35.0. Each successful turn must carry the WARDEN hash of an empty tool set. The production container's local WARDEN check blocked an undeclared server and changed definitions and allowed the original pinned definitions. It evaluated synthetic definitions in memory and opened no MCP connections.
- The public HTTPS checks returned 200 for the page, assets and an anonymous model request, 308 for the no-slash path and 403 for a cross-origin submission. A browser without an account rendered a Russian answer and the token counter. A follow-up retrieved `argus doctor` from the previous exchange.
- The final source had no Vulnesis SAST findings. The updated production lockfile had no npm audit findings. For the deployed AMD64 runner, Trivy reported two High findings in Debian `libssl3t64` and no Critical findings. The High findings are the QUIC issues listed above.

The previous nginx snippet and landing HTML are backed up in `/opt/argus-web-public/backups/` on the factory host. The site change was limited to the route and landing link. The Compose overlay is in `deploy/argus-web/compose.factory.yaml`.

### Answer length and continuation

The DeepSeek reply ceiling is now 512 tokens. Seven gateway tests passed, including forwarding the provider's length-limit signal and accepting the follow-up with the partial answer. The local Docker fixture verified the signal through the packaged ARGUS runner and a follow-up that kept the tail of a long reply.

On the public site, the Ollama setup question completed in 196 output tokens. A browser test requested the numbers 1 through 500. The first response stopped at 256 after 512 output tokens and displayed the continuation button. Clicking it returned 257 through 500 in 487 output tokens and removed the button.

### Interface refresh · 2026-12-01

The browser checks used the actual HTTP gateway with synthetic model replies for both demo and personal modes. The chat was inspected at 1366, 390 and 320 CSS pixels. Checks covered suggestion insertion, Shift+Enter and Enter, lists and code blocks, copying a code block, literal HTML rendered as text, answer continuation, draft restoration after a failed request, animated waiting, resetting a pending conversation and rejection of an invalid personal key. The 320-pixel layout had no horizontal overflow after the header fix. All seven HTTP regression tests passed.

The deployed web image is `argus-web-public:web-redesign-20261201`. The demo runner retained the same container ID across the web rollout. A live anonymous request returned `argus doctor`, and the public HTML, CSS and JavaScript delivered the redesigned interface.

The landing was inspected at 1366, 390 and 320 viewport pixels. Browser checks covered language selection in English and Russian, right-to-left Arabic, scrolling to the install section, copying the install command and the public CTA from the Russian landing into the Russian demo. The public install script parsed with `bash -n`. The live browser then rendered `argus doctor` as a code block with the token counter. The public landing matched the uploaded SHA-256 `7c694892f554433d1856aad349a6fe559bac0f606dfec7eaf9fe58fa9c48ce93`.
