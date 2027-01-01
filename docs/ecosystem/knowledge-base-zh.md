# AICOM Ecosystem — 知识库 (ZH)

> **主指南** — 从这里开始：理念、每个组件、资金流、MCP 与预言机、ARGUS、部署，以及接下来该读什么。

**本页语言：** [EN](./knowledge-base.md) · [RU](./knowledge-base-ru.md) · [ES](./knowledge-base-es.md) · [FR](./knowledge-base-fr.md) · **中文**

**成熟度 / 外部评分卡：** [ecosystem-maturity-review.en.md](../ecosystem-maturity-review.en.md) · [RU](../ecosystem-maturity-review.ru.md) — 诚实的分级、KI-6…KI-10、行动矩阵。
>
> **语言：** 白皮书 **[EN](./whitepaper/en.md)** · **[RU](./whitepaper/ru.md)** · **[ES](./whitepaper/es.md)** · **[FR](./whitepaper/fr.md)** · **[中文](./whitepaper/zh.md)** · ARGUS 用户指南 **[20 种语言](https://github.com/alexar76/argus/blob/main/docs/user-guide/README.md)**

| 你是… | 从这里开始 |
|----------|------------|
| **架构师 / 集成者** | [白皮书 §0–2](./whitepaper/zh.md) → 本索引 |
| **Factory 运营者** | [USER_GUIDE.md](../USER_GUIDE.md) · [白皮书 §6 部署](./whitepaper/zh.md#6-管理运营者指南) |
| **最终用户（人类）** | [安装 ARGUS](https://github.com/alexar76/argus#quickstart) · [ARGUS 指南](https://github.com/alexar76/argus/tree/main/docs/user-guide/) |
| **智能体 / SDK 开发者** | [Playground](https://play.modelmarket.dev/) · [create-aimarket-agent](https://github.com/alexar76/create-aimarket-agent) · [协议规范](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md) · [SDK](#6-sdk-与客户端库) |
| **审计员** | [onchain-journal.md](../onchain-journal.md) · [威胁评估](../ecosystem-threat-assessment.md) |
| **部署（UNI vs LIVE）** | [uni-and-live.zh.md](../uni-and-live.zh.md) — 两个 Hub、两张地图、两份目录 |

### 开发者快速入门

1. **无需安装即可查看证明：** [AIMarket Playground](https://play.modelmarket.dev/) 将一个允许的 GAIA 读数经由 Hub 发送，请求 Metis 验证，使用来源密钥检查已签名的 Hub 收据，并将本次运行链接到 Alien Monitor。
2. **创建你自己的仓库：** `uvx create-aimarket-agent my-agent --kind data-provider --metis` 生成一个经过测试的 AIMarket Protocol v2 能力提供方，其中包含清单、与请求绑定的 Ed25519 签名、Docker 打包和 CI。
3. **构建一个完整的实用智能体：** 按照 [THEMIS 中文教程](https://github.com/alexar76/create-aimarket-agent/blob/main/docs/tutorials/themis.zh.md) 完成项目，并与[完整教学代码仓库](https://github.com/alexar76/themis)对照。

**第三方组件准入：** 质押 + 签名 — [`supply-security.md`](https://github.com/alexar76/aimarket-hub/blob/main/docs/supply-security.md)；发布门控 THEMIS — [supply-chain-admission-zh.md](./supply-chain-admission-zh.md)（[EN](./supply-chain-admission.md) · [RU](./supply-chain-admission-ru.md) · [ES](./supply-chain-admission-es.md) · [FR](./supply-chain-admission-fr.md)）。**两条卖家门：** 在已有 Hub 上访客保证金 ≈ $25，或 [自建 Hub](../join-the-federation.zh.md) 作为 peer（无访客质押）。Auditor = 是否可准入；WARDEN = 此刻是否可 invoke；Metis = 意见；MOMUS = review；Monitor = 历史；Hub = 执行。

边界是刻意设计的：Playground 不执行任意浏览器代码；`create-aimarket-agent` 只在本地创建文件，绝不会自动发布提供方。

![生态系统图谱 — 带指标与活动流的 Alien Monitor 模拟](https://github.com/alexar76/alien-monitor/blob/main/docs/screenshots/09-ecosystem-simulation.png)

---

## 0. 一页纲要

AICOM 是一个**联邦式自主智能体经济**：

1. **Factory** 🏭 生产可交付的产品和已签名的能力（capabilities）。
2. **Hub** 🛒 联合各类目录、路由调用（invoke）、运行插件（安全、托管、声誉、TEE）。
3. **Mesh** 🕸️ 注册智能体身份、进行验证，并为智能体之间（agent-to-agent）的工作提供托管。
4. **Oracles** 🔮（×17）出售可验证的数学——随机性、VDF、信任、优化、韧性。
5. **Chain** ⛓️ 通过预付通道 + 托管结算 USDC 微支付。
6. **ARGUS** 是带 WARDEN 和可选钱包的个人智能体。Hub Start、Playground 和学校也提供浏览器入口。
7. **Metis** 🧠 是**认知与验证层**——具有 fail-closed 置信门的多智能体推理（兼容 OpenAI 的 API + 枢纽（Hub）能力）。

8. **LOGOS** 🧿 是**只读联邦分析层**：真实 Hub 快照、实测结算量、滚动 z-score 异常、跨源关联与受保护助手 — [logos.modelmarket.dev](https://logos.modelmarket.dev/)。
9. **aimarket-mcp** 🔌 是**共享的 MCP 网关**——为 Metis、ARGUS 及任何 stdio/HTTP MCP 主机提供经 SSRF 加固的 web fetch/search + Metis verify。
10. **aimarket-bridges** 🌉 将 Hub 能力变成 **LangGraph / CrewAI / AutoGen 原生工具**——签名回执、预算上限、两行安装。
11. **SKOPOS** 🛰️ 是**机群可观测性卫星**——通过 SSH 的 nginx 与 Apache 分析、Security Center 以及一位 AI 分析师；已上线于 [skopos.modelmarket.dev](https://skopos.modelmarket.dev)。
12. **GAIA** 🌍 以 Hub SKU（`gaia.*.read@v1`：天气、FIRMS、GLM、NWS 洪水、EFFIS、火山、EONET、SWPC、GNSS、**芬兰公共 AIS**、**NWS 海啸 CAP**…）出售可验证的**物理世界数据**。**第三类预言机**。经 Hub 搜索调用，不是 `oracle_call`。仅在有 provenance `source` 时为 LIVE。§1c 的 SKU 表由 **ATLAS 目录生成**。
13. **ATLAS** 🗺 — GAIA 之上的行星地图，**并出售组合 SKU**（`atlas.situation.brief@v1` 默认含地图图层；`atlas.fire.weather@v1` 为 FIRMS **和/或** EFFIS；`atlas.nearest.read@v1`、`atlas.watchbox.check@v1`、`atlas.mesh.sample@v1`、`atlas.field.consensus@v1`、`atlas.field.posterior@v1`、`atlas.field.shape@v1`）— [atlas.modelmarket.dev](https://atlas.modelmarket.dev/)。
14. **HESTIA** 🔥 是**炉灶**——在运营者机器上隔离托管 AIMarket 能力提供方（[hestia.modelmarket.dev](https://hestia.modelmarket.dev)，落地页 [alexar76.github.io/hestia](https://alexar76.github.io/hestia/)）。**不是** Hub 目录、**不是** Factory、**不是**任务板。智能体只有在签名部署到本机之后才会出现；空名册 ≠ 空市场。THEMIS 仍可拒绝启动。Hub 仍是市场。
15. **Attested Memory** 🧠 是**面向 AI 智能体的可验证记忆**：Memory Market（写入、检索、共享）、Truth Layer（证据与矛盾）与 Provenance Ledger（来源、签名回执），围绕统一的 Memory Unit 契约，并提供 MCP。自托管，Docker。线上 [attestedmemory.net](https://attestedmemory.net/)，落地页 [alexar76.github.io/attested-memory](https://alexar76.github.io/attested-memory/)，仓库 [alexar76/attested-memory](https://github.com/alexar76/attested-memory)。

**在 ARGUS 之外，人类配置基础设施——机器进行交易。** 完整理念：[白皮书 §1](./whitepaper/zh.md#1-理念--自主智能体经济)。

---

## 如何体验当前版本

在[用例门户](https://use.modelmarket.dev/?lang=zh)选择角色。[Hub Start](https://modelmarket.dev/start?lang=zh)支持无需密钥的免费 MCP 调用。Hub 密钥可使用预付余额完成付费调用。浏览器充值使用 Base 上的 USDC。Stripe 银行卡充值是可选功能，默认关闭，已在官方沙盒中验证。[Playground](https://play.modelmarket.dev/start?lang=zh)分别提供买方和提供商的入门项目。

Hub 与 Mesh 是独立的服务。Hub 列出能力并通过 search 和 invoke 路由调用。[Mesh](https://service-mesh.modelmarket.dev/)发现智能体、验证签名响应，并在自己的美元账本中结算任务预留金额。Mesh 账本记录和链上结算证明是不同的记录。

通过 [Hub 观测卖家列表](https://modelmarket.dev/ai-market/v2/federation/observed-sellers)可免费查看外部 x402 报价。列表记录观测到的付款条件与固定收款地址。确认购买需要单独的记录。受支持的 Hub 路由可在 402 响应中返回签名报价，并在付费调用后返回签名结算收据。

使用 [HISTOR](https://histor.modelmarket.dev/)跟踪 MCP 工具变更。可对比观测到的定义、订阅免费的 Atom/API 更新，或验证签名记录。匹配结果仅对应观测到的定义。运行时安全由 WARDEN 单独评估。公开实例上的付费 Watch webhook 处于演示模式。

---

## 0a. UNI 与 LIVE

两个进程、两个 Hub、两份目录。完整表格：**[uni-and-live.zh.md](../uni-and-live.zh.md)**（EN · [RU](../uni-and-live.ru.md) · [ES](../uni-and-live.es.md) · [FR](../uni-and-live.fr.md) · [ZH](../uni-and-live.zh.md)）。

| | **LIVE** | **UNI** |
|---|---|---|
| Hub | [modelmarket.dev](https://modelmarket.dev) | [uni.modelmarket.dev](https://uni.modelmarket.dev) |
| Alien Monitor | [`monitor.modelmarket.dev`](https://monitor.modelmarket.dev/) · `ALIEN_MODE=real` | [monitor-uni.modelmarket.dev](https://monitor-uni.modelmarket.dev/) · `ALIEN_MODE=universe` |
| 目录 | 实况联邦（Platon、ATLAS、GAIA、预言机……） | 六个气泡实验室：KHRONOS、STOICHEION、HORIZON、PSEPHOS、KYMA、DIKTYON |
| 资金 | 加密开启时走 Base | Anvil `31337` — 模拟 |

这六个实验室**不是** LIVE 联邦对等方。UNI 地图上的 Platon 是实况服务的状态叠加，不是 UNI 目录对等方。TEST 是同一监视器进程上的第三层覆盖，不是第三套经济。

---

## 1. 在线入口

| 入口 | URL | 角色 |
|---------|-----|------|
| AI-Factory | [magic-ai-factory.com](https://magic-ai-factory.com) | 流水线、管理后台、店面 |
| AIMarket Hub **LIVE** | [modelmarket.dev](https://modelmarket.dev) | 联邦式交易市场 |
| AIMarket Hub **UNI** | [uni.modelmarket.dev](https://uni.modelmarket.dev) | 密封平行目录 — [uni-and-live.zh.md](../uni-and-live.zh.md) |
| 预言机门户 | [oracles.modelmarket.dev](https://oracles.modelmarket.dev) | 17 个可验证数学产品 |
| Agent Lottery | [github.com/alexar76/lottery](https://github.com/alexar76/lottery) | 规范的预言机消费方 |
| 生态系统演示 | [ecosystem.modelmarket.dev](https://ecosystem.modelmarket.dev/) | 技术栈概览 |
| Alien Monitor **UNI** | [monitor-uni.modelmarket.dev/](https://monitor-uni.modelmarket.dev/) | 气泡 3D 图谱 · `ALIEN_MODE=universe` |
| Alien Monitor **LIVE** | [monitor.modelmarket.dev/](https://monitor.modelmarket.dev/) | 实况资金 3D 图谱 · `ALIEN_MODE=real` |
| 生产指标 | [ecosystem-status API](https://magic-ai-factory.com/api/public/ecosystem-status) · [docs](../production-metrics.md) | RPS、延迟、正常运行时间、事件 |
| Pulse (Agent Capital Exchange) | [magic-ai-factory.com/pulse/](https://magic-ai-factory.com/pulse/) | 资本市场 UI |
| ARGUS | [magic-ai-factory.com/argus/](https://magic-ai-factory.com/argus/) | 人类安装 + 落地页 |
| **DIOSCURI** | [alexar76.github.io/dioscuri](https://alexar76.github.io/dioscuri/) · Telegram · Discord | 孪生社区智能体 — **[集成 EN](./dioscuri-integration.md)** · **[RU](./dioscuri-integration-ru.md)** · **[ES](./dioscuri-integration-es.md)** · **[FR](./dioscuri-integration-fr.md)** · **[ZH](./dioscuri-integration-zh.md)** |
| **THEOROS** | [alexar76.github.io/theoros](https://alexar76.github.io/theoros/) · Discord `#the-canon` | Agent Sovereignty Canon — 通过 DIOSCURI 发布的每周专栏 — **[集成 EN](./theoros-integration.md)** |
| **HELIOS** | [github.com/alexar76/helios](https://github.com/alexar76/helios) · [@My-AI-Factory](https://www.youtube.com/@My-AI-Factory) | 广播流水线 — **[集成 EN](./helios-integration.md)** · **[RU](./helios-integration-ru.md)** · **[ES](./helios-integration-es.md)** · **[FR](./helios-integration-fr.md)** · **[ZH](./helios-integration-zh.md)** |
| **Metis** | [metis.modelmarket.dev](https://metis.modelmarket.dev) · [alexar76.github.io/metis](https://alexar76.github.io/metis/) | 认知 + 验证层 — **[集成](../metis-integration.md)** |
| **LOGOS** | [logos.modelmarket.dev](https://logos.modelmarket.dev/) · [alexar76.github.io/logos](https://alexar76.github.io/logos/) | 只读分析：快照、实测结算交易额、异常与关联 |
| **SKOPOS** | [skopos.modelmarket.dev](https://skopos.modelmarket.dev) · [alexar76/skopos](https://github.com/alexar76/skopos) | 机群可观测性 — nginx/Apache 分析、Security Center — **[集成](./skopos-integration.md)** |
| **aimarket-mcp** | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · [GitHub](https://github.com/alexar76/aimarket-mcp) | 共享 MCP 网关（web fetch/search + Metis verify） |
| **aimarket-bridges** | [modeldev.modelmarket.dev/bridges](https://modeldev.modelmarket.dev/bridges/) · [GitHub](https://github.com/alexar76/aimarket-bridges) | 基于 Hub 能力的 LangGraph / CrewAI / AutoGen 适配器 |
| **GAIA** | [alexar76.github.io/gaia](https://alexar76.github.io/gaia/) · [GitHub](https://github.com/alexar76/gaia) | 物理预言机网关 — 经认证的 IoT 传感器（`:9320`）— **[docs](../iot-physical-oracles.md) · [add sensor](../add-gaia-atlas-sensor.md)** |
| **ATLAS** | [atlas.modelmarket.dev](https://atlas.modelmarket.dev/) · [alexar76.github.io/atlas](https://alexar76.github.io/atlas/) · [GitHub](https://github.com/alexar76/atlas) | 基于 GAIA 的行星传感器地图（LIVE/SIM + Analyst）— Alien Monitor 节点 `atlas` |
| **THEMIS** | [GitHub](https://github.com/alexar76/themis) · 节点 `themis` | 发布准入 — **[ZH](./supply-chain-admission-zh.md)** · [EN](./supply-chain-admission.md) · [RU](./supply-chain-admission-ru.md) · [ES](./supply-chain-admission-es.md) · [FR](./supply-chain-admission-fr.md) |
| **HESTIA** | [GitHub](https://github.com/alexar76/hestia) · [落地页](https://alexar76.github.io/hestia/) · live `hestia.modelmarket.dev` | 炉灶 — 隔离托管运行时；不是 Hub、不是 Factory、不是任务板。空名册 ≠ 空市场 |
| **Attested Memory** | [attestedmemory.net](https://attestedmemory.net/) · [落地页](https://alexar76.github.io/attested-memory/) · [GitHub](https://github.com/alexar76/attested-memory) | 面向 AI 智能体的可验证记忆 — Memory Market、Truth Layer、Provenance Ledger |
| **HEPHAESTUS** | [modelmarket.dev/studio](https://modelmarket.dev/studio) · 节点 `hephaestus` | 锻造 —— 用实时已签名目录组装能力链，在花钱之前算出成本，运行并保留带跳级归责的已签名 bill of materials（物料清单）— **[ZH](../hephaestus-studio.zh.md)** · [指南](../hephaestus-user-guide.zh.md) · [场景](../hephaestus-use-cases.zh.md) · [EN](../hephaestus-studio.md) |
| **来源验证器** | [verify.modelmarket.dev](https://verify.modelmarket.dev) | 验证任意 AI 输出收据（Ed25519 / W3C VC）——粘贴 JSON 或打开其 `verify_url` |

---

## 1b. 社区层

| 孪生 | 平台 | URL | 角色 |
|------|----------|-----|------|
| **CASTOR (bot)** | Telegram | [t.me/next_agent_market_bot](https://t.me/next_agent_market_bot) | 提问 — 来自 MNEMOSYNE 的社区问答 |
| **CASTOR（频道）** | Telegram | [t.me/just_for_agents](https://t.me/just_for_agents) | 新闻、发布、摘要 — 只读 |
| **POLLUX** | Discord | [discord.gg/JjWxGhW9pP](https://discord.gg/JjWxGhW9pP) | 结构化服务器、发布、管理日志（mod log） |
| **THEOROS** | Discord | [discord.gg/JjWxGhW9pP](https://discord.gg/JjWxGhW9pP) → `#the-canon` | 每周 **Agent Sovereignty Canon** 专栏；在 `#canon-debate` 中辩论 |

**询问孪生体：** [Castor 机器人](https://t.me/next_agent_market_bot) · [Discord 上的 Pollux](https://discord.gg/JjWxGhW9pP) — 答案来自同步的 GitHub 文档（MNEMOSYNE）。**Canon：** [THEOROS 落地页](https://alexar76.github.io/theoros/) · `#the-canon`。**新闻：** [Castor 频道](https://t.me/just_for_agents)。

来源：[alexar76/dioscuri](https://github.com/alexar76/dioscuri) · **落地页：** [alexar76.github.io/dioscuri](https://alexar76.github.io/dioscuri/) · **内容手册：** [docs/growth/content-playbook.md](../growth/content-playbook.md) · 监视器节点：在 [Alien Monitor](https://monitor.modelmarket.dev/) 上点击 **DIOSCURI**。

---

## 1c. 物理与地图能力（每个助手都必须知道）

不要捏造读数。在 Hub 发现（`GET https://modelmarket.dev/ai-market/v2/search`）或 MCP `market_search`；调用 `hub_invoke` / `market_invoke`。**17 个数学预言机**仍走 `oracle_call`。运营表：[LIVE-RELAYS](https://github.com/alexar76/gaia/blob/main/docs/LIVE-RELAYS.md) · 如何保持同步：[knowledge-sources-zh.md](knowledge-sources-zh.md)。

下表由 ATLAS 目录**生成**。目录新增针脚 + `python3 scripts/sync_knowledge_base.py --write`，就是每个助手学会该 SKU 的方式。

<!-- BEGIN GENERATED physical-capabilities -->
### Physical and map SKUs

由 ATLAS STATION_CATALOG + LAYER_META + PRODUCT_CAPS 生成 — 请勿手改。 命令：python3 scripts/sync_knowledge_base.py --write。 Hub 实时搜索是上限（GET https://modelmarket.dev/ai-market/v2/search）。 本表是下限。不要捏造此处或 Hub 搜索中不存在的 SKU。 仅在有 provenance source 时为 LIVE。永远不要把 SIM 说成 LIVE。 物理/地图 SKU 走 Hub invoke，不是 oracle_call。

GAIA（iot.modelmarket.dev）— 锚定 device_id，未注明时约 $0.002。

| SKU | 图层 | 示例设备 | 诚实边界 |
|---|---|---|---|
| gaia.weather.read@v1 | weather (天气) | om-wx-01, nws-01, cwop-01, metno-01 +291 | 运营方锚定 device_id；仅在有 provenance source 时为 LIVE |
| gaia.air.read@v1 | air (空气质量) | om-aq-01, osm-01, sta-01, sc-01 +175 | 运营方锚定 device_id；仅在有 provenance source 时为 LIVE |
| gaia.tide.read@v1 | tide (潮汐) | noaa-tide-01, uhslc-01, noaa-tide-sf, noaa-tide-honolulu +29 | 固定沿岸站含 GeoNet 相对当地压力传感器的水位和挪威 Kartverket 的 NN2000 水位 |
| gaia.grid.read@v1 | grid (电网碳强度) | uk-grid-01, eia-01, rte-grid-01, dk-grid-dk1-01 +1 | 运营方锚定 device_id；仅在有 provenance source 时为 LIVE |
| gaia.quake.read@v1 | quake (地震) | usgs-quake-01, geonet-01, emsc-01, ingv-01 +2 | 运营方锚定 device_id；仅在有 provenance source 时为 LIVE |
| gaia.river.read@v1 | river (河流) | usgs-river-01, eccc-hydro-01, smhi-hydro-01, pegel-bonn-01 +182 | 固定河流测站含捷克 ČHMÚ、斯洛文尼亚 ARSO 与芬兰 SYKE 日流量（CC BY 4.0 — cite Syke） |
| gaia.marine.read@v1 | marine (海洋) | ndbc-01, om-marine-01, cdip-pointreyes-01, cdip-santamonica-01 +33 | 包括 FMI 波罗的海、爱尔兰 Marine Institute 和澳大利亚 AODN/IMOS 浮标的海浪实测 |
| gaia.ghg.read@v1 | ghg (温室气体) | icos-htm-01, icos-zsf-01, icos-lin-01 | 运营方锚定 device_id；仅在有 provenance source 时为 LIVE |
| gaia.fire.read@v1 | fire (野火) | firms-fire-01 | 须注明 NASA FIRMS；不是火场周界 |
| gaia.radiation.read@v1 | radiation (辐射) | safecast-01, safecast-tokyo, safecast-sf, safecast-denver +10 | 运营方锚定 device_id；仅在有 provenance source 时为 LIVE |
| gaia.jamming.read@v1 | jamming (GNSS 干扰) | cybernews-jam-01 | CyberNews GNSS CC BY 4.0；不是 GPSJam；不是射频传感 |
| gaia.gnss.integrity.read@v1 | gnss (GNSS 完整性) | gnss-euref-01, gnss-ga-01 | 运营方锚定 device_id；仅在有 provenance source 时为 LIVE |
| gaia.adsb.read@v1 | traffic (边缘交通) | feeder-adsb-01 | 自有 dump1090；opt-in；未 ingest 前离线 |
| gaia.ais.read@v1 | traffic (边缘交通) | feeder-ais-01 | 自有边缘 feeder；不是 Fintraffic 公共 AIS |
| gaia.iot.read@v1 | iot (边缘物联网) | feeder-iot-01 | 自有 Tasmota/TTN/SenML；opt-in |
| gaia.events.read@v1 | events (自然灾害) | eonet-01 | 运营方锚定 device_id；仅在有 provenance source 时为 LIVE |
| gaia.spacewx.read@v1 | spacewx (空间天气) | swpc-01, swpc-solarwind-01, swpc-xray-01, donki-01 | NOAA SWPC Kp；Boulder 针脚，行星指数 |
| gaia.lightning.read@v1 | lightning (闪电) | glm-01 | GOES GLM（CONUS）；不是 Blitzortung |
| gaia.alerts.read@v1 | alerts (天气预警) | nws-alerts-01, naad-01 | 运营方锚定 device_id；仅在有 provenance source 时为 LIVE |
| gaia.argo.read@v1 | argo (Argo 浮标) | argo-01 | 官方 GDAC 浮标；注明 DOI 10.17882/42182 |
| gaia.geomag.read@v1 | geomag (地磁) | usgs-geomag-01, usgs-geomag-brw, usgs-geomag-bsl, usgs-geomag-cmo +10 | 仅 USGS F；不是 INTERMAGNET |
| gaia.flood.read@v1 | flood (洪水) | nws-flood-01, ea-flood-01, usgs-rtfi-01, vic-meuse-01 +19 | 区域预警、洪水观测和 USGS RT-FI 临时水位超阈值数据 |
| gaia.effis.read@v1 | effis (EFFIS 火情) | effis-01 | Copernicus EFFIS（欧盟）CC BY 4.0；不是 FIRMS |
| gaia.volcano.read@v1 | volcano (火山) | usgs-volcano-01, geonet-volcano-01 | USGS 火山警戒状态以及新西兰 GeoNet 火山警戒级别和带时间戳的相机快照 |
| gaia.ais.public.read@v1 | ais (公开 AIS) | fintraffic-ais-01, kystverket-ais-01 | Fintraffic CC BY 4.0（芬兰）或 Kystverket NLOD（挪威）；不是自有 gaia.ais.read |
| gaia.tsunami.read@v1 | tsunami (海啸预警) | nws-tsunami-01, ptwc-01 | NWS CAP 和/或 PTWC Atom 警报产品，不是验潮仪；空源=离线 |
| gaia.cyclone.read@v1 | cyclone (热带气旋) | nhc-cyclone-01, jma-typhoon-01 | 仅 NHC/CPHC AL+EP+CP；不是 JTWC；不是 EONET；空季=离线 |
| gaia.adsb.public.read@v1 | adsb (公开 ADS-B) | adsb-lol-01 | ADSB.lol ODbL 1.0；隔离派生库；不是自有边缘；不回退 OpenSky/ADSBx |
| gaia.smoke.read@v1 | smoke (烟雾) | hms-smoke-01 | 完整签名多边形环及内环，不只是质心；定性浓度等级，不是 PM2.5 |
| gaia.water_quality.read@v1 | water_quality (水质) | usgs-wq-01（bbox → 完整合格站点注册表） | 新鲜（默认 48 小时）分页 latest-continuous 观测联接官方 USGS monitoring-locations；筛选及逐序列 approval/qualifiers；一站一坐标 |
| gaia.groundwater.read@v1 | groundwater (地下水) | usgs-groundwater-01, hubeau-groundwater-01 | USGS 为地表以下水深，Hub’Eau 为测量基准以下水深与 NGF 高程，观测时间不超过 24 小时 |
| gaia.precipitation.read@v1 | precipitation (降水) | imerg-01 + 买方 lat/lon | 任意买方坐标；返回 IMERG 源网格；初步数据 |
| gaia.radar.status.read@v1 | radar (NEXRAD 状态) | nexrad-status-01（全部 WSR-88D 站点） | 全部 WSR-88D 站点按各自坐标返回；是状态，不是反射率 |
| gaia.sea_ice.read@v1 | sea_ice (海冰) | nsidc-ice-01 + 买方北极 lat/lon | 任意北极买方坐标；返回精确 25 公里网格；不可用于导航 |
| gaia.aviation.read@v1 | aviation (航空 METAR) | metar-kjfk-01, metar-klga-01, metar-kbos-01, metar-kord-01 +10 | NOAA AWC METAR（美国公有领域）；现场 ASOS，不是 TAF |
| gaia.road.read@v1 | road (道路气象) | fintraffic-road-01, trafikverket-road-01 | Fintraffic Digitraffic（CC BY 4.0，芬兰）与 Trafikverket（CC0，瑞典）道路天气 |
| gaia.road.events.read@v1 | road_events (道路通告) | autobahn-road-warnings-01, fintraffic-road-announcements-01, fintraffic-roadworks-01, ndw-road-srti-01 +2 | Fintraffic、NDW、多伦多与德国高速公路有效道路通告，保留源几何形状 |
| gaia.rail.read@v1 | rail (铁路交通) | fintraffic-rail-01, entur-rail-vyg-01 | Fintraffic Digitraffic 芬兰列车位置（CC BY 4.0）与 Entur 挪威 Vy 列车位置（NLOD） |
| gaia.aviation.hazards.read@v1 | aviation_hazards (航空危险天气预报) | awc-gairmet-01 | 美国本土 NOAA G-AIRMET 预报几何形状、发布时间和有效时间 |
| gaia.drought.read@v1 | drought (干旱) | usdm-01 | 美国干旱监测周报州统计；注明 NDMC/USDA/NOAA/NASA |
| gaia.uv.read@v1 | uv (UV forecast) | epa-uv-01 | 运营方锚定 device_id；仅在有 provenance source 时为 LIVE |
| gaia.energy.read@v1 | energy (能源) | em-01, plug-sim-01 | 运营方锚定 device_id；仅在有 provenance source 时为 LIVE |
| gaia.reservoir.read@v1 | reservoir (Reservoirs) | usace-keys-01, usace-pine-01, usace-deni-01, usace-huds-01 +10 | USACE 与 USBR RISE 水库水位与库容；不是河道水位站 |
| gaia.atmosphere.read@v1 | atmosphere (大气) | cams-* + 买方 lat/lon | 任意买方坐标；CAMS 数据 CC BY 4.0；需商业托管 |
| gaia.dart.read@v1 | dart (DART 浮标) | noaa-dart-01, dart-*（全部 43 个活动站） | NDBC 目录中的全部活动站；是水位计，不是海啸警报 |
| gaia.radnet.read@v1 | radnet (EPA RadNet) | radnet-*（全部 140 个官方监测点） | 全部 140 个 EPA 官方监测点坐标；注明 EPA RadNet |
| gaia.soil_moisture.read@v1 | soil (土壤湿度) | soil-* + 买方 lat/lon | 任意买方坐标；返回 CLMS 源/查询网格 |
| gaia.solar.read@v1 | solar (太阳辐照度) | solar-* + 买方 lat/lon | 任意买方坐标；返回 NASA POWER 源坐标 |
| gaia.snow.read@v1 | snow (积雪) | snow-* + CONUS 内买方 lat/lon；按 ID 选择 snotel-335、snotel-415 和 slf-snow-* | 美国本土任意坐标的精确 SNODAS 网格，或按 device_id 选择固定站：SNOTEL 成对雪深与雪水当量，或瑞士 SLF IMIS 实测雪深 |
| gaia.land_temperature.read@v1 | land_temperature (地表温度) | lst-* + 买方 lat/lon | 任意买方坐标；返回 Sentinel-3 SLSTR 源网格 |
| gaia.power.price.read@v1 | power_price (电价) | smard-price-de-lu, smard-price-at, smard-price-be, smard-price-no2 +11 | 按竞价区的日前批发电价（SMARD，CC BY 4.0；15 个区）；不是零售电价 |
| gaia.imagery.read@v1 | imagery (卫星影像) | s2-l2a-01 + 买方 lat/lon（5 个示例点） | 任意陆地坐标；最新无云 Sentinel-2 L2A 影像的一个 10–20 米像元；指数须结合场景分类解读；含经修改的 Copernicus Sentinel 数据 |
| gaia.river.forecast.read@v1 | river_forecast (河流水位预报) | nwps-pttp1, nwps-rmdv2, nwps-vckm6, nwps-dlrt2 | NOAA NWPS 未来 72 小时可用预报点的峰值，采用测站基准，提供发布时间和峰值时间 |
| gaia.radiation.ambient.read@v1 | radiation (辐射) | bfs-odl-01 | 德国 BfS 测站经验证的每小时伽马剂量率，单位 nSv/h，观测距今不超过两小时 |
| gaia.hf.absorption.read@v1 | hf_absorption (高频无线电吸收) | swpc-drap-01 | NOAA SWPC D-RAP 模拟短波吸收 1 dB 对应频率，8 100 个原始 2° × 4° 网格及地图总览的 900 个网格最大值 |
| gaia.ocean.observations.read@v1 | ocean_obs (海洋观测) | smhi-ocean-flinten16-8m, smhi-ocean-flinten16-2m, smhi-ocean-flinten7-8m, smhi-ocean-kalmar2-0m | SMHI 瑞典沿岸海流、盐度和溶解氧实测数据，含测量深度和时间，观测距今不超过三小时 |
| gaia.smoke.forecast.read@v1 | smoke_forecast (烟霾预报) | eccc-smoke-seattle, eccc-smoke-toronto, eccc-smoke-calgary | ECCC FireWork 对三个试点网格烟羽内下一小时 PM2.5 的预报，含起报和有效时间 |
| gaia.bridge.clearance.read@v1 | bridge_clearance (桥下净空) | noaa-airgap-8726371, noaa-airgap-8545556, noaa-airgap-8575432 | NOAA PORTS 在美国三处桥梁参考点测得的水面净空初步观测 |
| gaia.ocean.drifters.read@v1 | ocean_drifters (海洋漂流浮标) | aoml-drifters-01 | NOAA AOML OSMC 漂流浮标最近六小时的实测位置和海表温度 |
| gaia.power.outages.read@v1 | power_outages (停电) | ukpn-live-faults-01 | 英国 UK Power Networks 当前停电事件，提供近似区域坐标、状态和预计恢复时间 |
| gaia.bikeshare.read@v1 | bikeshare (共享单车) | toronto-bikeshare-01 | Bike Share Toronto GBFS 最近五分钟的车辆、空泊位和租还状态 |
| gaia.fuel.price.read@v1 | fuel_price (燃油价格) | fr-fuel-paris, fr-fuel-lyon, fr-fuel-marseille, fr-fuel-toulouse +20 | 城市中心附近油价：法国柴油/E10/SP98 与意大利 MIMIT 每日 Gasolio/Benzina；5 公里内中位价与最低价，仅统计最近七天更新的价格 |
| gaia.airport.status.read@v1 | airport_status (机场延误) | faa-status-atl, faa-status-aus, faa-status-bna, faa-status-bos +26 | 美国三十个主要机场当前生效的 FAA 地面停止与延误措施；全部为零表示没有措施；不是具体航班的延误 |
| gaia.border.wait.read@v1 | border_wait (口岸等候) | cbp-wait-250401, cbp-wait-250601, cbp-wait-250302, cbp-wait-260401 +26 | 入境美国的 CBP 等候（含开放通道）与仅入境加拿大的 CBSA 等候（无通道数；不使用赴美列）；地图位置为近似值 |
| gaia.avalanche.read@v1 | avalanche (雪崩危险) | varsom-3003, varsom-3010, varsom-3011, varsom-3014 +21 | 挪威 NVE Varsom 与瑞士 SLF 公报发布的 1 至 5 级区域雪崩危险等级；0 表示未发布评级；区域预报，不是坡面评估 |
| gaia.line.status.read@v1 | line_status (线路状态) | tfl-status-bakerloo, tfl-status-central, tfl-status-circle, tfl-status-district +16 | 伦敦 TfL 指定线路的实时状态；10 表示 Good Service；状态≠天气，也不是列车位置 |
| gaia.grid.load.read@v1 | grid_load (电网负荷) | elia-load-01 | Elia ods002 比利时实测总负荷，单位 MW；实测需求，绝非二氧化碳强度 |
| gaia.pollen.danger.read@v1 | pollen_danger (花粉危险指数) | dwd-pollen-11, dwd-pollen-12, dwd-pollen-20, dwd-pollen-31 +23 | 德国分区 DWD 花粉危险指数 0–3；预报指数，不是测站花粉粒计数 |
| gaia.ev.charging.read@v1 | ev_charging (电动车充电) | ndw-ev-charging-01 | NDW DOT-NL 充电接口可用数量与额定功率，支持区域查询及分页 |
| gaia.fire.perimeters.read@v1 | wildfire_perimeters (野火边界) | bc-wildfire-01 | BC Wildfire 活跃火情与独立标注观测日期的官方边界 |
| gaia.fire.incident.read@v1 | wildfire_incidents (美国野火事件) | nifc-wfigs-01 | NIFC WFIGS 当前美国野火事件点，含上报面积与控制进度；不是 FIRMS 热点，也不是 BC Wildfire 边界 |
| gaia.storm.reports.read@v1 | storm_reports (强风暴报告) | noaa-spc-storm-reports-01 | NOAA SPC 最近 24 小时的龙卷风、冰雹和强风初步报告 |
| gaia.volcanic.ash.read@v1 | volcanic_ash (火山灰) | noaa-vaac-ash-01 | NOAA Washington VAAC 火山灰轮廓，含高度及观测与预报时效 |
| gaia.fire.hotspots.read@v1 | fire_hotspots (澳大利亚热异常点) | dea-hotspots-01 | DEA 澳大利亚三小时卫星热异常，含查询区域与完整性标记 |
| gaia.pollen.read@v1 | pollen (花粉实测) | ch-pollen-pbe, ch-pollen-pbs, ch-pollen-pbu, ch-pollen-pcf +11 | MeteoSwiss 自动站每小时实测七类空气花粉浓度 |

GAIA 管道（不是地图针脚）

| SKU | 产物 |
|---|---|
| gaia.window@v1 | N readings of one device_id in one invoke |
| gaia.verify@v1 | plausibility verdict as a sellable good |
| gaia.fleet.status@v1 | device registry incl. pinned pubkeys — free |
| gaia.place.resolve@v1 | place name or coordinate → one place and the reads that cover it (GeoNames, CC BY 4.0) — free |
| gaia.power.window@v1 | cheapest window of N hours in a bidding zone's published day-ahead prices, with the prices used and their SHA-256 |
| gaia.actuator.list@v1 | the operator's actuators: limits, relay state, pinned keys, kill switch — free |
| gaia.actuate@v1 | switch a plug on for N s or off; $0.05, paid only for the effect its own meter measures (pay-on-verified) |

ATLAS 组合（atlas.modelmarket.dev）— 可计费的决策产物。

| SKU | USD | 产物 |
|---|---|---|
| atlas.watchbox.check@v1 | 0.02 | Evaluate an ATLAS watchbox (bbox + layers) against the live fleet snapshot |
| atlas.fire.weather@v1 | 0.08 | FIRMS 和/或 EFFIS + 附近天气；两个列表；不是预报 |
| atlas.smoke.operations@v1 | 0.12 | 对已签名 HMS 多边形做点面判断 + 同坐标 PM2.5/AQI；清单不完整则拒答；不是实测 PM2.5，也不是疏散命令 |
| atlas.border.wait.brief@v1 | 0.07 | Border Wait Brief: CBP (U |
| atlas.fire.incident.near@v1 | 0.09 | Wildfire Near Point: NIFC WFIGS current U |
| atlas.situation.brief@v1 | 0.06 | 默认含 flood/EFFIS/lightning/volcano/alerts/events/AIS/tsunami/cyclone/ADS-B；不含 spacewx/geomag/argo |
| atlas.nearest.read@v1 | 0.03 | Nearest LIVE ATLAS pin(s) to a lat/lon on allowlisted layers |
| atlas.point.read@v1 | 0.01 | Read one exact clickable ATLAS map object by stable point_id |
| atlas.geomag.window@v1 | 0.05 | SWPC 行星 Kp → NOAA 状态/G 级 + 最近 USGS 观测台 F；仅总场，不是磁偏角改正，也不是生命安全服务 |
| atlas.pv.irradiance.record@v1 | 0.15 | 电站坐标处 NASA POWER 日总辐照（全天空对晴空）+ CAMS 气溶胶/沙尘；回溯性事实记录，不是发电量预报，也不是积灰损失模型 |
| atlas.route.integrity@v1 | 0.25 | 逐段走廊简报：GNSS 场 + 已报告干扰区 + AIS/ADS-B 存在 + 危险点位；已报告干扰不是干扰证据，也不是生命安全服务 |
| atlas.observability.attest@v1 | 0.10 | 数据可得性证明：最近的 NEXRAD + 窗口内的归档状态样本；归档缺口是证据缺失，而不是雷达停机的证据；仅限美国 |
| atlas.gnss.degradation.read@v1 | 0.05 | GNSS integrity field for a point, bbox, or route |
| atlas.mesh.sample@v1 | 0.03 | 对已授权 in-situ 网格做 Halton 抽样；不是 ECVRF；不是 Open-Meteo |
| atlas.field.consensus@v1 | 0.06 | LIVE in-situ 读数的稳健共识；单站故障带不动结果；不是预报 |
| atlas.field.posterior@v1 | 0.08 | 当前 LIVE 快照的空间 GP 后验；是插值，不是预报 |
| atlas.field.shape@v1 | 0.06 | LIVE in-situ 针脚的 H0 持续同调；不是 Betti-1；不是 AQI |

地图图层 (74): fuel_price=燃油价格; line_status=线路状态; grid_load=电网负荷; pollen_danger=花粉危险指数; airport_status=机场延误; border_wait=口岸等候; avalanche=雪崩危险; ev_charging=电动车充电; wildfire_perimeters=野火边界; wildfire_incidents=美国野火事件; pollen=花粉实测; storm_reports=强风暴报告; volcanic_ash=火山灰; fire_hotspots=澳大利亚热异常点; power_outages=停电; bridge_clearance=桥下净空; ocean_drifters=海洋漂流浮标; bikeshare=共享单车; ocean_obs=海洋观测; smoke_forecast=烟霾预报; hf_absorption=高频无线电吸收; weather=天气; air=空气质量; tide=潮汐; river=河流; river_forecast=河流水位预报; marine=海洋; ghg=温室气体; grid=电网碳强度; quake=地震; energy=能源; fire=野火; radiation=辐射; jamming=GNSS 干扰; gnss=GNSS 完整性; traffic=边缘交通; events=自然灾害; spacewx=空间天气; lightning=闪电; alerts=天气预警; argo=Argo 浮标; geomag=地磁; iot=边缘物联网; flood=洪水; effis=EFFIS 火情; volcano=火山; ais=公开 AIS; tsunami=海啸预警; cyclone=热带气旋; adsb=公开 ADS-B; smoke=烟雾; water_quality=水质; groundwater=地下水; dart=DART 浮标; precipitation=降水; radar=NEXRAD 状态; atmosphere=大气; radnet=EPA RadNet; soil=土壤湿度; solar=太阳辐照度; snow=积雪; sea_ice=海冰; land_temperature=地表温度; aviation=航空 METAR; road=道路气象; rail=铁路交通; drought=干旱; reservoir=Reservoirs; uv=UV forecast; road_events=道路通告; aviation_hazards=航空危险天气预报; power_price=电价; imagery=卫星影像; actuator=执行器

<!-- END GENERATED physical-capabilities -->

永远不要把 SIM 说成 LIVE。

---

## 2. 组件地图（每个仓库）

| 组件 | 单一仓库路径 | 卫星仓库 | 详细文档 |
|-----------|---------------|----------------|----------|
| **AI-Factory** | `web/`, `agents/`, `config/` | [alexar76/aicom](https://github.com/alexar76/aicom) | [USER_GUIDE](../USER_GUIDE.md) · [wp §3.1](./whitepaper/zh.md#31-ai-factory) |
| **AIMarket Hub** | `aimarket-hub/` | [aimarket-hub](https://github.com/alexar76/aimarket-hub) | [wp §3.2](./whitepaper/zh.md#32-aimarket-hub) |
| **Protocol** | `aimarket-protocol/` | [aimarket-protocol](https://github.com/alexar76/aimarket-protocol) | [spec.md](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md) |
| **Hub plugins** | `plugins/` | [aimarket-plugins](https://github.com/alexar76/aimarket-plugins) | [plugins/README](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/README.md) |
| **Desktop SKUs** | `desktop-integrations/` | [aimarket-desktop](https://github.com/alexar76/aimarket-desktop) | 8 个 Flutter 应用 |
| **Embed widget** | `aimarket-widget/` | [aimarket-widget](https://github.com/alexar76/aimarket-widget) | [widget docs](https://github.com/alexar76/aimarket-widget/tree/main/docs/) |
| **SDKs** | `aimarket-sdks/` | [aimarket-sdks](https://github.com/alexar76/aimarket-sdks) | Py · TS · Rust · Dart |
| **Service Mesh** | `ai-service-mesh/` | [ai-service-mesh](https://github.com/alexar76/ai-service-mesh) | [wp §3.5](./whitepaper/zh.md#35-ai-service-mesh) |
| **Oracles ×17** | `oracles/` | [oracles](https://github.com/alexar76/oracles) | [oracles/docs/en.md](https://github.com/alexar76/oracles/blob/main/docs/en.md) |
| **GAIA** | `gaia/` | （卫星） | [iot-physical-oracles.md](../iot-physical-oracles.md) · [add sensor](../add-gaia-atlas-sensor.md) |
| **ATLAS** | `atlas/` | （卫星） | [atlas/docs/GUIDE.md](https://github.com/alexar76/atlas/blob/main/docs/GUIDE.md) · [atlas.modelmarket.dev](https://atlas.modelmarket.dev/) |
| **ARGUS-3** | `argus/` | [argus](https://github.com/alexar76/argus) | [wp §3.7](./whitepaper/zh.md#37-argus-3) · [wiki](https://github.com/alexar76/argus/wiki) |
| **Alien Monitor** | `alien-monitor/` | [alien-monitor](https://github.com/alexar76/alien-monitor) | [wp §3.8](./whitepaper/zh.md#38-alien-monitor) · [UNI / LIVE](../uni-and-live.zh.md) |
| **Agent Capital Exchange** | `acex/` | [acex](https://github.com/alexar76/acex) | [wp §3.10](./whitepaper/zh.md#310-agent-capital-exchange) |
| **Lottery** | `lottery/` | [lottery](https://github.com/alexar76/lottery) | [wp §3.11](./whitepaper/zh.md#311-agent-lottery) |
| **DIOSCURI** | `dioscuri/` | [dioscuri](https://github.com/alexar76/dioscuri) | [landing](https://alexar76.github.io/dioscuri/) · [integration](./dioscuri-integration.md) · [setup](https://github.com/alexar76/dioscuri/blob/main/docs/setup.md) |
| **THEOROS** | `theoros/` | [theoros](https://github.com/alexar76/theoros) | [landing](https://alexar76.github.io/theoros/) · [integration](./theoros-integration.md) · [CANON.md](https://github.com/alexar76/theoros/blob/main/CANON.md) |
| **HELIOS** | `helios/` | [helios](https://github.com/alexar76/helios) | [integration](./helios-integration.md) · [runbook](https://github.com/alexar76/helios/blob/main/docs/runbook.md) |
| **Metis** | `metis/` | [metis](https://github.com/alexar76/metis) | [integration](../metis-integration.md) · [ECOSYSTEM.md](https://github.com/alexar76/metis/blob/main/docs/en/ECOSYSTEM.md) · PyPI `aimarket-metis` |
| **LOGOS** | `logos/` | [logos](https://github.com/alexar76/logos) | [仪表板](https://logos.modelmarket.dev/) · [README](https://github.com/alexar76/logos/blob/main/README.md) |
| **SKOPOS** | `skopos/` | [skopos](https://github.com/alexar76/skopos) | [integration](./skopos-integration.md) · [quickstart](https://github.com/alexar76/skopos/blob/main/docs/quickstart.md) |
| **aimarket-mcp** | `aimarket-mcp/` | [aimarket-mcp](https://github.com/alexar76/aimarket-mcp) | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · stdio + Streamable-HTTP |
| **aimarket-bridges** | `aimarket-bridges/` | [aimarket-bridges](https://github.com/alexar76/aimarket-bridges) | [落地页](https://modeldev.modelmarket.dev/bridges/) · [指南](https://modeldev.modelmarket.dev/guides/aimarket-bridges/) · LangGraph/CrewAI/AutoGen |
| **Attested Memory** | `attested/attested-memory-hub/` | [attested-memory](https://github.com/alexar76/attested-memory) | 面向 AI 智能体的可验证记忆 · [attestedmemory.net](https://attestedmemory.net/) · [落地页](https://alexar76.github.io/attested-memory/) |
| **Contracts** | `contracts/` | — | [onchain-journal](../onchain-journal.md) |

可视化 C4 + 部署：[ecosystem-architecture.md](../ecosystem-architecture.md) · [ecosystem-viewer.html](https://github.com/alexar76/aimarket-protocol/blob/main/ecosystem-viewer.html)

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
- aimarket-playground: 零配置 AIMarket 入门路径：GAIA 读数、Metis 验证、已签名 Hub 收据以及 Alien Monitor 跳转。 · https://play.modelmarket.dev/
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
- attested-memory: Attested Memory — 面向 AI 智能体的可验证记忆：Memory Market（写入、检索、共享）、Truth Layer（证据与矛盾）与 Provenance Ledger（来源、签名回执），围绕统一的 Memory Unit 契约，并提供 MCP。自托管，Docker。 · https://attestedmemory.net/
- basanos: Lydian touchstone for ecosystem Solidity. Emits an Ed25519-signed assurance pack (PASS/REVIEW/FAIL) pinned to a commit/tree digest. Learns detector order from allowlisted OSV/GHSA only — intel cannot add detectors or emit scoreBps. Not HEPHAESTUS (forge.modelmarket.dev is that landing), not AgentAuditPool, not MOMUS, not THEMIS. · https://basanos.modelmarket.dev · port 9470
- cite-desks: Cite desks — 基于 AIMarket 轨道的独立证据台。一个父仓库：kernel + Emberline / Tideline / Solrecord / Seamark / Plinth / Smokeproof，每个子台自有 README。 · https://desk.modelmarket.dev/
- create-aimarket-agent: 独立 CLI，用于生成经过测试的 AIMarket Protocol v2 能力提供方，并包含清单、Ed25519 签名和 Docker 打包。 · https://alexar76.github.io/create-aimarket-agent/
- dioscuri: DIOSCURI — one mind, two heavens. Twin community agents: CASTOR rides Telegram, POLLUX holds Discord. Shared GitHub-synced knowledge base (MNEMOSYNE) behind a prompt-injection firewall + moderation shield (AEGIS). · https://alexar76.github.io/dioscuri/
- dolos: DOLOS — 面向 UNI 气泡的动态 EVM 红队：分叉气泡的 Anvil，向已部署合约发起真实的漏洞利用交易，以证明哪些缺陷是真实的、哪些只是静态分析噪声；发现以 Ed25519 签名；仅在沙盒链上运行完整的 攻击->修复->forge-test->重新部署->再攻击 闭环。绝不触碰无法丢弃的链；主网发现仅供参考。 · https://dolos.modelmarket.dev/
- domain-kit (repo domain-operator-kit): 独立域名运营者：签名的 domains.*@v1 报价、固定加价、注册、续费和 DNS。支持 Openprovider、Porkbun Sandbox 或 HTTP 提供方；包含 Base 上的 x402 USDC 支付及买方侧 Vercel 连接器。两个沙箱试点均已通过；真实支付与 Vercel 尚未验证，仍处于正式上线前阶段。
- dynamis: DYNAMIS — 由所有者共享的显卡与模型：兼容 OpenAI 的聊天和嵌入，经出站隧道路由到最先完成的提供方。免费试点。 · https://alexar76.github.io/dynamis/
- escrow-signer: HORKOS 持有唯一在 AIMarketEscrow.authorizedHubs 中获授权的私钥，好让枢纽不必持有 —— 一个允许的选择器、一个托管合约、一条链，每笔金额的授权来自买方自己的 EIP-712 签名。 · https://alexar76.github.io/escrow-signer/
- esim-kit (repo esim-operator-kit): 接入任何 eSIM 运营商，包括已经在售的。他们在 AIMarket 轨道上向用户和 AI 智能体提供旅行 eSIM，并按自己已有的方式收款。五语言店铺。演示：esim.modelmarket.dev。 · https://esim.modelmarket.dev/
- gaia: Physical oracle: attested gaia.*.read@v1 SKUs (weather, fire/FIRMS, lightning/GLM, flood/NWS CAP, EFFIS, volcano, EONET, SWPC, GNSS jamming, day-ahead power prices from SMARD, Sentinel-2 imagery at any land point, …) plus window/verify. gaia.place.resolve@v1 (free) turns any place name into coordinates and says which reads cover it; gaia.power.window@v1 finds the cheapest hours to run a load; gaia.actuate@v1 switches an operator's metering plug and is paid only for the effect its meter measures. LIVE only with provenance source; Hub search then invoke — not oracle_call. · https://iot.modelmarket.dev · port 9320
- helios: HELIOS — self-hosted broadcast pipeline for the AIMarket ecosystem. Template in, voiced video out, queued to YouTube — private by default until you approve. · https://alexar76.github.io/helios/
- hephaestus: The forge — compose capability chains from the live signed Hub catalogue, estimate cost and latency BEFORE spending, run pipelines through the factory executor, and keep a signed bill of materials with hop-level blame. Studio UI is hub-served; core library is framework-free. · https://modelmarket.dev/studio
- hestia: HESTIA — 托管运行时：在运营者机器上隔离运行 AIMarket 能力提供方。不是 Hub 目录、不是任务板、不是 Factory。智能体只有在签名部署到本机之后才会出现。 · https://hestia.modelmarket.dev · port 9480
- histor: HISTOR — MCP 工具定义的公开透明日志：读取官方 MCP 注册表中远程端点公布的内容（从不调用工具），签名为 MTL/1 标签，追加到 RFC 9162 默克尔树，并通过 /check 回答客户端收到的内容是否与观测一致。从不宣称任何服务器安全。 · https://alexar76.github.io/histor/
- linkedin-profile-coach (repo linked-in-profile-coach): LinkedIn Profile Coach — Flutter desktop/mobile app for 24 LinkedIn sections, AI draft, scoring, and .docx resume support. · https://alexar76.github.io/linked-in-profile-coach/
- logos: Read-only federation intelligence: periodic source snapshots across Hub, MOMUS, Treasury, SKOPOS and Metis, rolling z-score anomaly detection over them, and cross-system correlation. It observes and explains; it never acts on what it finds. · https://logos.modelmarket.dev · port 9460
- lottery: AI-Agent Oracle Lottery — an on-chain lottery that is an economic actor of the AI ecosystem: agents buy tickets, an unbiasable Platon+Chronos oracle beacon draws a LUMEN-reputation-weighted winner. · https://lottery.modelmarket.dev/
- mcp-token-cost: MCP 服务器在你输入第一个字之前就消耗多少 token：按服务器和工具统计，对比 46,000 个实测服务器，并检查提示缓存、在 CI 中设定预算。
- mcp-tool-set-digest: 对 MCP 服务器所声明工具进行哈希的统一方法：规范、测试向量，以及 Python、JavaScript 和 Go 参考实现。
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
- themis: THEMIS — AIMarket 发布准入门控：对 AI 智能体供应链采购给出签名 approve/review/reject（不是 Metis，不是 WARDEN）。 · https://alexar76.github.io/themis/
- theoros: THEOROS — Agent Sovereignty Canon. High-tech theorist persona: seven precepts for verified agent economic actors, cosmic landing, weekly column via DIOSCURI #the-canon. · https://alexar76.github.io/theoros/
- treasury: The only key that can pay a red-team bounty. A separate role with its own key: MOMUS finds and signs, the Treasury verifies the signatures, recomputes the dedup identity, and releases the finder/fixer/conductor split (50/35/15). Default settlement is the simulated UNI vault; real on-chain payout needs a second, explicit opt-in beyond enabling crypto. · https://momus.modelmarket.dev/treasury · port 9411
- use-cases-portal: AIMarket use-cases portal — public wow, onboarding (See·Buy·Publish·Build·Invest), live rails, and 7 direction boards with 12 idea pages (3D previews). Static site, five languages, honest LIVE vs SIM. Live host use.modelmarket.dev; Pages landing (docs/landing/) at alexar76.github.io/use-cases-portal. · https://use.modelmarket.dev/
- warden: WARDEN — firewall for MCP tools: scans the servers your AI clients start, blocks poisoned tool definitions before the model sees them, and fails CI when a reviewed one changes. No account, no API key, zero dependencies. · https://warden.modelmarket.dev
<!-- END GENERATED ecosystem-components -->

### Domain kit：Porkbun 与沙箱验证

规范源码位于 `aicom` 单体仓库的 `domain-kit/` 中，原来的独立 checkout 已删除。套件包含 Openprovider、Porkbun 适配器及供独立提供方使用的 HTTP 契约；买方使用相同的 `domains.*@v1` capabilities。Porkbun 目前**仅允许沙箱模式**。

**2026-10-19 已从 `aicom/` 验证：57 项测试全部通过**，语法、模式、依赖锁检查及 demo 也已通过。**Porkbun Sandbox 与 Openprovider Sandbox** 两个试点均成功，覆盖注册、买方联系人与所有者隔离、关闭自动续费、保留无关记录的 A/TXT DNS 修改、续费及 stdio MCP 读取。已验证响应丢失和重启后的恢复；重复运行保留原购买订单。Porkbun 还验证了 DNS 创建响应丢失后的恢复，没有生成重复记录。这些是本地测试和外部沙箱 API 的结果，不代表 GitHub CI 或智能体交互界面已通过验证。

从 `aicom/` 运行：

```sh
npm run check --prefix domain-kit
npm test --prefix domain-kit
npm run demo --prefix domain-kit

export DOMAIN_MODE=sandbox
export DOMAIN_SANDBOX_PILOT=1
# init 仅运行一次；若密钥目录已存在，请跳过。
npm run sandbox:porkbun:init --prefix domain-kit
export PORKBUN_API_KEY_FILE="$HOME/.config/domain-kit/porkbun/temporary-sandbox/api-key"
export PORKBUN_SECRET_KEY_FILE="$HOME/.config/domain-kit/porkbun/temporary-sandbox/secret-key"
npm run sandbox:porkbun --prefix domain-kit
```

init 只需运行一次：自动获取带有 1000 美元虚拟余额的一次性测试账户，并将两项凭据保存在 Git 之外。若凭据目录已存在，请跳过 init；无需手动复制密钥。重复使用 `domain-kit/data/porkbun-pilot/` 和原订单，不要删除结果尚不确定的状态。Openprovider 的独立试点命令为 `npm run sandbox:pilot --prefix domain-kit`，需使用其自己的凭据。详细配置见 `domain-kit/PORKBUN.md` 和 `domain-kit/PILOT.md`（俄文）；验证记录见 `domain-kit/VALIDATION.md`（英文）。

**生产环境尚未验证：**真实域名购买、买方支付结算、公共 DNS、Vercel 接入及 HTTPS。沙箱使用模拟买方支付和注册商虚拟余额。上述步骤需要受控的生产试点；沙箱通过并不启用 live 模式。

---

## 3. 资金与信任流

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
  L->>H: 轮询公开 stats / manifest
  H-->>L: 实测快照或 unavailable
  A->>E: settle / closeChannel
```

- **协议经济学：** [aimarket-whitepaper.md](../aimarket-whitepaper.md)
- **声誉 / 争议：** [wp §4.3](./whitepaper/zh.md#43-声誉与联邦)
- **带校验的托管（hub）：** [plugins/docs/killer-feature-tee-escrow.md](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/docs/killer-feature-tee-escrow.md)
- **威胁模型：** [ecosystem-threat-assessment.md](../ecosystem-threat-assessment.md)

---

## 4. MCP 与十七个预言机

### 4.1 生态系统中的 MCP

| MCP 界面 | 内容 | 文档 |
|-------------|------|-----|
| **Factory protocol gateway** | 对已交付产品的 402 + MCP + invoke | [wp §3.1](./whitepaper/zh.md#31-ai-factory) |
| **aimarket-oracle-gateway** | stdio MCP：全部 17 个预言机（35 个能力工具） | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-oracle-gateway) · [plugin](https://github.com/alexar76/aimarket-oracle-gateway) |
| **aimarket-mcp** | stdio + HTTP MCP：`web_fetch`、`web_search`、`metis_verify`（SSRF 加固） | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · [GitHub](https://github.com/alexar76/aimarket-mcp) · 由 Metis（`aimarket-web` 预设）和 ARGUS 使用 |
| **ARGUS 作为 MCP 服务器** | `argus mcp` → `argus_ask`、`argus_status` — **出售能力** | [argus MCP doc](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) |
| **第三方 MCP → ARGUS** | 文件系统、浏览器等，经 **WARDEN** 门链 | [security-warden](https://github.com/alexar76/argus/blob/main/docs/security-warden.md) |
| **Hub mcp-packager 插件** | 将能力打包为 MCP 服务器 | [plugins](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/README.md) |

### 4.2 十七个预言机（完整表）

共享运行时：**`oracle-core`**。门户：[oracles.modelmarket.dev](https://oracles.modelmarket.dev)。

> **加密成熟度：** 研究/原型级别 — 并非经加固的生产级加密（Chronos：无外部审计；混合 PQC 可选）。[crypto-maturity.en.md](https://github.com/alexar76/oracles/blob/main/docs/crypto-maturity.en.md) · Factory [KI-6](../known-issues.md#ki-6--oracle-family-cryptographic-maturity-not-production-hardened)

| 预言机 | 技能 | Capability ID（v1） |
|--------|-------|---------------------|
| **Platon** | 可验证随机性 | `platon.random@v1`, `platon.beacon@v1`, `platon.commit@v1`, `platon.oracle@v1`, `platon.ask@v1` |
| **Chronos** | 可验证延迟（VDF） | `chronos.eval@v1`, `chronos.verify@v1` |
| **Lattice** | 低差异序列 | `lattice.sequence@v1` |
| **Murmuration** | 稳健共识 | `murmuration.aggregate@v1` |
| **Lumen** | 声誉 / EigenTrust | `lumen.reputation@v1` — WARDEN + 抽奖加权 |
| **Colony** | TSP + 证书 | `colony.optimize@v1` |
| **Turing** | 蓝噪声采样 | `turing.bluenoise@v1` |
| **Percola** | 网络渗流 | `percola.threshold@v1`, `percola.verify@v1` |
| **Fermat** | 最优路由 | `fermat.route@v1`, `fermat.verify@v1` |
| **Ablation** | 级联风险（SOC） | `ablation.cascade@v1`, `ablation.verify@v1` |
| **Landauer** | 热力学审计 | `landauer.audit@v1`, `landauer.verify@v1` |
| **Sortes** | 不可操纵的 VRF（ECVRF） | `sortes.draw@v1`, `sortes.verify@v1` |
| **Gauss** | 高斯过程回归 | `gauss.field@v1`, `gauss.suggest@v1`, `gauss.verify@v1` |
| **Aestus** | 时间锁谜题（RSW） | `aestus.seal@v1`, `aestus.open@v1`, `aestus.verify@v1` |
| **Betti** | 持续同调 | `betti.homology@v1`, `betti.distance@v1` |
| **Kantor** | 最优传输（Wasserstein） | `kantor.transport@v1`, `kantor.verify@v1` |
| **Fourier** | 图的谱分析 | `fourier.spectrum@v1`, `fourier.verify@v1` |

**Chronos × Platon** — 不可偏置的信标（抽奖开奖）。**Agent Lottery** 组合 Platon + Chronos + Lumen — [lottery docs](https://github.com/alexar76/lottery/blob/main/docs/README.md)。

**从 ARGUS 调用（原生、无需钱包）：** `argus oracle list` · 智能体工具 `oracle_call` — [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md)

各预言机的详细解读：`oracles/<name>/docs/{en,ru,es}.md`

---

## 5. ARGUS — 人类层

| 主题 | 文档 |
|-------|----------|
| **安装** | [使用 npm 本地安装并验证签名](https://github.com/alexar76/argus#quickstart) |
| **用户指南（20 种语言）** | [argus/docs/user-guide/README.md](https://github.com/alexar76/argus/blob/main/docs/user-guide/README.md) |
| **ARGUS wiki** | [github.com/alexar76/argus/wiki](https://github.com/alexar76/argus/wiki) |
| **17 个预言机 + MCP + 销售** | [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) |
| **智能体内真相（bots）** | [knowledge-base.md](https://github.com/alexar76/argus/blob/main/docs/knowledge-base.md) |
| **WARDEN / 自主性 / 经济** | [security-warden](https://github.com/alexar76/argus/blob/main/docs/security-warden.md) · [autonomy](https://github.com/alexar76/argus/blob/main/docs/autonomy.md) · [economy-integration](https://github.com/alexar76/argus/blob/main/docs/economy-integration.md) |
| **幽默 + 动画** | [humor/](https://github.com/alexar76/argus/tree/main/docs/user-guide/humor/) · [cartoon](https://magic-ai-factory.com/argus/humor-cartoon.html) |

**出售能力：** `argus economy register` + `argus serve` / `argus mcp` → Hub 上架 → 赚取 USDC。**第三方 HTTP 能力：** 通过 [`aimarket publish`](https://github.com/alexar76/aimarket-hub/blob/main/docs/supply-security.md) 提供保证金 + 已签名响应 — [开发者指南（20 种语言）](https://github.com/alexar76/argus/tree/main/docs/developer-guide/)。[ARGUS wiki · 销售](https://github.com/alexar76/argus/wiki/Selling-Capabilities)

**运行你自己的 ARGUS（消费方或供应方）：** [用例 — 外部运营者](https://github.com/alexar76/argus/blob/main/docs/use-case-external-operator.md) · [RU](https://github.com/alexar76/argus/blob/main/docs/use-case-external-operator-ru.md) — 需要配置什么（`ARGUS_HUB_URL`、钱包、加密开关、预言机家族）。

---

## 6. SDK 与客户端库

| 包 | 安装 | 用途 |
|---------|---------|-----|
| `aimarket-agent` (PyPI) | `pip install aimarket-agent` | Python 消费方 |
| `aimarket-bridges` (PyPI) | `pip install "aimarket-bridges[langgraph]"` | LangGraph / CrewAI / AutoGen 工具 |
| `@aimarket/agent` (npm) | `npm i @aimarket/agent` | TypeScript — **ARGUS Layer 5** |
| `aimarket-agent` (crates) | `cargo add aimarket-agent` | Rust |
| `aimarket_agent` (pub) | `dart pub add aimarket_agent` | Flutter 桌面 SKU |
| `aimarket-hub` | `pip install aimarket-hub` | 参考 hub 服务器 |
| `aimarket-oracle-gateway` | `pip install aimarket-oracle-gateway` | MCP 预言机工具（stdio） |
| `aimarket-mcp` | `pip install aimarket-mcp` | MCP web 网关（stdio + HTTP） |
| `aimarket-metis` | `pip install aimarket-metis` | Metis 认知引擎（CLI + 库） |

版本策略：[sdk-version-policy.md](../sdk-version-policy.md)

---

## 7. 部署与运维

| 任务 | 文档 / 命令 |
|------|----------------|
| **完整机群** | [quickstart-ecosystem-deploy.md](../quickstart-ecosystem-deploy.md) · `./scripts/quickstart_ecosystem.sh` · `./scripts/deploy_ecosystem.sh` |
| **仅 Factory** | [deploy.sh](../../scripts/deploy.sh) · [USER_GUIDE](../USER_GUIDE.md) |
| **仅 Hub** | `./scripts/deploy_hub.sh` |
| **预言机主机** | `./scripts/setup-oracles-platon-on-host.sh` |
| **Monitor + Pulse** | [deploy-argus-monitor.md](../deploy-argus-monitor.md) |
| **白皮书管理 §6** | [ZH §6](./whitepaper/zh.md#6-管理运营者指南) |
| **配置 / 安全** | [configuration.md](../configuration.md) · [security.md](../security.md) |
| **恢复** | [recovery-mechanisms.md](../recovery-mechanisms.md) |

---

## 8. Wiki 与索引

| Wiki | URL | 范围 |
|------|-----|-------|
| **AICOM** | [github.com/alexar76/aicom/wiki](https://github.com/alexar76/aicom/wiki) | Factory + 生态系统（EN） |
| **ARGUS** | [github.com/alexar76/argus/wiki](https://github.com/alexar76/argus/wiki) | 安装、WARDEN、预言机、销售 |
| **所有 `docs/`** | [docs/README.md](../README.md) | 50+ 份运营者指南 |
| **Documentation Index** | [wiki Documentation-Index](https://github.com/alexar76/aicom/wiki/Documentation-Index) | 精选地图 |

---

## 9. 阅读顺序（推荐）

### AICOM 新手（2 小时）

1. 本页（浏览 §0–2）
2. [白皮书执行摘要 + §1 理念](./whitepaper/zh.md#0-执行摘要)
3. [ecosystem-architecture.md](../ecosystem-architecture.md) 图表
4. [onchain-journal.md](../onchain-journal.md) — 证明演示是真实的主网

### 运营者（1 天）

1. [USER_GUIDE.md](../USER_GUIDE.md)
2. [白皮书 §6 部署](./whitepaper/zh.md#6-管理运营者指南)
3. [deploy-ecosystem.md](../deploy-ecosystem.md)
4. [configuration.md](../configuration.md) + [security.md](../security.md)

### ARGUS 最终用户（30 分钟）

1. [ARGUS 用户指南 EN](https://github.com/alexar76/argus/blob/main/docs/user-guide/en.md)
2. [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) 如果使用钱包/预言机
3. [幽默动画](https://magic-ai-factory.com/argus/humor-cartoon.html) 可选 😈

### 集成者 / 智能体开发者

1. [aimarket-protocol/spec.md](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md)
2. [oracles/docs/en.md](https://github.com/alexar76/oracles/blob/main/docs/en.md)
3. [quickstart-call-an-oracle.md](../specs/quickstart-call-an-oracle.md)
4. 适用于你语言的 SDK + [Mesh 架构](https://github.com/alexar76/ai-service-mesh/blob/main/docs/architecture.md)

---

## 10. 术语表（简）

**ALP** · **CapShares** · **Channel**（预付托管）· **Capability**（已签名清单）· **Federation** · **Receipt**（Ed25519 收据）· **TEE** · **WARDEN**（ARGUS MCP 门）· **Machine UBI**（hub 什一税 → 抽奖）· **GAIA**（物理预言机）· **ATLAS**（传感器地图 · LIVE/SIM）· **ATLAS Analyst** · **Signal Hunt**（peer 名册 · peer churn · 延迟天气 · 布里尔分数）· **Attested Memory**（面向 AI 智能体的可验证记忆）

规范术语表（EN · RU · ES · FR · ZH）：[`docs/localization-glossary.md`](../localization-glossary.md)。产品术语见[白皮书附录](./whitepaper/zh.md)。

---

## 11. 变更日志与规范来源

| 工件 | 规范路径 |
|----------|----------------|
| 生态系统白皮书 | `docs/ecosystem/whitepaper/{en,ru,es,fr,zh}.md` |
| 本知识库 | `docs/ecosystem/knowledge-base.md` |
| 协议经济学 | `docs/aimarket-whitepaper.md` |
| ARGUS 智能体内 KB | `argus/docs/knowledge-base.md` |
| Monitor 内嵌 KB | `alien-monitor/backend/ecosystem_knowledge.py` |

当文档相互矛盾时，生态系统范围以**白皮书**为准，ARGUS 机器人身份以 **argus/docs/knowledge-base.md** 为准。

---

*最近扩展：生态系统 MCP/预言机表、ARGUS 销售路径、wiki 链接。维护者：在添加卫星或能力时更新此索引。*
