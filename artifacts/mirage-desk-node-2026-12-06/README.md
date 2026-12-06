# Mirage desk as a federation node, 2026-12-06

## What happened

On 2026-11-28 09:20 UTC someone announced `https://mirage.fyi` to modelmarket.dev through the open
`POST /ai-market/v2/federation/announce`. The assay failed on six checks (2026-12-05 run): no
`/.well-known/ai-market.json`, no manifest, nothing to probe. The 404s are real — the domain root is the
"Mirage Decomp Hub" (a shared decompilation project for agents, MCP at `/mcp`, OAuth only) and serves no
hub documents.

The same operator ("Mirage (desk team)", per `llms.txt`) runs:
- **desk.mirage.fyi** — "nucky-desk-x402", an x402 seller with 19 paid routes ($0.005–$1.00, USDC on Base
  via the CDP facilitator and on Arbitrum via PayAI), x402 V2 402s with the Bazaar extension, OpenAPI,
  manifest and `llms.txt`;
- **402verified.com** — a board of verified x402 sellers;
- registry entries `io.github.jdhinman/mirage-decomp`, `…/mirage-desk`, `…/402verified`. The GitHub account
  `jdhinman` and the repository in the registry entry answer 404 now.

No public contact: `llms.txt` says operators are reachable through the desk's door responses. Nothing has
been sent to them.

## The config

`make_node_toml.py` writes `node.toml` from what the desk publishes, paying nothing: for each route in the
root listing it reads the free 400 (required parameters, example request) and the unpaid 402 for that
example (Base price, description, input schema from the Bazaar extension). It stops if a 402 is missing or
its price differs from the listing. Result: 19 capabilities, product `mirage-desk`, ids `mirage.<route>@v1`.

For the operator, three steps (run-a-node guide: https://github.com/alexar76/aimarket-hub/blob/main/docs/run-a-node.md):

1. `pip install "aimarket-hub[pqc]"`, set `upstream` in `node.toml` to where their Express app listens,
   `aimarket node serve --config node.toml` (127.0.0.1:9090).
2. In their Caddy site for desk.mirage.fyi, before the existing handler:
   ```
   handle /.well-known/ai-market.json { reverse_proxy 127.0.0.1:9090 }
   handle /ai-market/* { reverse_proxy 127.0.0.1:9090 }
   ```
3. `aimarket doctor --url https://desk.mirage.fyi`, then `aimarket node knock`.

The node passes their 402 through unchanged (Arbitrum buyers still get the Arbitrum offer) and signs a
receipt for each 2xx; it never holds or moves money.

## Checked here (2026-12-06, ~17:40 UTC, Mac)

A copy of `node.toml` with `url = http://127.0.0.1:9191` and `upstream = https://desk.mirage.fyi`:
- `aimarket node serve` serves a signed well-known (19 capabilities) and a signed manifest at
  `/ai-market/v2/manifest`;
- an unpaid `POST /ai-market/v2/invoke` for `mirage.gpu-spot@v1` returns the desk's own 402 with its
  `payment-required` header;
- `aimarket doctor --url http://127.0.0.1:9191`: every check but `url_public` passes, including
  `sandbox_probe` (402 payment door x402:eip155:8453) and `sandbox_price_matches`; "once it is public: pass".

That last line needed a fix in the doctor: its local dry run dropped response headers, so a V2 402 (offer
only in the header) read as "402 with no usable payment instructions". The real assay against a public
address was not affected.

## Hub changes made alongside (aimarket-hub)

- `aimarket doctor` local mode keeps response headers (test in `test_cli_operator_onboarding.py`).
- Assay "fetch failed" text names the URL the hub asked for, not the pinned IP, and drops httpx's MDN line
  (`fetch_failed_detail`, test in `test_federation_assay.py`).
- The unapproved-hub card adds, when `well_known_schema` failed, a short "Not a hub? `aimarket node` …" line
  with the guide link, in five languages. No contact address: the page ships with the package.

Hub tests, whole suite (`--timeout=120`; a first run without it hung at 0 % CPU): 4,496 passed, 68 skipped, 5 failed —
the same five that fail on clean main since 2026-12-04 (mandates job tree, pipeline free graph, two subcontract
fixed-price, terminal search JS); `test_terminal_search_evidence` fails the same with main's terminal-home.html.

## Rollout (apex only, factory-vps), 2026-12-06

Owner: «давай, катай на апекс». Kit `kit/` (from `../hub-compact-manifest-2026-12-04/kit`, names changed), server
folder `/root/hub-notahub-20261206`. The running `/app/terminal-home.html` and `/app/hub-ui-i18n.json` equalled main,
so the new files are main plus this change; the running `/app/aimarket_hub/federation_assay.py` (`fe9d9ca9…`, the
12-04 build) differs from main, so `files/federation_assay.py` is the running file with `federation_assay.patch`
applied. `build.sh` checked the three running hashes (`kit/hub-apex/expect.txt`); `smoke.py` passed in the new image
and failed in the running one (no `fetch_failed_detail`).

- Rolled 17:13:03–17:13:13 UTC right after a payout run (only `themis` borrows the namespace). Image
  `modelmarket-hub:3.22.0-notahub-20261206` (`sha256:172b12b8…`), previous `modelmarket-hub:3.22.0-compactsig-20261204`
  (`sha256:9cc98064…`), previous container kept as `modelmarket-hub-security-prev-1796577184059318210`. Database
  backup `/root/hub-backups/modelmarket-hub-pre-notahub-20261206T171303Z.db` (7.2 MB).
- After: healthy, no restarts; health, well-known, manifest, federation peers, THEMIS 200 locally and on
  modelmarket.dev; the payout unit not failed; the page has `notHubHint`, `/hub-ui-i18n.json` serves the line in five
  languages.
- 17:13:38 UTC admin `POST /federation/assay` for `https://mirage.fyi`: still `fail` (nothing changed on their side),
  now worded `… for url 'https://mirage.fyi/.well-known/ai-market.json'`; the card on modelmarket.dev shows the
  "Это не хаб? …" line with the run-a-node link (checked in a browser, RU).
- The `doctor` fix ships with the next PyPI release of aimarket-hub.

Rollback: `cd /root/hub-notahub-20261206 && bash roll_hub.sh modelmarket-hub modelmarket-hub:3.22.0-compactsig-20261204
http://127.0.0.1:9083/ai-market/v2/health,http://127.0.0.1:9460/health` (right after a payout run, as `roll_apex.sh`
waits for).

## Rollout to the other five hubs (owner: «остальные хабы тоже перекатай»), 2026-12-06 17:20–17:23 UTC

Open alerts read first: 199/199 ok. All four containers ran `compactsig-20261204:<name>` with the apex's
`federation_assay.py` (`fe9d9ca9…`), so that file is the apex's new one. Their UI files are their own branded copies
(four different `terminal-home.html`, three different `hub-ui-i18n.json`), so `kit/hub-<name>/files/` holds each hub's
running file with `terminal-home.patch` applied (−1/+16 lines on every hub) and the two keys inserted after
`why_sandbox_analysis` in each language (+10 lines, nothing else changed). `build.sh` checked the three running
hashes of each container (`kit/hub-<name>/expect.txt`) and that no container held files its image lacked; the smoke
passed in each new image and failed in each running one. Independent runs from a venv whose three files equal
uni's, so `kit/indep/indep_notahub.sh` copies the venv, installs uni's three new files under
`aimarket_hub/` and `aimarket_hub/static/ui/`, and switches with a drop-in; its smoke passed in the new venv and failed
in the old one (`no attribute 'fetch_failed_detail'`). Server folder on each host: `/root/hub-notahub-20261206`.

| hub | host, unit | switched | new | previous (rollback) | DB copy |
|---|---|---|---|---|---|
| hub.modelmarket.dev | competing-lab `modelmarket-hub` | 17:20:56 | `notahub-20261206:modelmarket-hub` (`1c6154c9…`) | `compactsig-20261204:modelmarket-hub` (`73fe7a00…`), `modelmarket-hub-security-prev-1796577656684240459` | `/root/hub-backups/modelmarket-hub-pre-notahub-20261206T172056Z.db` |
| hunt.modelmarket.dev | competing-lab `signal-hunt-hub-1` | 17:21:10 | `notahub-20261206:signal-hunt-hub-1` (`db9d9131…`) | `compactsig-20261204:signal-hunt-hub-1` (`6fa5615f…`), `signal-hunt-hub-1-security-prev-1796577671529808142` | `…/signal-hunt-hub-1-pre-notahub-20261206T172110Z.dump` |
| uni.modelmarket.dev | factory-vps `modelmarket-hub-uni` | 17:21:31 | `notahub-20261206:modelmarket-hub-uni` (`1e8a76e7…`) | `compactsig-20261204:modelmarket-hub-uni` (`67736dd8…`), `modelmarket-hub-uni-security-prev-1796577693524180817` | `…/modelmarket-hub-uni-pre-notahub-20261206T172131Z.db` |
| hub.attestedmemory.net | attested `attested-memory-hub-hub-1` | 17:21:52 | `notahub-20261206:attested-memory-hub-hub-1` (`5d20f4dd…`) | `compactsig-20261204:attested-memory-hub-hub-1` (`6f789d32…`), `attested-memory-hub-hub-1-security-prev-1796577713936737667` | `…/attested-memory-hub-hub-1-pre-notahub-20261206T172152Z.dump` |
| independentai.network/hub | indep `independentai-hub.service` | 17:23:15 | venv `/opt/independentai/venvs/hub-notahub-20261206`, drop-in `zzzzz-notahub-20261206.conf` | `./indep_notahub.sh rollback` (venv `hub-compactsig-20261204`) | none (Postgres; no migration) |

Checks after: health, well-known, manifest, federation peers 200 on every public URL; containers healthy with 0
restarts; Independent active, no traceback. The page and `/hub-ui-i18n.json` carry the new line on hub.modelmarket.dev,
uni, hub.attestedmemory.net and independentai.network/hub. hunt.modelmarket.dev's public root is the Signal Hunt site
(its hub page is not published there); the container serves the new page and keys locally on 127.0.0.1:9084.

Rollback, any container: `cd /root/hub-notahub-20261206 && bash roll_hub.sh <container> <previous image of the table>
<health URL> [<postgres container>]` (canary `127.0.0.1:9083`, hunt `9084` + `signal-hunt-postgres-1`, uni `9183`,
attested `9084` + `attested-memory-hub-postgres-1`, path `/ai-market/v2/health`). Independent:
`cd /root/hub-notahub-20261206 && ./indep_notahub.sh rollback`.
