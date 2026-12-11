# DYNAMIS pilot rollout, 2026-12-10

All times UTC. Commits are in local `main` and on Gitea.

## What went live

| Piece | Where | Commit | Check |
|---|---|---|---|
| Market routes: `/v1/market/{chat,embed,models,session}`, OpenAI-compatible `/market/v1`, GPU sessions | competing-lab, `dynamis-server-1` | e97265341, 28af5736f, e22376917 | server tests 14 passed |
| aimarket node (aimarket-hub 3.22.8 from PyPI): `dynamis.chat@v1`, `dynamis.embed@v1`, `dynamis.gpu.session@v1`, free | competing-lab, `dynamis-node-1`, `127.0.0.1:8741` | e97265341 | `aimarket doctor`: pass |
| Federation | modelmarket.dev | — | announced 13:53Z, assay pass, 3 capabilities indexed; `dynamis.embed@v1` invoked through the hub with a signed receipt |
| Fee as environment | `DYNAMIS_FEE_BPS=1000` in compose (code default 0) | 28af5736f | `GET /v1/terms` |
| Agent: function calling passes guarded; `cancel` frames stop abandoned engine requests | `/download/` builds and the Mac's launchd service | 28af5736f, e22376917 | go test ok |
| Alien Monitor DYNAMIS node | factory-vps `alien-monitor-live` (:9101), `alien-monitor` (UNI, :9100) | b5b972093 | public `wss://monitor.modelmarket.dev/ws` and `monitor-uni`: node active, Mac listed |
| HESTIA test agent `dynamis.check@v1` (not announced) | hestia.modelmarket.dev `/t/dynamis-check/invoke` | 4dc0fb0ff | two calls reached the Mac (embeddings, 768 dims, signed) |
| ARGUS per-provider `timeoutMs` | local build only; not released to npm | a6d599d44 | providers tests 5 passed |

## Acceptance tests, 2026-12-10 (the owner's: ARGUS and HESTIA reach the providers)

| Caller | Path | Result |
|---|---|---|
| ARGUS (local build with `providers[].timeoutMs` 300000) | `/market/v1/chat/completions` → Mac, `qwen2.5-7b-instruct` | success: 13 587 prompt tokens, 62 out, 104 s |
| ARGUS, same, with `qwen3.8-27b-mlx` | Mac | failed: the agent prompt takes over 5 min on the 27B model |
| HESTIA `dynamis.check@v1` | hearth → `/p/<mac>/v1/embeddings` | 768 dimensions, signed by the hearth |
| HESTIA `text.translate.market@v1` | hearth → hub search → hub invoke `dynamis.chat@v1` → Mac | translation into Russian in 7 s; names capability, hub and model |
| Claude (this session) | modelmarket.dev invoke `dynamis.chat@v1` | Qwen 2.5 7B answered, 2.7 s, signed receipt |
| Windows laptop | — | pending: the agent is installed and waits for an engine; the new installer sets up Ollama and models |

The owner allowed downloading `mlx-community/Qwen2.5-7B-Instruct-4bit` (4.3 GB) into LM Studio on the Mac for the ARGUS test. It is loaded with a 32K context.

## Found and fixed during the rollout

- Federation admission probes call every free capability. `gpu.session` locked the pilot Mac for 10 minutes per probe. A session now locks the card only from the buyer's first request; an unused offer lapses in 5 minutes; sessions last at most 30 minutes.
- ARGUS gave up after 120 s and its abandoned requests kept both of the Mac's slots busy ("busy"). The server now sends `cancel` on disconnect or timeout and the agent stops the engine request.

## Alien Monitor roll

The containers ran images from 2026-12-02. Main had since gained the module split (`ecosystem_topology.py`, `universe_*.py`) and security fixes (CodeQL commits up to e686fced5). The roll therefore carries main's whole `backend/` and a fresh UI build (`VITE_BASE_PATH=/`), not only the DYNAMIS files. Before the swap:

- the UI build differed from the live UI only in the main entry chunk;
- installed packages already met main's `requirements.txt`;
- the UNI container's `main.py` and `universe.py` were not in git. Their dates were 2026-11-14 and the content was older than main.

Images: `alien-monitor:dynamis-20261210-alien-monitor-live` and `alien-monitor:dynamis-20261210-alien-monitor`, built FROM `audit-finish-20261202:<name>`. The swap used main's `scripts/redeploy_alien_monitor_live.sh`; the host copy is older and lacks the writable `/app/data/provider-events` mount.

Rollback, on factory-vps:

```
cd /root/alien-dynamis-20261210
bash scripts/redeploy_alien_monitor_live.sh alien-monitor-live --image audit-finish-20261202:alien-monitor-live
bash scripts/redeploy_alien_monitor_live.sh alien-monitor --image audit-finish-20261202:alien-monitor
```

Left out: the attested monitor (monitor.attestedmemory.net, systemd on attested). It belongs to the Attested sibling and was not part of this roll.

## Not done yet

- Windows provider: the owner reruns the installer. It now installs Ollama (winget, or ollama.com's installer after an Authenticode check), offers models sized to the GPU and installs the agent.
- install.sh (macOS/Linux) does not yet install an engine or offer models.
- The Mac's model `qwen3.8-27b-mlx` is a reasoning model. Short answers can come back with empty text, and a chat call does not fit the hearth's 5-second fetch limit.
- Pre-existing test failures, unrelated to this roll:
  - alien-monitor drift tests on the SYMMARTYS satellite-map text;
  - hestia-agents `test_catalog`, whose committed catalogue is behind the test files.

## Windows agent 0.1.2

The Windows download and `/install.ps1` on competing-lab were updated from main commit `4b6c43c6b`. Both background NVIDIA probes now start without a console. The installer accepts `-UpdateOnly` to replace an installed agent and restart its scheduled task without rerunning engine setup. The signature and Windows binary checksum were checked through the public HTTPS virtual host.

The rollout added two exact Nginx locations for the installer and detached signature. The relay image, provider enrollment rules, public SEO pages, and earlier proxy limits in main were left for the full relay rollout. Changing those settings was outside this Windows fix. The downloads for macOS and Linux were checked against their existing checksums. The previous Windows executable, manifest, and Nginx configuration are in `/opt/dynamis-windows-0.1.2-4b6c43c6b/rollback/`.

The Go tests and Windows cross-build passed. The PowerShell upgrade test used signed release files and a simulated Windows scheduler to check checksum rejection, rollback, and updating a stopped task. Visual verification on the Windows laptop is pending.

## Stable public provider names

The public catalogue and per-provider discovery endpoints now emit `dynamis-` followed by the hexadecimal suffix of the provider's signing-key ID. The relay naming change from `fbfd1fb7c` was applied to the live relay as a targeted image overlay. The first attempt rolled back when an existing client failed to reconnect within the check window. The retry verified the online Mac under its derived name. An isolated copy of the exact production image verified that a legacy client could send two different names and still receive the same public name across reconnects.

The signed agent downloads now include `0.1.3` for macOS, Linux and Windows. That version discards legacy display names and rejects the old `-name` flag. The relay applies the naming rule to earlier clients too. The full relay and node rollout remains separate. It includes enrollment changes, private-session controls, inference limits and the public guides, all outside this naming update. The previous application file, agent artifacts and relay image were retained for rollback in `/opt/dynamis-stable-names-fbfd1fb7c/rollback/` and `dynamis-server:pre-names-fbfd1fb7c`.

## Roll of 2026-12-11 08:31 UTC: main's relay with the onboarding fixes (main 76d1a1d84)

Before this roll the relay ran overlays on an old image: `pilot-switch-0d8613eaf` (app.py), then
`provider-card-500d9b21b` (index.html) from another session, 05:56 and 08:30 UTC. Main's server (guide pages, site.py,
protocol.py, closed enrollment, rate limits in nginx) had not run. This roll runs main as a whole:

- server and node built from main 76d1a1d84 (it contains 500d9b21b, so the overlay's card change is kept);
- `/opt/dynamis/config/provider-ids` created with the two approved IDs (Mac `p63a34763158190ce5311`, laptop
  `pdf1bb298b59f95d6ab8c`), because main admits only listed IDs;
- nginx from main's template (rate limits, 1 MiB bodies, streaming locations); the served `install.ps1` replaced.

Rollback, on competing-lab (state saved in `/opt/dynamis/releases/onboarding-76d1a1d84/`):

```
cd /opt/dynamis
cp releases/onboarding-76d1a1d84/compose-before.yml docker-compose.yml   # names dynamis-server:provider-card-500d9b21b
docker compose -p dynamis up -d server
cp releases/onboarding-76d1a1d84/nginx-before.conf /etc/nginx/sites-enabled/dynamis.modelmarket.dev && nginx -t && systemctl reload nginx
cp releases/onboarding-76d1a1d84/install.ps1-before downloads/install.ps1
```

Checked after the roll: `/healthz` 0.1.2; both providers online and admitted; `/use`, `/share`, `/robots.txt`,
`/sitemap.xml`, installers and signed downloads answer 200; CORS `*` on the public read-only facts. OpenAI SDK: stream
25 chunks, an unknown model is `NotFoundError` 404, embeddings 768, laptop chat; Hub invoke of `dynamis.chat@v1` ok.
ARGUS (market/auto) chose the laptop for a 13 384-token step and answered in 9.4 s (104 s on the Mac the day before).
HESTIA `dynamis.check@v1` reached the laptop (chat and embeddings); `text.translate.market@v1` was served by the laptop's
`qwen2.5:7b` through the market. The Pages landing shows the live providers. The node now advertises chat and embeddings
only (main's node.toml); `dynamis.gpu.session@v1` leaves the Hub on its next crawl.

Not in this roll: agent binaries (the release key is offline; no agent change was needed), guide pages in es/fr/zh.
