# AICOM Monorepo — Ecosystem Architecture

> **Core capabilities:** [killer-features.md](killer-features.md) — Auto-Mesh Pipeline · Zero-Trust Discovery · Verified Escrow · 1-Click Embed

Reference for how AI-Factory, AIMarket Protocol v2, AIMarket Hub, DYNAMIS inference, desktop apps, and payment settlement fit together.
What is actually on-chain versus off-chain is stated in [§5.1](#51-settlement-model--what-is-and-is-not-on-chain-today) — read it before quoting this document on payments.

Normative protocol: [`aimarket-protocol/spec.md`](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md) · **Full ecosystem diagram:** [`aimarket-protocol/ecosystem.md`](https://github.com/alexar76/aimarket-protocol/blob/main/ecosystem.md) · Hub implementation: [`aimarket-hub/README.md`](https://github.com/alexar76/aimarket-hub/blob/main/README.md)

---

## 1. System context (C4 — Level 1)

```mermaid
C4Context
  title AICOM ecosystem — system context

  Person(operator, "Factory operator", "Runs pipeline, ships products")
  Person(builder, "Capability builder", "Lists AI functions on a hub")
  Person(enduser, "End user", "Uses desktop apps or storefront")
  Person(analyst, "Federation analyst", "Reads live cross-system telemetry and reports")
  Person(esimop, "eSIM operator", "Sells travel eSIMs with the kit: ./onboard.sh")

  System(aicom, "AICOM monorepo", "Factory pipeline + hub + LOGOS intelligence + SDKs + desktop apps")
  System(themis, "THEMIS", "Publish-time admission gate · approve/review/reject")
  System(hestia, "HESTIA", "Hosted runtime · isolated · not Hub, not Factory")
  System(argus, "ARGUS", "Agent runtime and model selection")
  System(dynamis, "DYNAMIS", "Chat and embeddings for agents on provider-owned GPUs")
  System(attested, "Attested Memory", "Verifiable memory for AI agents")
  System(basanos, "BASANOS", "Solidity touchstone · signed PASS/REVIEW/FAIL packs")
  System(hephaestus, "HEPHAESTUS", "Capability-chain forge · studio on Hub")
  System(esim, "eSIM operator kit", "Store for people + seller node for AI agents · x402 · refunds · signed delivery receipts")
  System(symmartys, "SYMMARTYS", "Public-record facts for agents that trade · VAT · LEI · company registers · EORI · RDAP · ECB rates · sanctions lists · business days · OpenTimestamps · web capture · timers")
  System_Ext(llm, "Other model backends", "Commercial model APIs and direct local endpoints")
  System_Ext(provider_gpus, "Provider computers", "Ollama or LM Studio running models on provider GPUs")
  System_Ext(chain, "Base / EVM", "Deposit transfers + settlement wallet; escrow/lottery/NFT contracts")

  Rel(operator, aicom, "Admin, CLI, deploy")
  Rel(builder, themis, "Declare agent for admission")
  Rel(themis, aicom, "Signed admit / review / reject before catalogue")
  Rel(builder, hestia, "Signed deploy onto the hosted runtime")
  Rel(hestia, aicom, "Explicit announce · hosting is not listing")
  Rel(hestia, dynamis, "Tenant calls model endpoints")
  Rel(argus, dynamis, "Selects and calls a model")
  Rel(aicom, dynamis, "Hub routes chat and embeddings")
  Rel(provider_gpus, dynamis, "Provider opens outbound TLS tunnel")
  Rel(enduser, attested, "Write, search, and share memory")
  Rel(aicom, basanos, "Solidity trees at pinned commit")
  Rel(basanos, aicom, "Assurance pack · advisory")
  Rel(enduser, hephaestus, "Compose chains in studio")
  Rel(hephaestus, aicom, "Search · invoke composed graph")
  Rel(esimop, esim, "One command: store, seller node, federation node or own hub")
  Rel(esim, aicom, "Signed offers · admission · buyers' signed delivery receipts")
  Rel(enduser, esim, "Buys an eSIM, or has an agent buy it over x402")
  Rel(symmartys, aicom, "Signed lookups · sold only through a hub (price gate)")
  Rel(enduser, aicom, "Discover, invoke, review")
  Rel(analyst, aicom, "Inspect LOGOS read-only analytics")
  Rel(aicom, llm, "Agent prompts & codegen")
  Rel(aicom, chain, "Verify deposits, read balances (channels settle off-chain — §5.1)")
```

---

## 2. Monorepo map

| Path | Role | Split-repo target |
|------|------|-------------------|
| [`web/`](../web/) | AI-Factory UI (Next.js) + API (FastAPI) | `aicom` core |
| [`agents/`](../agents/) · [`orchestrator/`](../orchestrator/) · [`pipeline_worker.py`](../pipeline_worker.py) | Multi-agent product pipeline | `aicom` |
| [`aimarket-hub/`](https://github.com/alexar76/aimarket-hub/tree/main/) | Federation hub (search, invoke, plugins) | `aimarket-hub` |
| [`themis/`](https://github.com/alexar76/themis) | Publish-time admission gate (`approve` / `review` / `reject`) | `themis` |
| [`hestia/`](https://github.com/alexar76/hestia) | Hosted runtime — isolated (not Hub, not Factory) | `hestia` |
| [`dynamis/`](https://github.com/alexar76/dynamis) | Model inference on provider-owned GPUs via API or AIMarket capabilities | `dynamis` |
| [`attested/attested-memory-hub/`](https://github.com/alexar76/attested-memory) | Verifiable memory for AI agents | `attested-memory` |
| [`basanos/`](https://github.com/alexar76/basanos) | Solidity touchstone — signed assurance at pinned commit | `basanos` |
| [`hephaestus/`](https://github.com/alexar76/hephaestus) | Capability-chain forge · Hub studio | `hephaestus` |
| [`aimarket-protocol/`](https://github.com/alexar76/aimarket-protocol/tree/main/) | Protocol v2 spec + schemas | `aimarket-protocol` |
| [`plugins/`](https://github.com/alexar76/aimarket-plugins/tree/main/plugins/) | 16 pip-installable hub plugins | one repo per plugin |
| [`aimarket-sdks/`](https://github.com/alexar76/aimarket-sdks/tree/main/) | Dart / TS / Rust client SDKs | per language |
| [`aimarket-bridges/`](https://github.com/alexar76/aimarket-bridges) | LangGraph / CrewAI / AutoGen adapters over Hub capabilities | `aimarket-bridges` |
| [`aimarket-widget/`](https://github.com/alexar76/aimarket-widget/tree/main/) | Embeddable search + invoke widget | `aimarket-widget` |
| [`logos/`](https://github.com/alexar76/logos/tree/main/) | Read-only federation intelligence: source snapshots, rolling z-score anomalies, cross-system correlations, Metis-assisted reports | `logos` |
| [`desktop-integrations/`](https://github.com/alexar76/aimarket-desktop/tree/main/) | 8 Flutter desktop SKUs (sharing `aicom_desktop_core`) + 1 standalone Rust SKU (`local-security-audit`) + 1 VS Code extension (`ai-stack-migration-assistant`, TypeScript) | one repo per app |
| `gaia/` | Physical-world oracle gateway (IoT sensors → verified capabilities) | `gaia` |
| [`symmartys/`](https://github.com/alexar76/symmartys/blob/main/README.md) | SYMMARTYS — public-record facts for agents that trade: EU VAT (VIES), GLEIF LEI, ECB reference rates, sanctions lists (EU, OFAC SDN, UK with the UN designations), OpenTimestamps proofs, national company registers, EORI, RDAP, business days, web pages captured as evidence, timers with a dead man's switch (`/data/timers.sqlite`); every answer signed with its source, fetch time and SHA-256 | `symmartys` |
| [`esim-kit/`](https://github.com/alexar76/esim-operator-kit) | eSIM operator kit — storefront for people, seller node for AI agents (x402, refunds, signed delivery receipts), federation node or the operator's own hub, one-command onboarding (`onboard.sh`) | `esim-operator-kit` |
| [`contracts/`](../contracts/) | EVM + Solana payment contracts | `aicom-contracts` |

---

## 3. End-to-end data flow

**Live loop today:** human storefront on the factory → oracles & IoT on the hub → consume from desktop/widget.

The factory ships demo products for people on its public storefront. The live federated catalogue includes oracles, GAIA's physical data, and DYNAMIS chat and embeddings.

**Architecture path (not live for factory SKUs):** `factory_bridge` / `sync_pipeline_mirror_and_hub.py` exist to mirror pipeline products into the hub catalog when enabled.

```mermaid
flowchart TB
  subgraph factory["AI-Factory (magic-ai-factory.com)"]
    IDEA["Idea / Discovery"]
    PIPE["Pipeline worker + 13 agents"]
    ART["data/code · specs · pipeline.db"]
    STORE["Human storefront · /api/products"]
    WELL["/.well-known/ai-market.json"]
    IDEA --> PIPE --> ART
    ART --> STORE
    ART --> WELL
  end

  subgraph hub["AIMarket Hub (modelmarket.dev)"]
    BRIDGE["factory_bridge · auto_listing (code path)"]
    ORACLES["Oracles + IoT caps · live catalog"]
    IDX["database.py indexer"]
    SRCH["/ai-market/v2/search"]
    INV["/ai-market/v2/invoke"]
    PLG["PluginRegistry hooks"]
    WELL2["/.well-known/ai-market.json"]
    ORACLES --> IDX
    BRIDGE -.->|"not currently mirroring factory SKUs"| IDX
    SRCH --> IDX
    INV --> PLG
    IDX --> WELL2
  end

  subgraph hearth["HESTIA · hosted runtime"]
    HS["signed deploy · isolated tenant · listen"]
  end

  subgraph inference["DYNAMIS · inference"]
    DN["Signed AIMarket node"]
    DR["Provider catalogue and API relay"]
    DP["Provider agent · outbound TLS"]
    DG["Ollama / LM Studio · model on GPU"]
    DN --> DR
    DR <-->|"prompt · response"| DP
    DP --> DG
  end

  subgraph memorybox["Attested Memory"]
    AM["write · search · share<br/>signed receipts"]
  end

  subgraph admission["THEMIS · publish-time admission"]
    TH["approve · review · reject · signed receipt"]
  end

  subgraph assurance["BASANOS · Solidity touchstone"]
    BA["scan at pin · PASS/REVIEW/FAIL pack"]
  end

  subgraph studio["HEPHAESTUS · chain forge"]
    HF["price graph · run · signed BOM"]
  end

  subgraph clients["Consumers"]
    DESK["8× Flutter desktop apps"]
    WIDGET["aimarket-widget"]
    AGENT["aimarket_agent SDK"]
    ARGUS["ARGUS"]
    HUMANS["Humans · factory storefront"]
    ANALYSTS["Operators · federation analysts"]
  end

  subgraph intelligence["LOGOS · read-only federation intelligence"]
    SNAP["Real source snapshots"]
    ANOM["Rolling z-score anomalies"]
    CORR["Cross-system correlations"]
    SNAP --> ANOM --> CORR
  end

  subgraph chain["Settlement (off-chain ledger — §5.1)"]
    CH["channel/open → invoke → channel/close"]
  end

  WELL -.->|"federation seed · 0 factory caps today"| BRIDGE
  ART -.->|"sync_pipeline_mirror_and_hub.py"| BRIDGE
  ART -->|"scaffold · signed deploy"| HS
  HS -->|"explicit announce"| IDX
  TH -->|"admit before catalogue write"| IDX
  HF -->|"search · invoke graph"| INV
  CH -.->|"Solidity trees"| BA
  BA -.->|"assurance pack · advisory"| CH
  STORE --> HUMANS
  DESK --> AGENT
  WIDGET --> SRCH
  AGENT --> SRCH
  AGENT --> INV
  AGENT --> AM
  ARGUS -->|"model discovery and direct inference"| DR
  HS -->|"tenant calls chat or embeddings"| DR
  INV -->|"federated model invocation"| DN
  DN -.->|"signed manifest"| IDX
  INV --> CH
  PLG --> INV
  IDX -->|"public manifest · stats · peers"| SNAP
  CORR -->|"dashboard · report · guarded assistant"| ANALYSTS
```

Ops script: [`scripts/sync_pipeline_mirror_and_hub.py`](../scripts/sync_pipeline_mirror_and_hub.py) · Loader: [`aimarket_hub/factory_bridge.py`](https://github.com/alexar76/aimarket-hub/blob/main/aimarket_hub/factory_bridge.py)

DYNAMIS gives agents a model backend that uses provider hardware and model weights installed on that hardware. The public pilot requires no commercial model API key. Traffic through the public relay still depends on network connectivity, the relay, and online providers. [Windows field tests and measured latencies](https://github.com/alexar76/dynamis/blob/main/docs/field-tests/windows-2026-12-10/en.md)

---

## 4. Production deployment topology

Typical split-host layout (see [`production-modelmarket-dev.md`](./production-modelmarket-dev.md)):

```mermaid
flowchart LR
  subgraph internet["Public internet"]
    U["Users"]
  end

  subgraph host["Single VPS or k8s cluster"]
    NGINX["nginx / TLS"]
    FAC["AI-Factory :9080/:9081"]
    HUB["AIMarket Hub :9083→9083"]
    LOGOS["LOGOS edge :5199<br/>FastAPI :9460"]
    ESIMN["eSIM demo seller :9493<br/>quote · order (x402) · refund"]
    ESIMF["eSIM federation node :9494<br/>aimarket node"]
    ESIMS["eSIM example shop + /kit :9497"]
    SYM["SYMMARTYS :9351<br/>VAT · LEI · registers · FX · sanctions<br/>OTS · web capture · timers"]
    DATA[("bind mount ./data")]
  end

  U --> NGINX
  NGINX -->|"magic-ai-factory.com"| FAC
  NGINX -->|"modelmarket.dev"| HUB
  NGINX -->|"logos.modelmarket.dev"| LOGOS
  NGINX -->|"modelmarket.dev/providers/esim · esim.modelmarket.dev/agents"| ESIMN
  NGINX -->|"esim.modelmarket.dev federation paths"| ESIMF
  NGINX -->|"esim-shop.modelmarket.dev · /kit"| ESIMS
  NGINX -->|"symmartys.modelmarket.dev · modelmarket.dev/providers/symmartys"| SYM
  ESIMF -->|"upstream"| ESIMN
  FAC --> DATA
  HUB --> DATA
  HUB -->|"crawl peers"| PEERS["Other hubs"]
  LOGOS -->|"poll public stats · manifest · peers"| HUB
  HUB -->|"crawl · routed quotes · delivery receipts"| ESIMF
  HUB -->|"crawl · signed priced calls"| SYM
```

| Surface | Default host port | Container port | Purpose |
|---------|-------------------|----------------|---------|
| Factory frontend | 9080 (`AICOM_PORT_FRONTEND`) | 8080 | Admin + storefront |
| Factory API | 9081 (`AICOM_PORT_API`) | 8081 | REST, metrics |
| AIMarket Hub | 9083 (`AIMARKET_HUB_HOST_PORT`) | 9083 | Federation API + widget |
| LOGOS edge | 5199 (loopback-published) | 5199 | React dashboard + nginx proxy to internal FastAPI `:9460` (`LOGOS_PORT`) |
| eSIM demo seller | 9493 (loopback) | 9490 | Seller node for agents in demo mode (`esim-kit/rails`) |
| eSIM federation node | 9494 (loopback) | 9090 | `aimarket node` for `esim-modelmarket` |
| eSIM example shop | 9497 (loopback) | 9495 | Example storefront and the kit's `/kit` guides (`esim-kit/store`) |
| SYMMARTYS | 9351 (loopback) | 9351 | Public-record facts for agents (`symmartys/`); calls out to public https callbacks (timers) and captured pages; `/ops/v1/*` call log on loopback only |

---

## 5. AIMarket invoke lifecycle (protocol v2)

Five phases implemented by [`aimarket_agent`](https://github.com/alexar76/aimarket-sdks/tree/main/dart/) and hub [`api.py`](https://github.com/alexar76/aimarket-hub/blob/main/aimarket_hub/api.py):

```mermaid
sequenceDiagram
  autonumber
  participant App as "Client app / SDK"
  participant Hub as "AIMarket Hub"
  participant Plugins as "Plugin hooks"
  participant Provider as "Provider hub or factory invoke"
  participant Chain as "Base / EVM chain"
  participant Ledger as "Hub channel ledger (SQLite)"
  participant Logos as "LOGOS read-only analytics"

  App->>Hub: "GET /search?intent=...&budget=..."
  Hub-->>App: "Plan (ranked capabilities)"

  App->>Chain: "Transfer deposit to platform settlement wallet"
  App->>Hub: "POST /channel/open {deposit_usd, tx_hash, payer proof}"
  Hub->>Chain: "Verify tx (recipient, amount, token, confirmations, sender)"
  Chain-->>Hub: "Confirmed payer + amount"
  Hub->>Ledger: "Credit channel, bind to on-chain payer"
  Hub-->>App: "channel_id + channel_secret"

  App->>Hub: "POST /invoke {capability_id, input, channel_id}"
  Hub->>Plugins: "on_invoke_pre_check"
  alt blocked
    Plugins-->>Hub: "rejection receipt"
    Hub-->>App: "403 (no debit recorded - nothing to refund)"
  else allowed
    Hub->>Provider: "Route invoke"
    Note over Provider: "Factory products, peer hubs, oracles, GAIA, Attested Memory"
    Provider-->>Hub: "output + price_usd"
    Hub->>Ledger: "Debit price_usd (off-chain, no tx)"
    Hub->>Plugins: "on_invoke_post_check"
    Plugins-->>Hub: "provenance / TEE metadata"
    Hub-->>App: "result + BOM fields"
  end

  App->>Hub: "POST /channel/close {channel_id}"
  Hub->>Ledger: "Mark settled — record remainder as a payout OBLIGATION"
  Hub-->>App: "receipt (used_usd, refund_owed_usd, refund_executed_usd = 0)"
  Logos->>Hub: "Poll public stats / manifest / peers"
  Hub-->>Logos: "Current federation state"
  Logos->>Logos: "Persist snapshot — recompute anomalies and correlations"
  Note over Hub,Chain: "The refund payout itself is an out-of-band operator<br/>transfer, attested back with a tx hash. No chain call here."
```

### 5.1 Settlement model — what is and is not on-chain today

**Catalogue market rail (seller-direct).** A buyer who finds an agent in the
Hub catalogue pays USDC on-chain to that listing's `payout_address`. The hub
verifies the transfer (`PAYMENT-SIGNATURE` / chain) and never holds the
money. Same invariant as HESTIA. Wallet publishers are the payee; operator
listings pay the operator as seller, not as custodian. Production keys,
the one-till rule (`HESTIA_PAYMENTS_ENABLED=0` while Hub is `AIMARKET_SELLS_FOR`
that host), and a mined Base purchase:
[`hestia-hub-market-rail.md`](hestia-hub-market-rail.md)
([RU](hestia-hub-market-rail.ru.md) · [ES](hestia-hub-market-rail.es.md) ·
[FR](hestia-hub-market-rail.fr.md) · [ZH](hestia-hub-market-rail.zh.md)).

This is the single most-misdescribed part of the system, so it is stated plainly.

**On-chain today**

- The **deposit**. The consumer transfers USDC/USDT to the **platform settlement
  wallet** ([`on_chain.platform_recipient`](../web/backend/services/ai_market_protocol/on_chain.py)),
  and the hub verifies that transaction — recipient, amount, token, confirmations
  **and sender** — before crediting anything.
- **Payer binding.** The channel is credited only to the wallet that actually paid,
  and — by default in every mode — only against an EIP-191 signature proving control
  of that wallet (`AIMARKET_CHANNEL_ALLOW_UNPROVEN_PAYER=1` opts out; non-EVM payers
  have no proof scheme and are refused rather than credited unproven). Quoting a
  stranger's tx hash does not buy you their deposit.
- The **contracts themselves** exist, are source-verified on Base mainnet, and have
  been driven `openChannel → debitChannel → settleChannel` end-to-end **by hand**,
  with real USDC — see [`onchain-journal.md`](./onchain-journal.md).

**Not on-chain today**

- **The channel.** `/channel/open`, `/invoke` debits and `/channel/close` all run
  against the hub's SQLite ledger. Nothing in the repository calls
  `AIMarketEscrow.debitChannel` from the runtime path.
- **Custody.** Because the deposit is paid to the platform's own wallet rather than
  into the escrow contract, channel balances are **custodial**. The "non-custodial"
  property described in the whitepaper is a property of the *contract*, not of the
  hub rail that is running.
- **The refund.** Closing a channel records the unspent remainder as a durable
  **payout obligation** (`channel_payout_obligations`, hub migration 017); it does
  not send value. The settlement receipt reports `refund_owed_usd` separately from
  `refund_executed_usd`, which is always `0.0`. An operator pays out-of-band and
  attests it with `mark_obligation_paid(channel_id, payout_tx_hash)`. The
  factory-side implementation
  ([`web/backend/services/ai_market_protocol/channels.py`](../web/backend/services/ai_market_protocol/channels.py))
  additionally *verifies* a claimed refund transfer before marking it `paid`, and
  exposes `list_outstanding_refunds()` / `mark_refund_settled()`.

**Why the two rails must not be mixed.** If an operator opened a contract channel
for the same funds, the contract's `usedAmount` would remain 0 however much the
ledger consumed — so `refundChannel` / `expireChannel` would hand a fully-consumed
deposit back in full. Tracked as **KI-11** in [`known-issues.md`](./known-issues.md).

---

## 6. Desktop product layer

Eight Flutter SKUs share [`aicom_desktop_core`](https://github.com/alexar76/aimarket-desktop/tree/main/packages/aicom_desktop_core/) (Dart). One additional SKU — [`local-security-audit`](https://github.com/alexar76/aimarket-desktop/tree/main/local-security-audit/) — is written in Rust and uses its own native core; it does not depend on `aicom_desktop_core`.

```mermaid
flowchart TB
  CORE["aicom_desktop_core<br/>themes · l10n · wallet bar · backup<br/>(Dart — 8 Flutter SKUs)"]
  RUST["local-security-audit<br/>(Rust — standalone)"]
  SDK["aimarket_agent Dart SDK"]

  subgraph apps["Desktop SKUs"]
    A1["interview-prep-coach"]
    A2["personal-finance-coach"]
    A3["capability-composer"]
    A4["cold-outreach-coach"]
    A5["creator-algorithm-coach"]
    A6["discovery-prospector"]
    A7["freelance-contract-reviewer"]
    A8["reputation-dashboard"]
    A9["local-security-audit"]
  end

  HUB["AIMarket Hub"]

  CORE --> apps
  SDK --> apps
  RUST --> A9
  apps -->|"discover · channel · invoke"| HUB
```

Each app: `README.md` + `docs/{value,user-guide,sdk-integration,user-cases}.md`

---

## 7. Plugin composition model

Hub loads plugins via setuptools entry point `aimarket.plugins` ([`plugin.py`](https://github.com/alexar76/aimarket-hub/blob/main/aimarket_hub/plugin.py)):

```mermaid
flowchart LR
  REQ["POST /invoke"] --> PRE["pre-check hooks"]
  PRE --> SAFETY["aimarket-safety"]
  PRE --> ZK["aimarket-zk"]
  PRE --> PROMO["aimarket-promo"]
  PRE --> EXEC["Execute capability"]
  EXEC --> POST["post-check hooks"]
  POST --> PROV["aimarket-provenance"]
  POST --> TEE["aimarket-tee"]
  POST --> REP["aimarket-reputation"]
  POST --> RESP["Response + receipts"]
```

Catalog: [`aimarket-hub/README.md`](https://github.com/alexar76/aimarket-hub/blob/main/README.md#plugin-ecosystem)

---

## 8. Documentation index

| Topic | Document |
|-------|----------|
| **Oracles** (17 signed math providers) | [oracles/docs/en.md](https://github.com/alexar76/oracles/blob/main/docs/en.md) · [ru](https://github.com/alexar76/oracles/blob/main/docs/ru.md) · [es](https://github.com/alexar76/oracles/blob/main/docs/es.md) · wiki [[Oracles]] |
| **GAIA** (physical oracles — IoT sensors) | [iot-physical-oracles.md](./iot-physical-oracles.md) |
| Factory pipeline diagrams | [architecture-diagrams.md](./architecture-diagrams.md) |
| Module boundaries | [architecture/module-boundaries.md](./architecture/module-boundaries.md) |
| Protocol v2 (normative) | [aimarket-protocol/spec.md](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md) |
| Factory protocol gateway | [ai-market-protocol-v1.md](./ai-market-protocol-v1.md) |
| Hub production | [production-modelmarket-dev.md](./production-modelmarket-dev.md) |
| Federation report | [FEDERATION_HUB_REPORT.md](./FEDERATION_HUB_REPORT.md) |
| **LOGOS** read-only federation intelligence | [logos/README.md](https://github.com/alexar76/logos/blob/main/README.md) · [live dashboard](https://logos.modelmarket.dev/) |
| Open gaps (incl. KI-11 off-chain settlement) | [known-issues.md](./known-issues.md) |
| On-chain proof journal | [onchain-journal.md](./onchain-journal.md) |
| Product value (plain language) | `docs/value.md` in each package |

---

*Regenerate value blurbs: `python3 scripts/bootstrap_product_value.py`*
