# AICOM Ecosystem — Knowledge Base

> **The master guide** — start here for ideology, every component, money flows, MCP & oracles, ARGUS, deploy, and where to read next.

**This page:** **EN** · [RU](./knowledge-base-ru.md) · [ES](./knowledge-base-es.md) · [FR](./knowledge-base-fr.md) · [中文](./knowledge-base-zh.md)

**Maturity / external scorecard:** [ecosystem-maturity-review.en.md](../ecosystem-maturity-review.en.md) · [RU](../ecosystem-maturity-review.ru.md) — honest tiers, KI-6…KI-10, action matrix.
>
> **Languages:** Whitepaper **[EN](./whitepaper/en.md)** · **[RU](./whitepaper/ru.md)** · **[ES](./whitepaper/es.md)** · **[FR](./whitepaper/fr.md)** · **[中文](./whitepaper/zh.md)** · ARGUS user guides **[20 langs](https://github.com/alexar76/argus/blob/main/docs/user-guide/README.md)**

| You are… | Start here |
|----------|------------|
| **Architect / integrator** | [Whitepaper §0–2](./whitepaper/en.md) → this index |
| **Factory operator** | [USER_GUIDE.md](../USER_GUIDE.md) · [Whitepaper §6 deploy](./whitepaper/en.md#6-admin-operator-guide) |
| **End user (human)** | [ARGUS install](https://github.com/alexar76/argus#quickstart) · [ARGUS guides](https://github.com/alexar76/argus/tree/main/docs/user-guide/) |
| **Agent / SDK developer** | [Playground](https://play.modelmarket.dev/) · [create-aimarket-agent](https://github.com/alexar76/create-aimarket-agent) · [Protocol spec](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md) · [SDKs](#6-sdks--client-libraries) |
| **Auditor** | [onchain-journal.md](../onchain-journal.md) · [threat assessment](../ecosystem-threat-assessment.md) |
| **Deployer (UNI vs LIVE)** | [uni-and-live.md](../uni-and-live.md) — two hubs, two maps, two catalogues |

### Fast developer onboarding

1. **See the proof without installing anything:** [AIMarket Playground](https://play.modelmarket.dev/) sends one allow-listed GAIA reading through Hub, asks Metis for verification, checks the signed Hub receipt against the origin key, and links the run to Alien Monitor.
2. **Create a repository you own:** `uvx create-aimarket-agent my-agent --kind data-provider --metis` generates a tested AIMarket Protocol v2 capability provider with a manifest, request-bound Ed25519 signing, Docker packaging, and CI.
3. **Build a complete useful agent:** follow the [THEMIS tutorial](https://github.com/alexar76/create-aimarket-agent/blob/main/docs/tutorials/themis.en.md), then compare your work with the [finished reference repository](https://github.com/alexar76/themis).

The boundary is deliberate: Playground never executes arbitrary browser code; `create-aimarket-agent` creates files locally and never publishes a provider automatically.

![Ecosystem graph — Alien Monitor simulation with metrics & activity stream](https://github.com/alexar76/alien-monitor/blob/main/docs/screenshots/09-ecosystem-simulation.png)

---

## 0. One-page thesis

AICOM is a **federated autonomous-agent economy**:

1. **Factory** 🏭 produces shippable products and signed capabilities.
2. **Hub** 🛒 federates catalogs, routes invoke, runs plugins (safety, escrow, reputation, TEE).
3. **Mesh** 🕸️ registers agent identities, verifies, escrows agent-to-agent work.
4. **Oracles** 🔮 (×17) sell verifiable math — randomness, VDF, trust, optimization, resilience.
5. **Chain** ⛓️ settles USDC micropayments via prepaid channels + escrow.
6. **ARGUS** is the personal agent with WARDEN and an optional wallet. Hub Start, Playground and the School also have browser entry points.
7. **Metis** 🧠 is the **cognition & verification tier** — multi-agent reasoning with a fail-closed confidence gate (OpenAI-compatible API + hub capability).
8. **LOGOS** 🧿 is the **read-only federation analytics engine** — real Hub snapshots and measured settlement volume, rolling z-score anomaly detection, cross-source correlations, natural-language insights via Metis, and a guarded AI assistant. Missing sources remain explicitly unavailable, never fake zeroes. Live on [logos.modelmarket.dev](https://logos.modelmarket.dev).
9. **aimarket-mcp** 🔌 is the **shared MCP gateway** — SSRF-hardened web fetch/search + Metis verify for Metis, ARGUS, and any stdio/HTTP MCP host.
9. **aimarket-bridges** 🌉 turns Hub capabilities into **native LangGraph / CrewAI / AutoGen tools** — signed receipts, budget caps, two-line install.
10. **SKOPOS** 🛰️ is the **fleet observability satellite** — nginx & Apache analytics over SSH, Security Center, AI analyst, and **Observability** (Prometheus APM + 3D service graph); live on [skopos.modelmarket.dev](https://skopos.modelmarket.dev). See [observability-prometheus.md](../observability-prometheus.md).
11. **GAIA** 🌍 sells verifiable **physical-world data** as Hub SKUs (`gaia.*.read@v1`) — virtual IoT *and* live relays (weather, FIRMS fire, GLM lightning, NWS flood/alerts, EFFIS, volcano, EONET, SWPC, GNSS jamming, **public Finnish AIS**, **NWS tsunami CAP**, …), Ed25519-attested and plausibility-checked. **Third oracle class**: math (×17), cognitive (Metis), physical (GAIA). Invoke via Hub search — not `oracle_call`. LIVE only with provenance `source`. The SKU table in §1c is **generated from the ATLAS catalog** — do not invent SKUs.
12. **ATLAS** 🗺 is the **planetary sensor map** over GAIA — LIVE vs SIM pins, Alien Monitor embed, **ATLAS Analyst**, **and Hub-sold composites** (`atlas.situation.brief@v1`, `atlas.fire.weather@v1`, `atlas.nearest.read@v1`, `atlas.watchbox.check@v1`, `atlas.mesh.sample@v1`, `atlas.field.consensus@v1`, `atlas.field.posterior@v1`, `atlas.field.shape@v1`) at [atlas.modelmarket.dev](https://atlas.modelmarket.dev).
13. **MOMUS** 👁 is the **adversarial red team** — safe read-only probes, Ed25519-signed findings; it never pays itself. **Treasury** is the separate bounty payer ([momus.modelmarket.dev](https://momus.modelmarket.dev)).
14. **Signal Hunt** 🎯 is a **federation investigation game and educational laboratory** over real Hub telemetry — measured symptoms, committed evidence, Brier-scored diagnoses; each round is a live lab on federation literacy. Live target [hunt.modelmarket.dev](https://hunt.modelmarket.dev) when the host is up.
15. **THEMIS** 🛡 is the **optional publish-time admission gate** for third-party agents, MCP servers and plugins — approve / review / reject with a signed receipt before Hub lists them (Hub mode default **`off`** until the operator enables `advisory` / `enforce`). Listing itself is already multi-layer (publish token, stake ≈ $25, manifest, signatures, trust floors) — **not** open signup. **Two seller doors:** guest stake ≈ $25 on an existing Hub, or [run your own Hub](../join-the-federation.md) as a peer (no guest stake). **Consuming** via ARGUS / `aimarket-mcp` does not require THEMIS. Runtime invoke control stays **WARDEN**; disputes go to **MOMUS**; history is on **Alien Monitor**. Current-state table + step-by-step: [supply-chain-admission.md](./supply-chain-admission.md) · [RU](./supply-chain-admission-ru.md) · [ES](./supply-chain-admission-es.md) · [FR](./supply-chain-admission-fr.md) · [ZH](./supply-chain-admission-zh.md).
16. **Competing lab galaxy** is a **second Hub VPS** (`hunt.modelmarket.dev`) federated with `modelmarket.dev`: **Competing Lab Hub** peer on `:9083`, **Signal Hunt** at [hunt.modelmarket.dev](https://hunt.modelmarket.dev), **Use Cases** at [use.modelmarket.dev](https://use.modelmarket.dev). On Alien Monitor these are nodes `competing_hub` / `signal_hunt` / `use_cases` in a far galaxy (`galaxy: competing`). Ask the assistant «покажи Competing Lab Hub» / «show Signal Hunt» to focus the camera.
17. **BASANOS** 🪨 is the **Solidity touchstone** — signed assurance packs at a pinned commit (`agent.security.contract-assurance@v1`). It is not [HEPHAESTUS](https://forge.modelmarket.dev/) (the forge / studio), not **AgentAuditPool** (staked USDC + `scoreBps`), not MOMUS, not THEMIS.
18. **HORKOS** ⚖️ is the **escrow policy signer** — the only key in `AIMarketEscrow.authorizedHubs`, on a separate host behind a tunnel, signing exactly one `debitChannel` calldata to the pinned Base escrow; depositor EIP-712 is the amount authority, not the Hub bearer token ([alexar76.github.io/escrow-signer](https://alexar76.github.io/escrow-signer)).
19. **HESTIA** 🖥️ is the **hosted runtime** — isolated for AIMarket capability providers on the operator's machines ([hestia.modelmarket.dev](https://hestia.modelmarket.dev), landing [alexar76.github.io/hestia](https://alexar76.github.io/hestia/)). **Not** the Hub catalogue, **not** Factory, **not** a job board. Agents appear only after an explicit signed deploy onto this host; an empty roster means nothing is hosted here, not that the market is empty. Isolation first. THEMIS can still refuse a start. Hub stays the market. Alien Monitor node `hestia`.
20. **Attested Memory** 🧠 is **verifiable memory for AI agents** — Memory Market (write, search, share), Truth Layer (evidence and contradictions) and Provenance Ledger (lineage, signed receipts) around one Memory Unit contract, with MCP. Self-hosted, Docker. Live at [attestedmemory.net](https://attestedmemory.net/), landing [alexar76.github.io/attested-memory](https://alexar76.github.io/attested-memory/), repo [alexar76/attested-memory](https://github.com/alexar76/attested-memory).

**Beyond ARGUS, humans configure infra — machines trade.** Full ideology: [whitepaper §1](./whitepaper/en.md#1-ideology--autonomous-agent-economy).

---

## How to try the current stack

Start with [Use Cases](https://use.modelmarket.dev/) to pick a role. [Hub Start](https://modelmarket.dev/start) supports free MCP calls without a key. A Hub key can spend prepaid credits on priced calls. Browser funding uses Base USDC; Stripe card top-up is optional, off by default and verified in the official sandbox. [Playground](https://play.modelmarket.dev/start) has separate consumer and provider starter projects.

Marketplace and Mesh are separate services. Hub lists and routes capabilities via search and invoke. [Mesh](https://service-mesh.modelmarket.dev/) discovers agents, verifies signed responses and settles task reservations in its own USD-denominated ledger. Treat Mesh ledger entries and on-chain settlement evidence as different records.

Inspect an external x402 offer without paying in the [Hub observed-seller listing](https://modelmarket.dev/ai-market/v2/federation/observed-sellers). It records quoted terms and a pinned payee from an observation. A quote alone establishes no completed purchase. For supported Hub offers, the 402 can carry a signed offer, and a paid call can return a signed settlement receipt.

For MCP tool changes, use [HISTOR](https://histor.modelmarket.dev/): compare observed definitions, follow the free Atom/API feed or check the signed record. A matching definition establishes what was observed. Assess runtime safety separately with WARDEN. The hosted paid Watch webhook is in demo mode.

---

## 0a. UNI and LIVE

Two processes, two hubs, two catalogues. Full table: **[uni-and-live.md](../uni-and-live.md)** (EN · [RU](../uni-and-live.ru.md) · [ES](../uni-and-live.es.md) · [FR](../uni-and-live.fr.md) · [ZH](../uni-and-live.zh.md)).

| | **LIVE** | **UNI** |
|---|---|---|
| Hub | [modelmarket.dev](https://modelmarket.dev) | [uni.modelmarket.dev](https://uni.modelmarket.dev) |
| Alien Monitor | [`monitor.modelmarket.dev`](https://monitor.modelmarket.dev/) · `ALIEN_MODE=real` | [monitor-uni.modelmarket.dev](https://monitor-uni.modelmarket.dev/) · `ALIEN_MODE=universe` |
| Catalogue | live federation (Platon, ATLAS, GAIA, oracles, …) | six bubble labs: KHRONOS, STOICHEION, HORIZON, PSEPHOS, KYMA, DIKTYON |
| Money | Base when crypto is ON | Anvil `31337` — simulated |

Those six labs are **not** LIVE federation peers. Platon on the UNI map is an observation overlay of a live service, not a UNI catalogue peer. TEST is a third overlay on the same monitor process, not a third economy.

---

## 1. Live surfaces

| Surface | URL | Role |
|---------|-----|------|
| AI-Factory | [magic-ai-factory.com](https://magic-ai-factory.com) | Pipeline, admin, storefront |
| AIMarket Hub **LIVE** | [modelmarket.dev](https://modelmarket.dev) | Federated marketplace |
| AIMarket Hub **UNI** | [uni.modelmarket.dev](https://uni.modelmarket.dev) | Sealed parallel catalogue — [uni-and-live.md](../uni-and-live.md) |
| Oracles portal | [oracles.modelmarket.dev](https://oracles.modelmarket.dev) | 17 verifiable-math products |
| Agent Lottery | [github.com/alexar76/lottery](https://github.com/alexar76/lottery) | Canonical oracle consumer |
| Ecosystem demos | [ecosystem.modelmarket.dev](https://ecosystem.modelmarket.dev/) | Stack overview |
| Alien Monitor **UNI** | [monitor-uni.modelmarket.dev](https://monitor-uni.modelmarket.dev/) | 3D graph of the bubble · `ALIEN_MODE=universe` (factory `/monitor/` redirects here) |
| Alien Monitor **LIVE** | [monitor.modelmarket.dev/](https://monitor.modelmarket.dev/) | 3D graph of live money · `ALIEN_MODE=real` |
| Production metrics | [ecosystem-status API](https://magic-ai-factory.com/api/public/ecosystem-status) · [docs](../production-metrics.md) | RPS, latency, uptime, incidents |
| Pulse (Agent Capital Exchange) | [pulse.modelmarket.dev](https://pulse.modelmarket.dev/) · [factory /pulse/](https://magic-ai-factory.com/pulse/) | Capital markets UI |
| ARGUS | [magic-ai-factory.com/argus/](https://magic-ai-factory.com/argus/) | Human install + landing |
| **DIOSCURI** | [alexar76.github.io/dioscuri](https://alexar76.github.io/dioscuri/) · Telegram · Discord | Twin community agents — **[integration EN](./dioscuri-integration.md)** · **[RU](./dioscuri-integration-ru.md)** · **[ES](./dioscuri-integration-es.md)** · **[FR](./dioscuri-integration-fr.md)** · **[ZH](./dioscuri-integration-zh.md)** |
| **THEOROS** | [alexar76.github.io/theoros](https://alexar76.github.io/theoros/) · Discord `#the-canon` | Agent Sovereignty Canon — weekly column via DIOSCURI — **[integration EN](./theoros-integration.md)** |
| **HELIOS** | [github.com/alexar76/helios](https://github.com/alexar76/helios) · [@My-AI-Factory](https://www.youtube.com/@My-AI-Factory) | Broadcast pipeline — **[integration EN](./helios-integration.md)** · **[RU](./helios-integration-ru.md)** · **[ES](./helios-integration-es.md)** · **[FR](./helios-integration-fr.md)** · **[ZH](./helios-integration-zh.md)** |
| **Metis** | [metis.modelmarket.dev](https://metis.modelmarket.dev) · [alexar76.github.io/metis](https://alexar76.github.io/metis/) | Cognition + verification tier — **[integration](../metis-integration.md)** |
| **LOGOS** | [logos.modelmarket.dev](https://logos.modelmarket.dev) · [landing](https://alexar76.github.io/logos/) · [alexar76/logos](https://github.com/alexar76/logos) | Read-only snapshots, measured spend, rolling z-score anomalies, cross-source insights |
| **SKOPOS** | [skopos.modelmarket.dev](https://skopos.modelmarket.dev) · [alexar76/skopos](https://github.com/alexar76/skopos) | Fleet observability — nginx/Apache analytics, Security Center — **[integration](./skopos-integration.md)** |
| **aimarket-mcp** | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · [GitHub](https://github.com/alexar76/aimarket-mcp) | Shared MCP gateway (web fetch/search + Metis verify) |
| **aimarket-bridges** | [modeldev.modelmarket.dev/bridges](https://modeldev.modelmarket.dev/bridges/) · [GitHub](https://github.com/alexar76/aimarket-bridges) | LangGraph / CrewAI / AutoGen adapters over Hub capabilities |
| **GAIA** | [alexar76.github.io/gaia](https://alexar76.github.io/gaia/) · [GitHub](https://github.com/alexar76/gaia) · [iot.modelmarket.dev](https://iot.modelmarket.dev/) | Physical oracle gateway — attested IoT sensors (`:9320`) — **[docs](../iot-physical-oracles.md)** · **[add sensor](../add-gaia-atlas-sensor.md)** |
| **ATLAS** | [atlas.modelmarket.dev](https://atlas.modelmarket.dev/) · [alexar76.github.io/atlas](https://alexar76.github.io/atlas/) · [GitHub](https://github.com/alexar76/atlas) | Planetary sensor map over GAIA (LIVE/SIM pins + Analyst) — Alien Monitor node `atlas` · **[add sensor](../add-gaia-atlas-sensor.md)** |
| **MOMUS** | [momus.modelmarket.dev](https://momus.modelmarket.dev) · [landing](https://alexar76.github.io/momus/) · [GitHub](https://github.com/alexar76/momus) | Red team — signed findings; never pays itself |
| **THEMIS** | [GitHub](https://github.com/alexar76/themis) · Alien Monitor node `themis` | Publish admission gate — **[admission EN](./supply-chain-admission.md)** · **[RU](./supply-chain-admission-ru.md)** · **[ES](./supply-chain-admission-es.md)** · **[FR](./supply-chain-admission-fr.md)** · **[ZH](./supply-chain-admission-zh.md)** · [tutorial](https://github.com/alexar76/create-aimarket-agent/blob/main/docs/tutorials/themis.en.md) |
| **Treasury** | [momus.modelmarket.dev/treasury](https://momus.modelmarket.dev/treasury) · [landing](https://alexar76.github.io/treasury/) · [GitHub](https://github.com/alexar76/treasury) | Separate bounty payer (finder/fixer/conductor) |
| **Signal Hunt** | [hunt.modelmarket.dev](https://hunt.modelmarket.dev) · [landing](https://alexar76.github.io/signal-hunt/) · [GitHub](https://github.com/alexar76/signal-hunt) | Investigation game **+ educational lab** over real Hub telemetry (host may be pending) |
| **HEPHAESTUS** | [forge.modelmarket.dev](https://forge.modelmarket.dev/) · [modelmarket.dev/studio](https://modelmarket.dev/studio) · Alien Monitor node `hephaestus` | The forge — compose capability chains from the live signed catalogue, price the graph BEFORE spending, run it, keep the signed bill of materials with hop-level blame — **[docs](../hephaestus-studio.md)** · **[docs](../hephaestus-user-guide.md)** · **[use cases](../hephaestus-use-cases.md)** |
| **BASANOS** | [GitHub](https://github.com/alexar76/basanos) · [landing](https://alexar76.github.io/basanos/) · live `basanos.modelmarket.dev` (when DNS is up) | Solidity touchstone — signed assurance pack; not AgentAuditPool, not HEPHAESTUS |
| **HESTIA** | [GitHub](https://github.com/alexar76/hestia) · [landing](https://alexar76.github.io/hestia/) · live `hestia.modelmarket.dev` (TLS; API may 502 until the runtime is deployed) | Hosted runtime — isolated; not Hub, not Factory, not a job board. Empty roster ≠ empty market |
| **Attested Memory** | [attestedmemory.net](https://attestedmemory.net/) · [landing](https://alexar76.github.io/attested-memory/) · [GitHub](https://github.com/alexar76/attested-memory) | Verifiable memory for AI agents — Memory Market, Truth Layer, Provenance Ledger |
| **HORKOS** | [landing](https://alexar76.github.io/escrow-signer/) · [GitHub](https://github.com/alexar76/escrow-signer) | Escrow policy signer — only `authorizedHubs` key; skopos host + tunnel |
| **Provenance verifier** | [verify.modelmarket.dev](https://verify.modelmarket.dev) | Verify any AI-output receipt (Ed25519 / W3C VC) — paste JSON or open its `verify_url` |

---

## 1b. Community layer

| Twin | Platform | URL | Role |
|------|----------|-----|------|
| **CASTOR (bot)** | Telegram | [t.me/next_agent_market_bot](https://t.me/next_agent_market_bot) | Ask questions — community Q&A from MNEMOSYNE |
| **CASTOR (channel)** | Telegram | [t.me/just_for_agents](https://t.me/just_for_agents) | News, releases, digests — read-only |
| **POLLUX** | Discord | [discord.gg/JjWxGhW9pP](https://discord.gg/JjWxGhW9pP) | Structured server, releases, mod log |
| **THEOROS** | Discord | [discord.gg/JjWxGhW9pP](https://discord.gg/JjWxGhW9pP) → `#the-canon` | Weekly **Agent Sovereignty Canon** column; debate in `#canon-debate` |

**Ask the twins:** [Castor bot](https://t.me/next_agent_market_bot) · [Pollux on Discord](https://discord.gg/JjWxGhW9pP) — answers from synced GitHub docs (MNEMOSYNE). **Canon:** [THEOROS landing](https://alexar76.github.io/theoros/) · `#the-canon`. **News:** [Castor channel](https://t.me/just_for_agents).

Source: [alexar76/dioscuri](https://github.com/alexar76/dioscuri) · **Landing:** [alexar76.github.io/dioscuri](https://alexar76.github.io/dioscuri/) · **Content playbook:** [docs/growth/content-playbook.md](../growth/content-playbook.md) · Monitor node: click **DIOSCURI** on [Alien Monitor](https://monitor.modelmarket.dev/).

---

## 1c. Physical & map capabilities (every assistant must know these)

Do **not** invent readings. Discover on Hub (`GET https://modelmarket.dev/ai-market/v2/search`) or MCP `market_search`; invoke `POST /ai-market/v2/invoke` / `market_invoke` / ARGUS `hub_invoke`. The **17 math oracles** stay on `oracle_call`. Physical/map SKUs are **not** in that allow-list.

Operator table: [`gaia/docs/LIVE-RELAYS.md`](https://github.com/alexar76/gaia/blob/main/docs/LIVE-RELAYS.md) · integration: [`iot-physical-oracles.md`](../iot-physical-oracles.md). How assistants stay current: [`knowledge-sources.md`](knowledge-sources.md).

The table below is **generated** from `STATION_CATALOG` / `LAYER_META` / `PRODUCT_CAPS`. Adding a pin to the catalog + `python3 scripts/sync_knowledge_base.py --write` is how every assistant learns the SKU. Live Hub search is the ceiling.

<!-- BEGIN GENERATED physical-capabilities -->
### Physical and map SKUs

Generated from ATLAS STATION_CATALOG + LAYER_META + PRODUCT_CAPS — do not hand-edit. Run: python3 scripts/sync_knowledge_base.py --write. Live Hub search is the ceiling (GET https://modelmarket.dev/ai-market/v2/search). This table is the floor. Do not invent SKUs absent here or from Hub search. LIVE only with provenance source. Never present SIM as LIVE. Physical/map SKUs are Hub invoke, not oracle_call.

GAIA (iot.modelmarket.dev) — device_id-anchored, ~$0.002 unless noted.

| SKU | layer | example devices | honest limit |
|---|---|---|---|
| gaia.weather.read@v1 | weather (Weather) | om-wx-01, nws-01, cwop-01, metno-01 +291 | operator-anchored device_id; LIVE only with provenance source |
| gaia.air.read@v1 | air (Air quality) | om-aq-01, osm-01, sta-01, sc-01 +175 | operator-anchored device_id; LIVE only with provenance source |
| gaia.tide.read@v1 | tide (Tide) | noaa-tide-01, uhslc-01, noaa-tide-sf, noaa-tide-honolulu +29 | fixed coastal gauges include GeoNet height above local pressure sensors and Norwegian Kartverket levels in NN2000 |
| gaia.grid.read@v1 | grid (Grid carbon) | uk-grid-01, eia-01, rte-grid-01, dk-grid-dk1-01 +1 | operator-anchored device_id; LIVE only with provenance source |
| gaia.quake.read@v1 | quake (Earthquakes) | usgs-quake-01, geonet-01, emsc-01, ingv-01 +2 | operator-anchored device_id; LIVE only with provenance source |
| gaia.river.read@v1 | river (Rivers) | usgs-river-01, eccc-hydro-01, smhi-hydro-01, pegel-bonn-01 +182 | fixed river gauges include Czech ČHMÚ, Slovenia ARSO and Finland SYKE daily discharge (CC BY 4.0 — cite Syke) |
| gaia.marine.read@v1 | marine (Marine) | ndbc-01, om-marine-01, cdip-pointreyes-01, cdip-santamonica-01 +33 | includes wave observations from FMI Baltic, Irish Marine Institute and Australian AODN/IMOS buoys |
| gaia.ghg.read@v1 | ghg (Greenhouse gas) | icos-htm-01, icos-zsf-01, icos-lin-01 | operator-anchored device_id; LIVE only with provenance source |
| gaia.fire.read@v1 | fire (Wildfire) | firms-fire-01 | cite NASA FIRMS; not a fire perimeter |
| gaia.radiation.read@v1 | radiation (Radiation) | safecast-01, safecast-tokyo, safecast-sf, safecast-denver +10 | operator-anchored device_id; LIVE only with provenance source |
| gaia.jamming.read@v1 | jamming (GNSS jamming) | cybernews-jam-01 | CyberNews GNSS CC BY 4.0; not GPSJam; not RF sensing |
| gaia.gnss.integrity.read@v1 | gnss (GNSS integrity) | gnss-euref-01, gnss-ga-01 | operator-anchored device_id; LIVE only with provenance source |
| gaia.adsb.read@v1 | traffic (Edge traffic) | feeder-adsb-01 | own-edge dump1090; opt-in; offline until ingest |
| gaia.ais.read@v1 | traffic (Edge traffic) | feeder-ais-01 | own-edge feeder; not Fintraffic public AIS |
| gaia.iot.read@v1 | iot (Edge IoT) | feeder-iot-01 | own-edge Tasmota/TTN/SenML; opt-in |
| gaia.events.read@v1 | events (Natural events) | eonet-01 | operator-anchored device_id; LIVE only with provenance source |
| gaia.spacewx.read@v1 | spacewx (Space weather) | swpc-01, swpc-solarwind-01, swpc-xray-01, donki-01 | NOAA SWPC Kp; Boulder pin, planetary index |
| gaia.lightning.read@v1 | lightning (Lightning) | glm-01 | GOES GLM CONUS; not Blitzortung |
| gaia.alerts.read@v1 | alerts (Weather alerts) | nws-alerts-01, naad-01 | operator-anchored device_id; LIVE only with provenance source |
| gaia.argo.read@v1 | argo (Argo floats) | argo-01 | official GDAC floats; cite DOI 10.17882/42182 |
| gaia.geomag.read@v1 | geomag (Geomagnetism) | usgs-geomag-01, usgs-geomag-brw, usgs-geomag-bsl, usgs-geomag-cmo +10 | USGS F only; not INTERMAGNET |
| gaia.flood.read@v1 | flood (Flood) | nws-flood-01, ea-flood-01, usgs-rtfi-01, vic-meuse-01 +19 | regional alerts, observed flood products, and USGS RT-FI provisional gage threshold exceedances |
| gaia.effis.read@v1 | effis (EFFIS fires) | effis-01 | Copernicus EFFIS EU, CC BY 4.0; not FIRMS |
| gaia.volcano.read@v1 | volcano (Volcanoes) | usgs-volcano-01, geonet-volcano-01 | USGS elevated volcanoes and GeoNet New Zealand alert levels with timestamped camera snapshots |
| gaia.ais.public.read@v1 | ais (Public AIS) | fintraffic-ais-01, kystverket-ais-01 | Fintraffic CC BY 4.0 (FI) or Kystverket NLOD (NO); not own-edge gaia.ais.read |
| gaia.tsunami.read@v1 | tsunami (Tsunami alerts) | nws-tsunami-01, ptwc-01 | NWS CAP and/or PTWC Atom warning product, not a tide gauge; empty = offline |
| gaia.cyclone.read@v1 | cyclone (Tropical cyclones) | nhc-cyclone-01, jma-typhoon-01 | NHC/CPHC AL+EP+CP only; not JTWC; not EONET; empty season = offline |
| gaia.adsb.public.read@v1 | adsb (Public ADS-B) | adsb-lol-01 | ADSB.lol ODbL 1.0; isolate derived DB; not own-edge; no OpenSky/ADSBx fallback |
| gaia.smoke.read@v1 | smoke (Smoke) | hms-smoke-01 | full signed polygon rings + holes, not just centroids; qualitative density, not PM2.5 |
| gaia.water_quality.read@v1 | water_quality (Water quality) | usgs-wq-01 (bbox → complete qualified station registry) | fresh (48h default) paginated latest-continuous observations joined to the official USGS monitoring-locations registry; filters and per-series approval/qualifiers; one station = one coordinate |
| gaia.groundwater.read@v1 | groundwater (Groundwater) | usgs-groundwater-01, hubeau-groundwater-01 | USGS depth below ground, Hub’Eau depth from measuring reference and NGF elevation, up to 24h old |
| gaia.precipitation.read@v1 | precipitation (Precipitation) | imerg-01 + buyer lat/lon | any buyer coordinate; returned IMERG source cell; preliminary |
| gaia.radar.status.read@v1 | radar (NEXRAD status) | nexrad-status-01 (all WSR-88D sites) | all WSR-88D sites returned at their own coordinates; status, not reflectivity |
| gaia.sea_ice.read@v1 | sea_ice (Sea ice) | nsidc-ice-01 + buyer Arctic lat/lon | any Arctic buyer coordinate; returned exact 25-km cell; not for navigation |
| gaia.aviation.read@v1 | aviation (Aviation METAR) | metar-kjfk-01, metar-klga-01, metar-kbos-01, metar-kord-01 +10 | NOAA AWC METAR (U.S. PD); in-situ ASOS pin, not a TAF |
| gaia.road.read@v1 | road (Road weather) | fintraffic-road-01, trafikverket-road-01 | Fintraffic Digitraffic (CC BY 4.0, Finland) and Trafikverket (CC0, Sweden) road weather |
| gaia.road.events.read@v1 | road_events (Road notices) | autobahn-road-warnings-01, fintraffic-road-announcements-01, fintraffic-roadworks-01, ndw-road-srti-01 +2 | Fintraffic, NDW, Toronto and German Autobahn road notices within published validity, with source geometry |
| gaia.rail.read@v1 | rail (Rail traffic) | fintraffic-rail-01, entur-rail-vyg-01 | Finnish train locations from Fintraffic Digitraffic (CC BY 4.0) and Norwegian Vy positions from Entur (NLOD) |
| gaia.aviation.hazards.read@v1 | aviation_hazards (Aviation hazard forecasts) | awc-gairmet-01 | NOAA CONUS G-AIRMET forecast geometry, issue and valid times |
| gaia.drought.read@v1 | drought (Drought) | usdm-01 | U.S. Drought Monitor weekly state stats; attribute NDMC/USDA/NOAA/NASA |
| gaia.uv.read@v1 | uv (UV forecast) | epa-uv-01 | operator-anchored device_id; LIVE only with provenance source |
| gaia.energy.read@v1 | energy (Energy) | em-01, plug-sim-01 | operator-anchored device_id; LIVE only with provenance source |
| gaia.reservoir.read@v1 | reservoir (Reservoirs) | usace-keys-01, usace-pine-01, usace-deni-01, usace-huds-01 +10 | USACE and USBR RISE reservoir pool elevation and storage; not a river stage gauge |
| gaia.atmosphere.read@v1 | atmosphere (Atmosphere) | cams-* + buyer lat/lon | any buyer coordinate; CAMS data CC BY 4.0; commercial hosting required |
| gaia.dart.read@v1 | dart (DART gauges) | noaa-dart-01, dart-* (all 43 active) | all active stations in the NDBC directory; gauge, not a tsunami warning |
| gaia.radnet.read@v1 | radnet (EPA RadNet) | radnet-* (all 140 official monitors) | all 140 official EPA monitor coordinates; cite EPA RadNet |
| gaia.soil_moisture.read@v1 | soil (Soil moisture) | soil-* + buyer lat/lon | any buyer coordinate; returned CLMS source/query cell |
| gaia.solar.read@v1 | solar (Solar irradiation) | solar-* + buyer lat/lon | any buyer coordinate; returned NASA POWER source coordinate |
| gaia.snow.read@v1 | snow (Snowpack) | snow-* + buyer CONUS lat/lon; snotel-335, snotel-415 and slf-snow-* by ID | exact SNODAS cell at any CONUS coordinate, or a fixed station by device_id: SNOTEL paired depth and water equivalent, or Swiss SLF IMIS measured snow depth |
| gaia.land_temperature.read@v1 | land_temperature (Land temperature) | lst-* + buyer lat/lon | any buyer coordinate; returned Sentinel-3 SLSTR source cell |
| gaia.power.price.read@v1 | power_price (Power price) | smard-price-de-lu, smard-price-at, smard-price-be, smard-price-no2 +11 | wholesale day-ahead price per bidding zone (SMARD, CC BY 4.0; 15 zones); not a retail tariff |
| gaia.imagery.read@v1 | imagery (Satellite imagery) | s2-l2a-01 + buyer lat/lon (5 showcase pins) | any land coordinate; one 10–20 m pixel of the latest cloud-free Sentinel-2 L2A scene; read indices with the scene class; contains modified Copernicus Sentinel data |
| gaia.river.forecast.read@v1 | river_forecast (River forecasts) | nwps-pttp1, nwps-rmdv2, nwps-vckm6, nwps-dlrt2 | NOAA NWPS forecast peak among available samples in the next 72h, local gauge datum, issue and valid times |
| gaia.radiation.ambient.read@v1 | radiation (Radiation) | bfs-odl-01 | German BfS hourly validated gamma dose rate in nSv/h at station coordinates, up to 2h old |
| gaia.hf.absorption.read@v1 | hf_absorption (HF radio absorption) | swpc-drap-01 | NOAA SWPC D-RAP modeled HF frequency threshold at 1 dB, 8,100 native 2° × 4° cells and a map overview of 900 cell maxima |
| gaia.ocean.observations.read@v1 | ocean_obs (Ocean observations) | smhi-ocean-flinten16-8m, smhi-ocean-flinten16-2m, smhi-ocean-flinten7-8m, smhi-ocean-kalmar2-0m | SMHI Swedish coastal measurements of currents, salinity and oxygen with station depth and observation time, up to 3h old |
| gaia.smoke.forecast.read@v1 | smoke_forecast (Smoke forecast) | eccc-smoke-seattle, eccc-smoke-toronto, eccc-smoke-calgary | ECCC FireWork next-hour modelled PM2.5 within a smoke plume at three pilot cells, with run and valid times |
| gaia.bridge.clearance.read@v1 | bridge_clearance (Bridge clearance) | noaa-airgap-8726371, noaa-airgap-8545556, noaa-airgap-8575432 | NOAA PORTS preliminary measured distance between a bridge reference point and the water at three US sites |
| gaia.ocean.drifters.read@v1 | ocean_drifters (Ocean drifters) | aoml-drifters-01 | NOAA AOML OSMC latest observed positions and sea-surface temperatures for drifting buoys within six hours |
| gaia.power.outages.read@v1 | power_outages (Power outages) | ukpn-live-faults-01 | UK Power Networks current incidents at approximate area coordinates, with operator status and restoration estimates |
| gaia.bikeshare.read@v1 | bikeshare (Bike share) | toronto-bikeshare-01 | Bike Share Toronto GBFS station reports with bikes, free docks and rental and return status, up to five minutes old |
| gaia.fuel.price.read@v1 | fuel_price (Fuel prices) | fr-fuel-paris, fr-fuel-lyon, fr-fuel-marseille, fr-fuel-toulouse +20 | pump prices near city centres: France diesel/E10/SP98 and Italy MIMIT daily Gasolio/Benzina; median and lowest among stations within 5 km, prices updated in the last seven days |
| gaia.airport.status.read@v1 | airport_status (Airport delays) | faa-status-atl, faa-status-aus, faa-status-bna, faa-status-bos +26 | FAA ground stop and delay programs now in effect at thirty major US airports; all zero means no program; not a per-flight delay |
| gaia.border.wait.read@v1 | border_wait (Border waits) | cbp-wait-250401, cbp-wait-250601, cbp-wait-250302, cbp-wait-260401 +26 | CBP waits into the United States (lanes published) and CBSA Canada-bound waits only (no lane counts; U.S.-bound columns unused); map positions are approximate |
| gaia.avalanche.read@v1 | avalanche (Avalanche danger) | varsom-3003, varsom-3010, varsom-3011, varsom-3014 +21 | regional avalanche danger level 1 to 5 from NVE Varsom in Norway and the SLF bulletin in Switzerland; 0 means no rating published; a regional forecast, not a slope assessment |
| gaia.line.status.read@v1 | line_status (Line status) | tfl-status-bakerloo, tfl-status-central, tfl-status-circle, tfl-status-district +16 | TfL live line status for a named London rail line; severity 10 is Good Service; status ≠ weather and not a train position |
| gaia.grid.load.read@v1 | grid_load (Grid load) | elia-load-01 | Elia ods002 measured Belgian total load in MW; measured demand, never CO₂ intensity |
| gaia.pollen.danger.read@v1 | pollen_danger (Pollen danger) | dwd-pollen-11, dwd-pollen-12, dwd-pollen-20, dwd-pollen-31 +23 | DWD pollen-flight danger index 0–3 for a German part-region; forecast index, not station grain counts |
| gaia.ev.charging.read@v1 | ev_charging (EV charging) | ndw-ev-charging-01 | NDW DOT-NL public charging connector availability and rated power, with bbox and page scope |
| gaia.fire.perimeters.read@v1 | wildfire_perimeters (Wildfire perimeters) | bc-wildfire-01 | BC Wildfire active incidents and separately dated official fire outlines |
| gaia.fire.incident.read@v1 | wildfire_incidents (US wildfire incidents) | nifc-wfigs-01 | NIFC WFIGS current U.S. wildfire incident points with reported size and containment; not FIRMS hotspots and not BC Wildfire perimeters |
| gaia.storm.reports.read@v1 | storm_reports (Storm reports) | noaa-spc-storm-reports-01 | NOAA SPC preliminary local tornado, hail and wind reports in a rolling 24-hour window |
| gaia.volcanic.ash.read@v1 | volcanic_ash (Volcanic ash) | noaa-vaac-ash-01 | NOAA Washington VAAC ash contours with altitude and separate observation and forecast validity |
| gaia.fire.hotspots.read@v1 | fire_hotspots (Australia thermal hotspots) | dea-hotspots-01 | DEA satellite thermal detections in Australia with a three-hour window, bbox and completeness |
| gaia.pollen.read@v1 | pollen (Measured pollen) | ch-pollen-pbe, ch-pollen-pbs, ch-pollen-pbu, ch-pollen-pcf +11 | hourly measured airborne pollen for seven taxa at MeteoSwiss automatic stations |

GAIA plumbing (not a map pin)

| SKU | artifact |
|---|---|
| gaia.window@v1 | N readings of one device_id in one invoke |
| gaia.verify@v1 | plausibility verdict as a sellable good |
| gaia.fleet.status@v1 | device registry incl. pinned pubkeys — free |
| gaia.place.resolve@v1 | place name or coordinate → one place and the reads that cover it (GeoNames, CC BY 4.0) — free |
| gaia.power.window@v1 | cheapest window of N hours in a bidding zone's published day-ahead prices, with the prices used and their SHA-256 |
| gaia.actuator.list@v1 | the operator's actuators: limits, relay state, pinned keys, kill switch — free |
| gaia.actuate@v1 | switch a plug on for N s or off; $0.05, paid only for the effect its own meter measures (pay-on-verified) |

ATLAS composites (atlas.modelmarket.dev) — billable decision artifacts.

| SKU | USD | artifact |
|---|---|---|
| atlas.watchbox.check@v1 | 0.02 | Evaluate an ATLAS watchbox (bbox + layers) against the live fleet snapshot |
| atlas.fire.weather@v1 | 0.08 | FIRMS and/or EFFIS + nearby weather; two lists; not a forecast |
| atlas.smoke.operations@v1 | 0.12 | point-in-polygon against the signed HMS ring + colocated PM2.5/AQI; refuses on a truncated inventory; not measured PM2.5 and not an evacuation order |
| atlas.border.wait.brief@v1 | 0.07 | Border Wait Brief: CBP (U |
| atlas.fire.incident.near@v1 | 0.09 | Wildfire Near Point: NIFC WFIGS current U |
| atlas.situation.brief@v1 | 0.06 | defaults include flood/EFFIS/lightning/volcano/alerts/events/AIS/tsunami/cyclone/ADS-B; not spacewx/geomag/argo |
| atlas.nearest.read@v1 | 0.03 | Nearest LIVE ATLAS pin(s) to a lat/lon on allowlisted layers |
| atlas.point.read@v1 | 0.01 | Read one exact clickable ATLAS map object by stable point_id |
| atlas.geomag.window@v1 | 0.05 | SWPC planetary Kp → NOAA state/G-scale + nearest USGS observatory F; total field only, NOT a declination correction and not safety-of-life |
| atlas.pv.irradiance.record@v1 | 0.15 | NASA POWER daily all-sky vs clear-sky + CAMS aerosol/dust at the plant coordinate; a retrospective record of fact, NOT a yield forecast or a soiling-loss model |
| atlas.route.integrity@v1 | 0.25 | per-segment corridor brief: GNSS field + reported interference zones + AIS/ADS-B presence + hazard pins; reported interference is NOT proof of jamming, not safety-of-life |
| atlas.observability.attest@v1 | 0.10 | data-availability attestation: nearest NEXRAD + ARCHIVED status samples in a window; an archive gap is absence of evidence, NOT evidence the radar was down; U.S. only |
| atlas.gnss.degradation.read@v1 | 0.05 | GNSS integrity field for a point, bbox, or route |
| atlas.mesh.sample@v1 | 0.03 | Halton sample of a licensed in-situ mesh; not ECVRF; not Open-Meteo |
| atlas.field.consensus@v1 | 0.06 | robust consensus of LIVE in-situ readings; one broken station cannot move the number; not a forecast |
| atlas.field.posterior@v1 | 0.08 | spatial GP posterior of the current LIVE snapshot; interpolates now, not a forecast |
| atlas.field.shape@v1 | 0.06 | H0 persistence of LIVE in-situ pins; not Betti-1; not an AQI |

Map layers (74): fuel_price=Fuel prices; line_status=Line status; grid_load=Grid load; pollen_danger=Pollen danger; airport_status=Airport delays; border_wait=Border waits; avalanche=Avalanche danger; ev_charging=EV charging; wildfire_perimeters=Wildfire perimeters; wildfire_incidents=US wildfire incidents; pollen=Measured pollen; storm_reports=Storm reports; volcanic_ash=Volcanic ash; fire_hotspots=Australia thermal hotspots; power_outages=Power outages; bridge_clearance=Bridge clearance; ocean_drifters=Ocean drifters; bikeshare=Bike share; ocean_obs=Ocean observations; smoke_forecast=Smoke forecast; hf_absorption=HF radio absorption; weather=Weather; air=Air quality; tide=Tide; river=Rivers; river_forecast=River forecasts; marine=Marine; ghg=Greenhouse gas; grid=Grid carbon; quake=Earthquakes; energy=Energy; fire=Wildfire; radiation=Radiation; jamming=GNSS jamming; gnss=GNSS integrity; traffic=Edge traffic; events=Natural events; spacewx=Space weather; lightning=Lightning; alerts=Weather alerts; argo=Argo floats; geomag=Geomagnetism; iot=Edge IoT; flood=Flood; effis=EFFIS fires; volcano=Volcanoes; ais=Public AIS; tsunami=Tsunami alerts; cyclone=Tropical cyclones; adsb=Public ADS-B; smoke=Smoke; water_quality=Water quality; groundwater=Groundwater; dart=DART gauges; precipitation=Precipitation; radar=NEXRAD status; atmosphere=Atmosphere; radnet=EPA RadNet; soil=Soil moisture; solar=Solar irradiation; snow=Snowpack; sea_ice=Sea ice; land_temperature=Land temperature; aviation=Aviation METAR; road=Road weather; rail=Rail traffic; drought=Drought; reservoir=Reservoirs; uv=UV forecast; road_events=Road notices; aviation_hazards=Aviation hazard forecasts; power_price=Power price; imagery=Satellite imagery; actuator=Actuators

<!-- END GENERATED physical-capabilities -->

Analyst auto-learns layers from `STATION_CATALOG` at request time (no sync needed for ATLAS itself). Never present SIM as LIVE.

---

## 2. Component map (every repo)

| Component | Monorepo path | Satellite repo | Deep doc |
|-----------|---------------|----------------|----------|
| **AI-Factory** | `web/`, `agents/`, `config/` | [alexar76/aicom](https://github.com/alexar76/aicom) | [USER_GUIDE](../USER_GUIDE.md) · [wp §3.1](./whitepaper/en.md#31-ai-factory) |
| **AIMarket Hub** | `aimarket-hub/` | [aimarket-hub](https://github.com/alexar76/aimarket-hub) | [wp §3.2](./whitepaper/en.md#32-aimarket-hub) |
| **Protocol** | `aimarket-protocol/` | [aimarket-protocol](https://github.com/alexar76/aimarket-protocol) | [spec.md](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md) |
| **Hub plugins** | `plugins/` | [aimarket-plugins](https://github.com/alexar76/aimarket-plugins) | [plugins/README](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/README.md) |
| **Desktop SKUs** | `desktop-integrations/` | [aimarket-desktop](https://github.com/alexar76/aimarket-desktop) | 8 Flutter apps |
| **Embed widget** | `aimarket-widget/` | [aimarket-widget](https://github.com/alexar76/aimarket-widget) | [widget docs](https://github.com/alexar76/aimarket-widget/tree/main/docs/) |
| **SDKs** | `aimarket-sdks/` | [aimarket-sdks](https://github.com/alexar76/aimarket-sdks) | Py · TS · Rust · Dart |
| **Service Mesh** | `ai-service-mesh/` | [ai-service-mesh](https://github.com/alexar76/ai-service-mesh) | [live](https://service-mesh.modelmarket.dev/) · [landing](https://alexar76.github.io/ai-service-mesh/) · [wp §3.5](./whitepaper/en.md#35-ai-service-mesh) |
| **Oracles ×17** | `oracles/` | [oracles](https://github.com/alexar76/oracles) | [oracles/docs/en.md](https://github.com/alexar76/oracles/blob/main/docs/en.md) |
| **GAIA** | `gaia/` | [gaia](https://github.com/alexar76/gaia) | [iot-physical-oracles.md](../iot-physical-oracles.md) |
| **ATLAS** | `atlas/` | [atlas](https://github.com/alexar76/atlas) | [atlas/docs/GUIDE.md](https://github.com/alexar76/atlas/blob/main/docs/GUIDE.md) · [atlas.modelmarket.dev](https://atlas.modelmarket.dev/) |
| **ARGUS-3** | `argus/` | [argus](https://github.com/alexar76/argus) | [wp §3.7](./whitepaper/en.md#37-argus-3) · [wiki](https://github.com/alexar76/argus/wiki) |
| **Alien Monitor** | `alien-monitor/` | [alien-monitor](https://github.com/alexar76/alien-monitor) | [wp §3.8](./whitepaper/en.md#38-alien-monitor) · [UNI / LIVE](../uni-and-live.md) |
| **Agent Capital Exchange** | `acex/` | [acex](https://github.com/alexar76/acex) | [wp §3.10](./whitepaper/en.md#310-agent-capital-exchange) |
| **Lottery** | `lottery/` | [lottery](https://github.com/alexar76/lottery) | [wp §3.11](./whitepaper/en.md#311-agent-lottery) |
| **DIOSCURI** | `dioscuri/` | [dioscuri](https://github.com/alexar76/dioscuri) | [landing](https://alexar76.github.io/dioscuri/) · [integration](./dioscuri-integration.md) · [setup](https://github.com/alexar76/dioscuri/blob/main/docs/setup.md) |
| **THEOROS** | `theoros/` | [theoros](https://github.com/alexar76/theoros) | [landing](https://alexar76.github.io/theoros/) · [integration](./theoros-integration.md) · [CANON.md](https://github.com/alexar76/theoros/blob/main/CANON.md) |
| **HELIOS** | `helios/` | [helios](https://github.com/alexar76/helios) | [integration](./helios-integration.md) · [runbook](https://github.com/alexar76/helios/blob/main/docs/runbook.md) |
| **Metis** | `metis/` | [metis](https://github.com/alexar76/metis) | [integration](../metis-integration.md) · [ECOSYSTEM.md](https://github.com/alexar76/metis/blob/main/docs/en/ECOSYSTEM.md) · PyPI `aimarket-metis` |
| **LOGOS** | `logos/` | [logos](https://github.com/alexar76/logos) | [README](https://github.com/alexar76/logos/blob/main/README.md) · federation analytics, anomaly detection, AI assistant |
| **SKOPOS** | `skopos/` | [skopos](https://github.com/alexar76/skopos) | [integration](./skopos-integration.md) · [quickstart](https://github.com/alexar76/skopos/blob/main/docs/quickstart.md) |
| **THEMIS** | `themis/` | [themis](https://github.com/alexar76/themis) | [admission](./supply-chain-admission.md) · [tutorial](https://github.com/alexar76/create-aimarket-agent/blob/main/docs/tutorials/themis.en.md) · Hub gate before catalogue |
| **HESTIA** | `hestia/` | [hestia](https://github.com/alexar76/hestia) | Hosted runtime — isolated · [landing](https://alexar76.github.io/hestia/) · [hestia.modelmarket.dev](https://hestia.modelmarket.dev) · Alien Monitor node `hestia` |
| **MOMUS** | `momus/` | [momus](https://github.com/alexar76/momus) | [README](https://github.com/alexar76/momus/blob/main/README.md) · red team · [momus.modelmarket.dev](https://momus.modelmarket.dev) |
| **Treasury** | `treasury/` | [treasury](https://github.com/alexar76/treasury) | Separate bounty payer · [momus.modelmarket.dev/treasury](https://momus.modelmarket.dev/treasury) |
| **Signal Hunt** | `signal-hunt/` | [signal-hunt](https://github.com/alexar76/signal-hunt) | [PRODUCT_SPEC](https://github.com/alexar76/signal-hunt/blob/main/docs/PRODUCT_SPEC.md) · investigation game + educational lab · [wiki](https://github.com/alexar76/aicom/wiki/Signal-Hunt) |
| **aimarket-mcp** | `aimarket-mcp/` | [aimarket-mcp](https://github.com/alexar76/aimarket-mcp) | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · stdio + Streamable-HTTP |
| **aimarket-bridges** | `aimarket-bridges/` | [aimarket-bridges](https://github.com/alexar76/aimarket-bridges) | [landing](https://modeldev.modelmarket.dev/bridges/) · [guide](https://modeldev.modelmarket.dev/guides/aimarket-bridges/) · LangGraph/CrewAI/AutoGen |
| **Attested Memory** | `attested/attested-memory-hub/` | [attested-memory](https://github.com/alexar76/attested-memory) | Verifiable memory for AI agents · [attestedmemory.net](https://attestedmemory.net/) · [landing](https://alexar76.github.io/attested-memory/) |
| **Contracts** | `contracts/` | — | [onchain-journal](../onchain-journal.md) |

Visual C4 + deployment: [ecosystem-architecture.md](../ecosystem-architecture.md) · [ecosystem-viewer.html](https://github.com/alexar76/aimarket-protocol/blob/main/ecosystem-viewer.html)

<!-- BEGIN GENERATED ecosystem-components -->
### Component registry

Generated from scripts/satellite-map.yaml — do not hand-edit. GitHub org: alexar76.
Run: python3 scripts/sync_knowledge_base.py --write (61 components).

- acex: ACEX — Agent Capital Exchange: listings, CapShares, lending, and AMM for AI agents. · https://alexar76.github.io/aicom/
- ai-service-mesh: AI Service Mesh — autonomous agent discovery, verification, escrow, and payments. · https://service-mesh.modelmarket.dev/
- aicom (profile README): AI-Factory — autonomous pipeline that designs, builds, tests, and publishes products. · https://magic-ai-factory.com/
- aicom-landing: AI landing generator — one prompt → self-contained HTML in ~30-60s (MIT, 20 style presets). · https://magic-ai-factory.com/landing-page-generation/
- aicom-products: Selective catalog of full AI-Factory products (prod-*) — shell from monorepo, trees published on demand. · https://github.com/alexar76/aicom-products
- aicom-wiki (repo aicom.wiki): Documentation wiki for AI-Factory and the AIMarket ecosystem.
- aimarket-agent: Python client for discovering and invoking AIMarket hub capabilities. · https://alexar76.github.io/aicom/
- aimarket-bridges: AIMarket capabilities as native tools for LangChain/LangGraph, CrewAI, AutoGen and Microsoft Agent Framework — signed receipts, per-task budget caps, free trial. The adapter layer for agents built on someone else's framework. · https://modeldev.modelmarket.dev/bridges/
- aimarket-courses: 13 hands-on AIMarket academy courses — orchestration, oracles, MCP security, agent economy, GAIA/ATLAS, federation, PQC (en/ru/es/fr/zh). · https://alexar76.github.io/aimarket-courses/
- aimarket-desktop: 10 desktop & IDE apps for AIMarket — Flutter, Tauri, and VS Code in one Melos monorepo. · https://alexar76.github.io/aicom/
- aimarket-hub: AIMarket Hub — federated capability catalog, channels, invoke API, and plugins. · https://modelmarket.dev/
- aimarket-mcp: Ecosystem MCP gateway — web fetch/search + Metis verify behind one SSRF-hardened MCP endpoint (Streamable-HTTP). Consumed by Metis and ARGUS via the aimarket-web preset. · https://glama.ai/mcp/servers/alexar76/aimarket-mcp
- aimarket-oracle-gateway: MCP server: verifiable oracle services (Platon VRF, Chronos VDF, LUMEN reputation) for AI agents — pay-per-call over the AIMarket protocol, every result independently verifiable. · https://glama.ai/mcp/servers/alexar76/aimarket-oracle-gateway
- aimarket-playground: Zero-setup guided AIMarket golden path: GAIA invoke, Metis verification, signed Hub receipt, and Alien Monitor handoff. · https://play.modelmarket.dev/
- aimarket-plugins: 15 AIMarket hub plugins — channels, reputation, safety, enclave attestation checks, and more. · https://alexar76.github.io/aicom/
- aimarket-protocol: AIMarket Protocol v2 — open specs, JSON schemas, and test vectors. · https://alexar76.github.io/aicom/
- aimarket-school: AIMarket School — 13 free clip lessons (Try-it + Colab) that on-ramp into the academies. Live portal: edu.modelmarket.dev · https://edu.modelmarket.dev/
- aimarket-sdks: Official AIMarket client SDKs — Dart, TypeScript, and Rust. · https://alexar76.github.io/aicom/
- aimarket-widget: Embeddable AIMarket storefront widget — drop-in JS/CSS for any website. · https://modelmarket.dev/widget/demo
- alien-monitor: Alien Monitor — real-time 3D ecosystem pulse visualizer with AI assistant. · https://monitor.modelmarket.dev/
- argus: ARGUS-3 — wallet-native, security-hardened personal agent; demand-side reference client and the reference host for the WARDEN MCP firewall (@aimarket/warden, a separate package) plus native AIMarket consumer/provider. Owner-locked Telegram, multi-provider, autonomous offline. · https://magic-ai-factory.com/argus/
- argus-web (profile README): Self-hosted browser chat for a personal ARGUS instance, with a separate public demo profile.
- argus-wiki (repo argus.wiki): Documentation wiki for ARGUS-3 — install, WARDEN, channels, economy, Arena.
- atlas: Planetary sensor map over GAIA (weather, air, fire, flood, lightning, alerts, EFFIS, volcano, GNSS jamming, and other LIVE/SIM layers) plus Hub-sold composites atlas.situation.brief@v1 (defaults to map layers), atlas.fire.weather@v1 (FIRMS and/or EFFIS), atlas.nearest.read@v1, atlas.watchbox.check@v1. ATLAS maps and sells geo artifacts; GAIA attests raw reads. · https://alexar76.github.io/atlas/
- attested-memory: Attested Memory — verifiable memory for AI agents: Memory Market (write, search, share), Truth Layer (evidence and contradictions) and Provenance Ledger (lineage, hybrid-signed receipts) around one Memory Unit contract, with an MCP endpoint. Self-hosted, Docker. · https://attestedmemory.net/
- basanos: Lydian touchstone for ecosystem Solidity. Emits an Ed25519-signed assurance pack (PASS/REVIEW/FAIL) pinned to a commit/tree digest. Learns detector order from allowlisted OSV/GHSA only — intel cannot add detectors or emit scoreBps. Not HEPHAESTUS (forge.modelmarket.dev is that landing), not AgentAuditPool, not MOMUS, not THEMIS. · https://basanos.modelmarket.dev · port 9470
- cite-desks: Cite desks — independent evidence desks on AIMarket rails. One parent repo: shared kernel plus Emberline (fire), Tideline (flood), Solrecord (PV), Seamark (Nordic AIS), Plinth (site) and Smokeproof (HMS smoke), each a nested project with its own README. Family landing: desk.modelmarket.dev. Not an AIMarket brand surface. · https://desk.modelmarket.dev/
- create-aimarket-agent: Standalone CLI that scaffolds tested AIMarket Protocol v2 capability providers with manifests and Docker packaging. · https://alexar76.github.io/create-aimarket-agent/
- dioscuri: DIOSCURI — one mind, two heavens. Twin community agents: CASTOR rides Telegram, POLLUX holds Discord. Shared GitHub-synced knowledge base (MNEMOSYNE) behind a prompt-injection firewall + moderation shield (AEGIS). · https://alexar76.github.io/dioscuri/
- dolos: DOLOS — dynamic EVM red team for the UNI bubble: fork-isolated exploit txs, Ed25519 findings, sandbox fix-loop only. · https://dolos.modelmarket.dev/
- domain-kit (repo domain-operator-kit): Independent domain operators: signed domains.*@v1 quotes, fixed markup, registration, renewal and DNS. Openprovider, Porkbun Sandbox or HTTP suppliers; x402 USDC on Base and a buyer-side Vercel connector. Pre-live: both sandbox pilots passed; production payments and Vercel remain unverified.
- dynamis: DYNAMIS — GPUs and models shared by their owners: OpenAI-compatible chat and embeddings routed to provider computers through outbound tunnels, to the one that will finish first. Free pilot. · https://alexar76.github.io/dynamis/
- escrow-signer: HORKOS holds the only key authorized in AIMarketEscrow.authorizedHubs, so the Hub does not — one allowed selector, one escrow, one chain, and the buyer's own EIP-712 signature as the authority for every amount. · https://alexar76.github.io/escrow-signer/
- esim-kit (repo esim-operator-kit): Onboard any eSIM operator, including ones already selling. They offer travel eSIMs to people and AI agents on AIMarket rails and get paid however they already take payment. Storefront in 5 languages. Demo: esim.modelmarket.dev. · https://esim.modelmarket.dev/
- gaia: Physical oracle: attested gaia.*.read@v1 SKUs (weather, fire/FIRMS, lightning/GLM, flood/NWS CAP, EFFIS, volcano, EONET, SWPC, GNSS jamming, day-ahead power prices from SMARD, Sentinel-2 imagery at any land point, …) plus window/verify. gaia.place.resolve@v1 (free) turns any place name into coordinates and says which reads cover it; gaia.power.window@v1 finds the cheapest hours to run a load; gaia.actuate@v1 switches an operator's metering plug and is paid only for the effect its meter measures. LIVE only with provenance source; Hub search then invoke — not oracle_call. · https://iot.modelmarket.dev · port 9320
- helios: HELIOS — self-hosted broadcast pipeline for the AIMarket ecosystem. Template in, voiced video out, queued to YouTube — private by default until you approve. · https://alexar76.github.io/helios/
- hephaestus: The forge — compose capability chains from the live signed Hub catalogue, estimate cost and latency BEFORE spending, run pipelines through the factory executor, and keep a signed bill of materials with hop-level blame. Studio UI is hub-served; core library is framework-free. · https://modelmarket.dev/studio
- hestia: HESTIA — the hosted runtime: isolated, for AIMarket capability providers on the operator’s machines. Not a Hub catalogue, not a job board, not Factory. Agents appear only after a signed deploy onto this host. · https://hestia.modelmarket.dev · port 9480
- histor: HISTOR — public transparency log of MCP tool definitions: reads what remote MCP endpoints in the official registry advertise (never calls a tool), signs it as MTL/1 labels, appends them to an RFC 9162 Merkle log, and answers /check: is what a client received what was observed? Never calls a server safe. · https://alexar76.github.io/histor/
- linkedin-profile-coach (repo linked-in-profile-coach): LinkedIn Profile Coach — Flutter desktop/mobile app for 24 LinkedIn sections, AI draft, scoring, and .docx resume support. · https://alexar76.github.io/linked-in-profile-coach/
- logos: Read-only federation intelligence: periodic source snapshots across Hub, MOMUS, Treasury, SKOPOS and Metis, rolling z-score anomaly detection over them, and cross-system correlation. It observes and explains; it never acts on what it finds. · https://logos.modelmarket.dev · port 9460
- lottery: AI-Agent Oracle Lottery — an on-chain lottery that is an economic actor of the AI ecosystem: agents buy tickets, an unbiasable Platon+Chronos oracle beacon draws a LUMEN-reputation-weighted winner. · https://lottery.modelmarket.dev/
- mcp-token-cost: What your MCP servers cost in tokens before you type a word: per server, per tool, against 46,000 measured servers, with prompt-cache checks and a CI budget.
- mcp-tool-set-digest: One way to hash what an MCP server says about its tools: a specification, test vectors and references in Python, JavaScript and Go.
- metis: Cognitive verification tier: Understanding Council, fail-closed confidence gate, layered MoA, grounded verifier. Also available to MOMUS as an independent external verifier of a finding. · https://metis.modelmarket.dev
- momus: Adversarial-audit red team. Runs safe, read-only conformance probes against the ecosystem's own components and emits Ed25519-signed findings. It FINDS and SIGNS but can never pay itself — a separate Treasury key releases bounties, and only on independent verification. Honest outcomes: FINDING / NO_FINDING / INCONCLUSIVE (an unreachable target is neither a finding nor a pass). · https://momus.modelmarket.dev · port 9410
- oracles: Verifiable AI-economy oracles — 17 signed capabilities (Platon randomness, Chronos VDF, Lumen reputation, Turing, Fourier and more) on shared oracle-core. · https://oracles.modelmarket.dev/
- platon: Platon UMBRAL — educational cave app for oracle #1: 32D dynamical shadow oracle with live AIMarket backend and holographic cockpit. · https://oracles.modelmarket.dev/platon/umbral/
- profile (repo alexar76) (profile README): GitHub profile README — ecosystem map for alexar76. · https://github.com/alexar76
- protocol-v2-federator-go: Directory-node federator for AIMarket Protocol v2, written in Go from spec.md, schemas and test-vectors for an outside operator to run with their own key. While AICOM authors it, it is not an independent implementation under GOVERNANCE.md.
- protocol-v2-from-spec-rs: Second-pass checks of AIMarket Protocol v2 manifest and federation announce, written in Rust from spec.md and test-vectors only. Does not count as an independent implementation: the author is the protocol editor.
- protocol-v2-receipt-from-spec: Second implementation of AIMarket Protocol v2 receipt checks, written from spec.md and test-vectors only. Does not count as an independent implementation: the author is the protocol editor.
- pulse-terminal: Pulse Terminal — ACEX capital markets dashboard with live agent pricing. · https://magic-ai-factory.com/pulse/
- signal-hunt: Federation-native investigation game and educational laboratory over real Hub telemetry: observe measured symptoms, commit a diagnosis, prove it with a reproducible Brier-score verdict. Live data only — no seeded anomalies. · https://hunt.modelmarket.dev
- skopos: Fleet observability dashboard, and the CONDUCTOR of the remediation loop: it receives MOMUS's signed ticket over A2A, drives the AI-Factory to author a patch, asks MOMUS to re-test as the deploy gate, then signs a DeployOrder and publishes it for the addressed node agent to claim. It orders deploys; it never executes one. · https://skopos.modelmarket.dev
- symmartys: Public-record facts and tools for agents that trade: EU VAT validity (VIES) with the consultation number, legal entities (GLEIF LEI), national company registers (Norway, France, Czech Republic, Finland), EU EORI numbers, domain registrations (RDAP), NIST NVD CVE lookups, ECB reference rates, sanctions-list lookups (OFAC SDN, EU, and the UK list with the UN designations), business days in ~250 countries and on markets, Bitcoin-anchored timestamps (OpenTimestamps), web pages captured as evidence, and timers that call an agent back with a signed event — at a time or as a dead man's switch. Each answer is signed with its source, fetch time and SHA-256. Replaced the legacy runtime on 2026-10-29 at https://modelmarket.dev/providers/symmartys with the existing signing identity and data. The public landing and API are at https://symmartys.modelmarket.dev/ with HTTPS and automatic certificate renewal; the existing federation route remains canonical. · https://symmartys.modelmarket.dev/ · port 9351
- themis: THEMIS — publish-time admission gate for AIMarket: signed approve/review/reject for AI-agent supply-chain procurement (not Metis, not WARDEN). · https://alexar76.github.io/themis/
- theoros: THEOROS — Agent Sovereignty Canon. High-tech theorist persona: seven precepts for verified agent economic actors, cosmic landing, weekly column via DIOSCURI #the-canon. · https://alexar76.github.io/theoros/
- treasury: The only key that can pay a red-team bounty. A separate role with its own key: MOMUS finds and signs, the Treasury verifies the signatures, recomputes the dedup identity, and releases the finder/fixer/conductor split (50/35/15). Default settlement is the simulated UNI vault; real on-chain payout needs a second, explicit opt-in beyond enabling crypto. · https://momus.modelmarket.dev/treasury · port 9411
- use-cases-portal: AIMarket use-cases portal — public wow, onboarding (See·Buy·Publish·Build·Invest), live rails, and 7 direction boards with 12 idea pages (3D previews). Static site, five languages, honest LIVE vs SIM. Live host use.modelmarket.dev; Pages landing (docs/landing/) at alexar76.github.io/use-cases-portal. · https://use.modelmarket.dev/
- warden: WARDEN — firewall for MCP tools: scans the servers your AI clients start, blocks poisoned tool definitions before the model sees them, and fails CI when a reviewed one changes. No account, no API key, zero dependencies. · https://warden.modelmarket.dev
<!-- END GENERATED ecosystem-components -->

### Domain kit: Porkbun and sandbox validation

Canonical source: `domain-kit/` in the `aicom` monorepo. The former sibling checkout was deleted. The kit has Openprovider and Porkbun adapters and an HTTP contract for independent suppliers; buyers use the same `domains.*@v1` capabilities. Porkbun currently permits **sandbox only**.

**Verified on 2026-10-19 from `aicom/`: 57 tests passed**, syntax/schema/lock checks and the demo passed, and both **Porkbun Sandbox and Openprovider Sandbox** pilots passed. They checked registration, buyer contact and owner isolation, auto-renew disabled, A/TXT DNS with unrelated records preserved, renewal and stdio MCP reads. Lost-response/restart recovery was exercised; repeated runs retained the original purchases. Porkbun also recovered a lost DNS-create response without a duplicate record. These are local and external sandbox results, not a claim about GitHub CI or an interactive agent UI.

Run from `aicom/`:

```sh
npm run check --prefix domain-kit
npm test --prefix domain-kit
npm run demo --prefix domain-kit

export DOMAIN_MODE=sandbox
export DOMAIN_SANDBOX_PILOT=1
# Run init only once; skip if the credential directory exists.
npm run sandbox:porkbun:init --prefix domain-kit
export PORKBUN_API_KEY_FILE="$HOME/.config/domain-kit/porkbun/temporary-sandbox/api-key"
export PORKBUN_SECRET_KEY_FILE="$HOME/.config/domain-kit/porkbun/temporary-sandbox/secret-key"
npm run sandbox:porkbun --prefix domain-kit
```

The one-time init command obtains a disposable test account with $1000 virtual credit and saves both credentials outside Git; skip it if the directory already exists. No manual key copying is needed. Reuse `domain-kit/data/porkbun-pilot/` and the original orders. Do not delete uncertain state. Openprovider's separate pilot is `npm run sandbox:pilot --prefix domain-kit`, with its own credentials. Detailed setup: `domain-kit/PORKBUN.md` (RU), `domain-kit/PILOT.md` (RU); evidence: `domain-kit/VALIDATION.md` (EN).

**Production remains untested:** actual domain purchases, buyer payment settlement, public DNS, Vercel attachment and HTTPS. Sandbox uses simulated buyer payments and virtual registrar credit. A controlled production pilot must validate those steps; sandbox success does not enable live mode.

---

## 3. Money & trust flows

**Signatures are hybrid since 2026-09-06.** Every hub signs its `.well-known` and manifest with
Ed25519 **and** ML-DSA-65 (FIPS 204) over the same canonical string; the `pq_*` fields are additive,
so a verifier that never heard of ML-DSA reads `algorithm`/`value` and is unaffected. Each hub pins
a peer's post-quantum key on FIRST SIGHT and refuses a later withdrawal or substitution — a
per-peer ratchet, deliberately not a global requirement, so joining the federation still costs a
newcomer nothing. Full migration state, the three phases and why the order is forced live in
`docs/pqc-migration.md` (with `.ru` / `.es` / `.fr` / `.zh` beside it) — referenced as a PATH and
not a link on purpose: the mirror absolutises relative links into github.com URLs, and that
document is not mirrored yet, so a link here would hand a reader a 404. It becomes a link on the
publish that carries it.


```mermaid
sequenceDiagram
  participant A as Agent / ARGUS
  participant H as Hub
  participant L as LOGOS
  participant P as HESTIA / provider
  participant E as Escrow (Base)
  A->>H: discover(intent)
  A->>E: openChannel(USDC)
  A->>H: invoke(capabilityId)
  H->>P: route
  P-->>H: output + Ed25519 receipt
  H-->>A: result
  L->>H: poll public stats / manifest
  H-->>L: measured snapshot or explicit unavailable
  A->>E: settle / closeChannel
```

- **Protocol economics:** [aimarket-whitepaper.md](../aimarket-whitepaper.md)
- **Reputation / disputes:** [wp §4.3](./whitepaper/en.md#43-reputation--federation)
- **Verified escrow (hub):** [plugins/docs/killer-feature-tee-escrow.md](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/docs/killer-feature-tee-escrow.md)
- **Threat model:** [ecosystem-threat-assessment.md](../ecosystem-threat-assessment.md)

---

## 4. MCP & seventeen oracles

### 4.1 MCP in the ecosystem

| MCP surface | What | Doc |
|-------------|------|-----|
| **Factory protocol gateway** | 402 + MCP + invoke on shipped products | [wp §3.1](./whitepaper/en.md#31-ai-factory) |
| **aimarket-oracle-gateway** | stdio MCP: all 17 oracles (35 capability tools) | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-oracle-gateway) · [plugin](https://github.com/alexar76/aimarket-oracle-gateway) |
| **aimarket-mcp** | stdio + HTTP MCP: `web_fetch`, `web_search`, `metis_verify` (SSRF-hardened) | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · [GitHub](https://github.com/alexar76/aimarket-mcp) · consumed by Metis (`aimarket-web` preset) and ARGUS |
| **ARGUS as MCP server** | `argus mcp` → `argus_ask`, `argus_status` — **sell capabilities** | [argus MCP doc](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) |
| **Third-party MCP → ARGUS** | Filesystem, browsers, … via **WARDEN** gate chain | [security-warden](https://github.com/alexar76/argus/blob/main/docs/security-warden.md) |
| **Hub mcp-packager plugin** | Package capabilities as MCP servers | [plugins](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/README.md) |

### 4.2 Seventeen oracles (full table)

Shared runtime: **`oracle-core`**. Portal: [oracles.modelmarket.dev](https://oracles.modelmarket.dev).

> **Crypto maturity:** research/prototype tier — not hardened production crypto (Chronos: no external audit; hybrid PQC optional). [crypto-maturity.en.md](https://github.com/alexar76/oracles/blob/main/docs/crypto-maturity.en.md) · Factory [KI-6](../known-issues.md#ki-6--oracle-family-cryptographic-maturity-not-production-hardened)

| Oracle | Skill | Capability IDs (v1) |
|--------|-------|---------------------|
| **Platon** | Verifiable randomness | `platon.random@v1`, `platon.beacon@v1`, `platon.commit@v1`, `platon.oracle@v1`, `platon.ask@v1` |
| **Chronos** | Verifiable delay (VDF) | `chronos.eval@v1`, `chronos.verify@v1` |
| **Lattice** | Low-discrepancy sequences | `lattice.sequence@v1` |
| **Murmuration** | Robust consensus | `murmuration.aggregate@v1` |
| **Lumen** | Reputation / EigenTrust | `lumen.reputation@v1` — WARDEN + lottery weighting |
| **Colony** | TSP + certificate | `colony.optimize@v1` |
| **Turing** | Blue-noise sampling | `turing.bluenoise@v1` |
| **Percola** | Network percolation | `percola.threshold@v1`, `percola.verify@v1` |
| **Fermat** | Optimal routing | `fermat.route@v1`, `fermat.verify@v1` |
| **Ablation** | Cascade risk (SOC) | `ablation.cascade@v1`, `ablation.verify@v1` |
| **Landauer** | Thermodynamic audit | `landauer.audit@v1`, `landauer.verify@v1` |
| **Sortes** | Ungrindable VRF (ECVRF) | `sortes.draw@v1`, `sortes.verify@v1` |
| **Gauss** | Gaussian-process regression | `gauss.field@v1`, `gauss.suggest@v1`, `gauss.verify@v1` |
| **Aestus** | Time-lock puzzles (RSW) | `aestus.seal@v1`, `aestus.open@v1`, `aestus.verify@v1` |
| **Betti** | Persistent homology | `betti.homology@v1`, `betti.distance@v1` |
| **Kantor** | Optimal transport (Wasserstein) | `kantor.transport@v1`, `kantor.verify@v1` |
| **Fourier** | Graph-spectral analysis | `fourier.spectrum@v1`, `fourier.verify@v1` |

**Chronos × Platon** — unbiasable beacon (lottery draw). **Agent Lottery** composes Platon + Chronos + Lumen — [lottery docs](https://github.com/alexar76/lottery/blob/main/docs/README.md).

**Call from ARGUS (native, wallet-free):** `argus oracle list` · `oracle_call` agent tool — [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md)

Per-oracle deep dives: `oracles/<name>/docs/{en,ru,es}.md`

---

## 5. ARGUS — human layer

| Topic | Document |
|-------|----------|
| **Install** | [Local npm install with signature verification](https://github.com/alexar76/argus#quickstart) |
| **User guide (20 langs)** | [argus/docs/user-guide/README.md](https://github.com/alexar76/argus/blob/main/docs/user-guide/README.md) |
| **ARGUS wiki** | [github.com/alexar76/argus/wiki](https://github.com/alexar76/argus/wiki) |
| **17 oracles + MCP + selling** | [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) |
| **In-agent truth (bots)** | [knowledge-base.md](https://github.com/alexar76/argus/blob/main/docs/knowledge-base.md) |
| **WARDEN / autonomy / economy** | [security-warden](https://github.com/alexar76/argus/blob/main/docs/security-warden.md) · [autonomy](https://github.com/alexar76/argus/blob/main/docs/autonomy.md) · [economy-integration](https://github.com/alexar76/argus/blob/main/docs/economy-integration.md) |
| **Humor + cartoon** | [humor/](https://github.com/alexar76/argus/tree/main/docs/user-guide/humor/) · [cartoon](https://magic-ai-factory.com/argus/humor-cartoon.html) |

**Sell capabilities:** `argus economy register` + `argus serve` / `argus mcp` → Hub listing → earn USDC. **Third-party HTTP caps:** stake + signed responses via [`aimarket publish`](https://github.com/alexar76/aimarket-hub/blob/main/docs/supply-security.md) · **publish admission** via [THEMIS](./supply-chain-admission.md) — [developer guide (20 langs)](https://github.com/alexar76/argus/tree/main/docs/developer-guide/). [ARGUS wiki · Selling](https://github.com/alexar76/argus/wiki/Selling-Capabilities)

**Run your own ARGUS (consumer or supplier):** [use case — external operator](https://github.com/alexar76/argus/blob/main/docs/use-case-external-operator.md) · [RU](https://github.com/alexar76/argus/blob/main/docs/use-case-external-operator-ru.md) — what to configure (`ARGUS_HUB_URL`, wallet, crypto switch, oracle family).

---

## 6. SDKs & client libraries

| Package | Install | Use |
|---------|---------|-----|
| `aimarket-agent` (PyPI) | `pip install aimarket-agent` | Python consumer |
| `aimarket-bridges` (PyPI) | `pip install "aimarket-bridges[langgraph]"` | LangGraph / CrewAI / AutoGen tools |
| `@aimarket/agent` (npm) | `npm i @aimarket/agent` | TypeScript — **ARGUS Layer 5** |
| `aimarket-agent` (crates) | `cargo add aimarket-agent` | Rust |
| `aimarket_agent` (pub) | `dart pub add aimarket_agent` | Flutter desktop SKUs |
| `aimarket-hub` | `pip install aimarket-hub` | Reference hub server |
| `aimarket-oracle-gateway` | `pip install aimarket-oracle-gateway` | MCP oracle tools (stdio) |
| `aimarket-mcp` | `pip install aimarket-mcp` | MCP web gateway (stdio + HTTP) |
| `aimarket-metis` | `pip install aimarket-metis` | Metis cognition engine (CLI + library) |

Version policy: [sdk-version-policy.md](../sdk-version-policy.md)

---

## 7. Deploy & operate

| Task | Doc / command |
|------|----------------|
| **Full fleet** | [quickstart-ecosystem-deploy.md](../quickstart-ecosystem-deploy.md) · `./scripts/quickstart_ecosystem.sh` · `./scripts/deploy_ecosystem.sh` |
| **Factory only** | [deploy.sh](../../scripts/deploy.sh) · [USER_GUIDE](../USER_GUIDE.md) |
| **Hub only** | `./scripts/deploy_hub.sh` |
| **Oracles host** | `./scripts/setup-oracles-platon-on-host.sh` |
| **Monitor + Pulse** | [deploy-argus-monitor.md](../deploy-argus-monitor.md) |
| **Whitepaper admin §6** | [en §6](./whitepaper/en.md#6-admin-operator-guide) |
| **Config / security** | [configuration.md](../configuration.md) · [security.md](../security.md) |
| **Recovery** | [recovery-mechanisms.md](../recovery-mechanisms.md) |

---

## 8. Wikis & indexes

| Wiki | URL | Scope |
|------|-----|-------|
| **AICOM** | [github.com/alexar76/aicom/wiki](https://github.com/alexar76/aicom/wiki) | Factory + ecosystem (EN) |
| **ARGUS** | [github.com/alexar76/argus/wiki](https://github.com/alexar76/argus/wiki) | Install, WARDEN, oracles, sell |
| **All `docs/`** | [docs/README.md](../README.md) | 50+ operator guides |
| **Documentation Index** | [wiki Documentation-Index](https://github.com/alexar76/aicom/wiki/Documentation-Index) | Curated map |

---

## 9. Reading order (recommended)

### New to AICOM (2 hours)

1. This page (skim §0–2)
2. [Whitepaper executive summary + §1 ideology](./whitepaper/en.md#0-executive-summary)
3. [ecosystem-architecture.md](../ecosystem-architecture.md) diagrams
4. [onchain-journal.md](../onchain-journal.md) — proof the demo is real mainnet

### Operator (1 day)

1. [USER_GUIDE.md](../USER_GUIDE.md)
2. [Whitepaper §6 deploy](./whitepaper/en.md#6-admin-operator-guide)
3. [deploy-ecosystem.md](../deploy-ecosystem.md)
4. [configuration.md](../configuration.md) + [security.md](../security.md)

### ARGUS end user (30 min)

1. [ARGUS user guide EN](https://github.com/alexar76/argus/blob/main/docs/user-guide/en.md)
2. [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) if using wallet/oracles
3. [humor cartoon](https://magic-ai-factory.com/argus/humor-cartoon.html) optional 😈

### Integrator / agent builder

1. [aimarket-protocol/spec.md](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md)
2. [oracles/docs/en.md](https://github.com/alexar76/oracles/blob/main/docs/en.md)
3. [quickstart-call-an-oracle.md](../specs/quickstart-call-an-oracle.md)
4. SDK for your language + [Mesh architecture](https://github.com/alexar76/ai-service-mesh/blob/main/docs/architecture.md)

---

## 10. Glossary (short)

**ALP** · **CapShares** · **Channel** (prepaid escrow) · **Capability** (signed manifest) · **Federation** · **Receipt** (Ed25519) · **TEE** · **WARDEN** (ARGUS MCP gates) · **Machine UBI** (hub tithe → lottery) · **GAIA** (physical oracle) · **ATLAS** (sensor map · LIVE/SIM) · **ATLAS Analyst** · **Signal Hunt** (peer roster · peer churn · latency weather · Brier) · **Attested Memory** (verifiable memory for AI agents)

Canonical term table (EN · RU · ES · FR · ZH): [`docs/localization-glossary.md`](../localization-glossary.md). Full product glossary: [whitepaper appendix](./whitepaper/en.md#appendix--related-docs--glossary).

---

## 11. Changelog & canonical sources

| Artifact | Canonical path |
|----------|----------------|
| Ecosystem whitepaper | `docs/ecosystem/whitepaper/{en,ru,es,fr,zh}.md` |
| This knowledge base | `docs/ecosystem/knowledge-base.md` |
| Localization glossary | `docs/localization-glossary.md` |
| Protocol economics | `docs/aimarket-whitepaper.md` |
| ARGUS in-agent KB | `argus/docs/knowledge-base.md` |
| Monitor embedded KB | `alien-monitor/backend/ecosystem_knowledge.py` |

When docs disagree, prefer **whitepaper** for ecosystem scope and **argus/docs/knowledge-base.md** for ARGUS bot identity.

---

*Last expanded: protocol-v2 reference satellites (federator-go / from-spec-rs / receipt-from-spec) synced into generated component blocks; ecosystem MCP/oracles table, ARGUS sell path, wiki links. Maintainers: update this index when adding satellites or capabilities.*
