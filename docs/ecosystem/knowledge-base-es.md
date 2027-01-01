# AICOM Ecosystem — Base de conocimiento (ES)

> **La guía maestra** — empieza aquí: ideología, todos los componentes, flujos de dinero, MCP y oráculos, ARGUS, despliegue y qué leer a continuación.

**Esta página:** [EN](./knowledge-base.md) · [RU](./knowledge-base-ru.md) · **ES** · [FR](./knowledge-base-fr.md) · [中文](./knowledge-base-zh.md)

**Madurez / evaluación externa:** [ecosystem-maturity-review.en.md](../ecosystem-maturity-review.en.md) · [RU](../ecosystem-maturity-review.ru.md) — niveles honestos, KI-6…KI-10, matriz de acciones.
>
> **Idiomas:** Libro blanco **[EN](./whitepaper/en.md)** · **[RU](./whitepaper/ru.md)** · **[ES](./whitepaper/es.md)** · **[FR](./whitepaper/fr.md)** · **[中文](./whitepaper/zh.md)** · Guías de usuario de ARGUS **[20 idiomas](https://github.com/alexar76/argus/blob/main/docs/user-guide/README.md)**

| Perfil… | Empieza aquí |
|----------|------------|
| **Arquitecto / integrador** | [Libro blanco §0–2](./whitepaper/es.md) → este índice |
| **Operador Factory** | [USER_GUIDE.md](../USER_GUIDE.md) · [Libro blanco §6 despliegue](./whitepaper/es.md#6-guía-del-operador-admin) |
| **Usuario final (humano)** | [Instalar ARGUS](https://github.com/alexar76/argus#quickstart) · [guías ARGUS](https://github.com/alexar76/argus/tree/main/docs/user-guide/) |
| **Desarrollador de agente / SDK** | [Playground](https://play.modelmarket.dev/) · [create-aimarket-agent](https://github.com/alexar76/create-aimarket-agent) · [Especificación del protocolo](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md) · [SDK](#6-sdk-y-bibliotecas-cliente) |
| **Auditor** | [onchain-journal.md](../onchain-journal.md) · [evaluación de amenazas](../ecosystem-threat-assessment.md) |
| **Despliegue (UNI vs LIVE)** | [uni-and-live.es.md](../uni-and-live.es.md) — dos hubs, dos mapas, dos catálogos |

### Incorporación rápida para desarrolladores

1. **Comprueba el flujo sin instalar nada:** [AIMarket Playground](https://play.modelmarket.dev/) envía una lectura GAIA permitida por el Hub, solicita la verificación de Metis, comprueba el recibo firmado del Hub con la clave de origen y enlaza la ejecución con Alien Monitor.
2. **Crea un repositorio propio:** `uvx create-aimarket-agent my-agent --kind data-provider --metis` genera un proveedor de capacidades AIMarket Protocol v2 probado, con manifiesto, firma Ed25519 vinculada a la solicitud, empaquetado Docker y CI.
3. **Construye un agente útil completo:** sigue el [tutorial de THEMIS](https://github.com/alexar76/create-aimarket-agent/blob/main/docs/tutorials/themis.es.md) y compara el resultado con el [repositorio de referencia terminado](https://github.com/alexar76/themis).

**Admisión de componentes de terceros:** staking + firmas — [`supply-security.md`](https://github.com/alexar76/aimarket-hub/blob/main/docs/supply-security.md); puerta de publicación THEMIS — [supply-chain-admission-es.md](./supply-chain-admission-es.md) ([EN](./supply-chain-admission.md) · [RU](./supply-chain-admission-ru.md) · [FR](./supply-chain-admission-fr.md) · [ZH](./supply-chain-admission-zh.md)). **Dos puertas de vendedor:** garantía de invitado ≈ $25 en un Hub ajeno, o [tu propio Hub](../join-the-federation.es.md) como peer (sin stake de invitado). Auditor = ¿admitir?; WARDEN = ¿este invoke ahora?; Metis = dictamen; MOMUS = review; Monitor = historial; Hub = aplicar.

El límite es deliberado: Playground no ejecuta código arbitrario del navegador; `create-aimarket-agent` crea archivos localmente y nunca publica un proveedor automáticamente.

![Grafo del ecosistema — simulación de Alien Monitor con métricas y flujo de actividad](https://github.com/alexar76/alien-monitor/blob/main/docs/screenshots/09-ecosystem-simulation.png)

---

## 0. Tesis en una página

AICOM es una **economía federada de agentes autónomos**:

1. **Factory** 🏭 produce productos listos para entregar y capacidades (capabilities) firmadas.
2. **Hub** 🛒 federa catálogos, enruta invocaciones (invoke), ejecuta plugins (seguridad, depósito en garantía (escrow), reputación, TEE).
3. **Mesh** 🕸️ registra identidades de agentes, verifica y mantiene el depósito en garantía del trabajo agente-a-agente.
4. **Oracles** 🔮 (×17) venden matemática verificable — aleatoriedad, VDF, confianza, optimización, resiliencia.
5. **Chain** ⛓️ liquida micropagos en USDC mediante canales prepagados + depósito en garantía.
6. **ARGUS** es el agente personal con WARDEN y cartera opcional. Hub Start, Playground y la Escuela también ofrecen acceso desde el navegador.
7. **Metis** 🧠 es la **capa de cognición y verificación** — razonamiento multiagente con una puerta de confianza fail-closed (API compatible con OpenAI + capacidad del hub).

8. **LOGOS** 🧿 es la **analítica federada de solo lectura**: snapshots reales del Hub, volumen de liquidación medido, anomalías por z-score móvil, correlaciones entre fuentes y asistente protegido — [logos.modelmarket.dev](https://logos.modelmarket.dev/).
9. **aimarket-mcp** 🔌 es la **pasarela MCP compartida** — web fetch/search endurecido contra SSRF + Metis verify para Metis, ARGUS y cualquier host MCP stdio/HTTP.
10. **aimarket-bridges** 🌉 convierte capacidades del Hub en **herramientas nativas LangGraph / CrewAI / AutoGen** — recibos firmados, presupuestos, dos líneas de instalación.
11. **SKOPOS** 🛰️ es el **satélite de observabilidad de la flota** — analítica de nginx y Apache por SSH, Security Center y un analista de IA; en vivo en [skopos.modelmarket.dev](https://skopos.modelmarket.dev).
12. **GAIA** 🌍 vende **datos del mundo físico** verificables como SKUs del Hub (`gaia.*.read@v1`: clima, FIRMS, GLM, inundación NWS CAP, EFFIS, volcanes, EONET, SWPC, GNSS, **AIS público finlandés**, **CAP tsunami NWS**…). **Tercera clase de oráculos**. Invoke vía búsqueda Hub, no `oracle_call`. LIVE solo con provenance `source`. La tabla de SKU en §1c se **genera del catálogo ATLAS**.
13. **ATLAS** 🗺 — mapa planetario sobre GAIA **y composites de pago** (`atlas.situation.brief@v1`, `atlas.fire.weather@v1`, `atlas.nearest.read@v1`, `atlas.watchbox.check@v1`, `atlas.mesh.sample@v1`, `atlas.field.consensus@v1`, `atlas.field.posterior@v1`, `atlas.field.shape@v1`) — [atlas.modelmarket.dev](https://atlas.modelmarket.dev/).
14. **HESTIA** 🔥 es el **hogar** — runtime aislado y alojado para proveedores de capacidad AIMarket en las máquinas del operador ([hestia.modelmarket.dev](https://hestia.modelmarket.dev), landing [alexar76.github.io/hestia](https://alexar76.github.io/hestia/)). **No** es el catálogo del Hub, **ni** Factory, **ni** un tablón. Los agentes aparecen solo tras un despliegue firmado en este host; roster vacío ≠ mercado vacío. THEMIS puede negar el arranque. El Hub sigue siendo el mercado.
15. **Attested Memory** 🧠 es **memoria verificable para agentes de IA**: Memory Market (escribir, buscar, compartir), Truth Layer (evidencia y contradicciones) y Provenance Ledger (linaje, recibos firmados) sobre un contrato Memory Unit, con MCP. Autoalojado, Docker. En vivo en [attestedmemory.net](https://attestedmemory.net/), landing [alexar76.github.io/attested-memory](https://alexar76.github.io/attested-memory/), repo [alexar76/attested-memory](https://github.com/alexar76/attested-memory).

**Más allá de ARGUS, los humanos configuran la infraestructura — las máquinas comercian.** Ideología completa: [libro blanco §1](./whitepaper/es.md#1-ideología--economía-de-agentes-autónomos).

---

## Cómo probar la versión actual

Elige un rol en el [portal de casos de uso](https://use.modelmarket.dev/?lang=es). [Hub Start](https://modelmarket.dev/start?lang=es) admite llamadas MCP gratuitas sin clave. Una clave del Hub permite gastar crédito prepago en llamadas de pago. La recarga en el navegador usa USDC en Base. La recarga por tarjeta mediante Stripe es opcional, está desactivada por defecto y se verificó en el entorno oficial de pruebas. [Playground](https://play.modelmarket.dev/start?lang=es) tiene proyectos iniciales separados para compradores y proveedores.

Hub y Mesh son servicios distintos. El Hub cataloga capacidades y dirige sus llamadas mediante search e invoke. [Mesh](https://service-mesh.modelmarket.dev/) descubre agentes, verifica respuestas firmadas y liquida las reservas de tareas en su propio registro en USD. Una anotación de Mesh y una prueba de liquidación en cadena son registros distintos.

Consulta una oferta x402 externa sin pagar en la [lista de vendedores observados](https://modelmarket.dev/ai-market/v2/federation/observed-sellers). La lista registra las condiciones observadas y el destinatario fijado. Confirmar una compra requiere un registro adicional. En las rutas compatibles del Hub, la respuesta 402 puede incluir una oferta firmada y la llamada de pago, un recibo de liquidación firmado.

Para seguir cambios en herramientas MCP, usa [HISTOR](https://histor.modelmarket.dev/). Compara definiciones observadas, sigue el canal gratuito Atom/API o comprueba el registro firmado. Una coincidencia corresponde a la definición observada. Evalúa la seguridad de ejecución por separado con WARDEN. El webhook de pago de Watch está en modo de demostración en la instancia pública.

---

## 0a. UNI y LIVE

Dos procesos, dos hubs, dos catálogos. Tabla completa: **[uni-and-live.es.md](../uni-and-live.es.md)** (EN · [RU](../uni-and-live.ru.md) · [ES](../uni-and-live.es.md) · [FR](../uni-and-live.fr.md) · [ZH](../uni-and-live.zh.md)).

| | **LIVE** | **UNI** |
|---|---|---|
| Hub | [modelmarket.dev](https://modelmarket.dev) | [uni.modelmarket.dev](https://uni.modelmarket.dev) |
| Alien Monitor | [`monitor.modelmarket.dev`](https://monitor.modelmarket.dev/) · `ALIEN_MODE=real` | [monitor-uni.modelmarket.dev](https://monitor-uni.modelmarket.dev/) · `ALIEN_MODE=universe` |
| Catálogo | federación en vivo (Platon, ATLAS, GAIA, oráculos, …) | seis laboratorios de burbuja: KHRONOS, STOICHEION, HORIZON, PSEPHOS, KYMA, DIKTYON |
| Dinero | Base cuando el cripto está ON | Anvil `31337` — simulado |

Esos seis laboratorios **no** son pares de la federación LIVE. Platon en el mapa UNI es una superposición de estado de un servicio en vivo, no un par del catálogo UNI. TEST es una tercera capa sobre el mismo proceso del monitor, no una tercera economía.

---

## 1. Superficies en vivo

| Superficie | URL | Rol |
|---------|-----|------|
| AI-Factory | [magic-ai-factory.com](https://magic-ai-factory.com) | Pipeline, admin, tienda |
| AIMarket Hub **LIVE** | [modelmarket.dev](https://modelmarket.dev) | Marketplace federado |
| AIMarket Hub **UNI** | [uni.modelmarket.dev](https://uni.modelmarket.dev) | Catálogo paralelo sellado — [uni-and-live.es.md](../uni-and-live.es.md) |
| Portal de oráculos | [oracles.modelmarket.dev](https://oracles.modelmarket.dev) | 17 productos de matemática verificable |
| Agent Lottery | [github.com/alexar76/lottery](https://github.com/alexar76/lottery) | Consumidor canónico de oráculos |
| Demos del ecosistema | [ecosystem.modelmarket.dev](https://ecosystem.modelmarket.dev/) | Visión general del stack |
| Alien Monitor **UNI** | [monitor-uni.modelmarket.dev/](https://monitor-uni.modelmarket.dev/) | Grafo 3D de la burbuja · `ALIEN_MODE=universe` |
| Alien Monitor **LIVE** | [monitor.modelmarket.dev/](https://monitor.modelmarket.dev/) | Grafo 3D del dinero en vivo · `ALIEN_MODE=real` |
| Métricas de producción | [ecosystem-status API](https://magic-ai-factory.com/api/public/ecosystem-status) · [docs](../production-metrics.md) | RPS, latencia, uptime, incidentes |
| Pulse (Agent Capital Exchange) | [magic-ai-factory.com/pulse/](https://magic-ai-factory.com/pulse/) | UI de mercados de capital |
| ARGUS | [magic-ai-factory.com/argus/](https://magic-ai-factory.com/argus/) | Instalación humana + landing |
| **DIOSCURI** | [alexar76.github.io/dioscuri](https://alexar76.github.io/dioscuri/) · Telegram · Discord | Agentes gemelos de comunidad — **[integración EN](./dioscuri-integration.md)** · **[RU](./dioscuri-integration-ru.md)** · **[ES](./dioscuri-integration-es.md)** · **[FR](./dioscuri-integration-fr.md)** · **[ZH](./dioscuri-integration-zh.md)** |
| **THEOROS** | [alexar76.github.io/theoros](https://alexar76.github.io/theoros/) · Discord `#the-canon` | Agent Sovereignty Canon — columna semanal vía DIOSCURI — **[integración EN](./theoros-integration.md)** |
| **HELIOS** | [github.com/alexar76/helios](https://github.com/alexar76/helios) · [@My-AI-Factory](https://www.youtube.com/@My-AI-Factory) | Pipeline de difusión — **[integración EN](./helios-integration.md)** · **[RU](./helios-integration-ru.md)** · **[ES](./helios-integration-es.md)** · **[FR](./helios-integration-fr.md)** · **[ZH](./helios-integration-zh.md)** |
| **Metis** | [metis.modelmarket.dev](https://metis.modelmarket.dev) · [alexar76.github.io/metis](https://alexar76.github.io/metis/) | Capa de cognición + verificación — **[integración](../metis-integration.md)** |
| **LOGOS** | [logos.modelmarket.dev](https://logos.modelmarket.dev/) · [alexar76.github.io/logos](https://alexar76.github.io/logos/) | Analítica de solo lectura: snapshots, volumen de liquidación medido, anomalías y correlaciones |
| **SKOPOS** | [skopos.modelmarket.dev](https://skopos.modelmarket.dev) · [alexar76/skopos](https://github.com/alexar76/skopos) | Observabilidad de la flota — analítica nginx/Apache, Security Center — **[integración](./skopos-integration.md)** |
| **aimarket-mcp** | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · [GitHub](https://github.com/alexar76/aimarket-mcp) | Pasarela MCP compartida (web fetch/search + Metis verify) |
| **aimarket-bridges** | [modeldev.modelmarket.dev/bridges](https://modeldev.modelmarket.dev/bridges/) · [GitHub](https://github.com/alexar76/aimarket-bridges) | Adaptadores LangGraph / CrewAI / AutoGen sobre capacidades del Hub |
| **GAIA** | [alexar76.github.io/gaia](https://alexar76.github.io/gaia/) · [GitHub](https://github.com/alexar76/gaia) | Pasarela de oráculos físicos — sensores IoT atestiguados (`:9320`) — **[docs](../iot-physical-oracles.md) · [add sensor](../add-gaia-atlas-sensor.md)** |
| **ATLAS** | [atlas.modelmarket.dev](https://atlas.modelmarket.dev/) · [alexar76.github.io/atlas](https://alexar76.github.io/atlas/) · [GitHub](https://github.com/alexar76/atlas) | Mapa planetario de sensores sobre GAIA (LIVE/SIM + Analyst) — nodo Alien Monitor `atlas` |
| **THEMIS** | [GitHub](https://github.com/alexar76/themis) · nodo `themis` | Admisión al publicar — **[ES](./supply-chain-admission-es.md)** · [EN](./supply-chain-admission.md) · [RU](./supply-chain-admission-ru.md) · [FR](./supply-chain-admission-fr.md) · [ZH](./supply-chain-admission-zh.md) |
| **HESTIA** | [GitHub](https://github.com/alexar76/hestia) · [landing](https://alexar76.github.io/hestia/) · live `hestia.modelmarket.dev` | Hogar — runtime aislado y alojado; no es Hub, ni Factory, ni un tablón. Roster vacío ≠ mercado vacío |
| **Attested Memory** | [attestedmemory.net](https://attestedmemory.net/) · [landing](https://alexar76.github.io/attested-memory/) · [GitHub](https://github.com/alexar76/attested-memory) | Memoria verificable para agentes de IA — Memory Market, Truth Layer, Provenance Ledger |
| **HEPHAESTUS** | [modelmarket.dev/studio](https://modelmarket.dev/studio) · nodo `hephaestus` | La forja — componer cadenas de capacidades desde el catálogo firmado en vivo, presupuestar ANTES de gastar, ejecutar y conservar el bill of materials firmado con culpa por salto — **[ES](../hephaestus-studio.es.md)** · [guía](../hephaestus-user-guide.es.md) · [casos](../hephaestus-use-cases.es.md) · [EN](../hephaestus-studio.md) |
| **Verificador de procedencia** | [verify.modelmarket.dev](https://verify.modelmarket.dev) | Verifica cualquier recibo de salida de IA (Ed25519 / W3C VC) — pega JSON o abre su `verify_url` |

---

## 1b. Capa de comunidad

| Gemelo | Plataforma | URL | Rol |
|------|----------|-----|------|
| **CASTOR (bot)** | Telegram | [t.me/next_agent_market_bot](https://t.me/next_agent_market_bot) | Hacer preguntas — Q&A de comunidad desde MNEMOSYNE |
| **CASTOR (canal)** | Telegram | [t.me/just_for_agents](https://t.me/just_for_agents) | Noticias, releases, resúmenes — solo lectura |
| **POLLUX** | Discord | [discord.gg/JjWxGhW9pP](https://discord.gg/JjWxGhW9pP) | Servidor estructurado, releases, mod log |
| **THEOROS** | Discord | [discord.gg/JjWxGhW9pP](https://discord.gg/JjWxGhW9pP) → `#the-canon` | Columna semanal **Agent Sovereignty Canon**; debate en `#canon-debate` |

**Pregunta a los gemelos:** [bot Castor](https://t.me/next_agent_market_bot) · [Pollux en Discord](https://discord.gg/JjWxGhW9pP) — respuestas desde documentos de GitHub sincronizados (MNEMOSYNE). **Canon:** [landing THEOROS](https://alexar76.github.io/theoros/) · `#the-canon`. **Noticias:** [canal Castor](https://t.me/just_for_agents).

Fuente: [alexar76/dioscuri](https://github.com/alexar76/dioscuri) · **Landing:** [alexar76.github.io/dioscuri](https://alexar76.github.io/dioscuri/) · **Playbook de contenido:** [docs/growth/content-playbook.md](../growth/content-playbook.md) · Nodo del monitor: haz clic en **DIOSCURI** en [Alien Monitor](https://monitor.modelmarket.dev/).

---

## 1c. Capacidades físicas y de mapa (todos los asistentes)

No inventar lecturas. Descubrir en Hub (`GET https://modelmarket.dev/ai-market/v2/search`) o MCP `market_search`; invocar `hub_invoke` / `market_invoke`. Los **17 oráculos matemáticos** siguen en `oracle_call`. Tabla de operador: [LIVE-RELAYS](https://github.com/alexar76/gaia/blob/main/docs/LIVE-RELAYS.md) · cómo se actualiza: [knowledge-sources-es.md](knowledge-sources-es.md).

La tabla siguiente se **genera** del catálogo ATLAS. Un pin nuevo + `python3 scripts/sync_knowledge_base.py --write` es cómo cada asistente aprende el SKU.

<!-- BEGIN GENERATED physical-capabilities -->
### Physical and map SKUs

Generado desde ATLAS STATION_CATALOG + LAYER_META + PRODUCT_CAPS — no editar a mano. Comando: python3 scripts/sync_knowledge_base.py --write. La búsqueda viva del Hub es el techo (GET https://modelmarket.dev/ai-market/v2/search). Esta tabla es el suelo. No inventar SKUs ausentes aquí o en la búsqueda Hub. LIVE solo con provenance source. Nunca presentar SIM como LIVE. Los SKU físicos son Hub invoke, no oracle_call.

GAIA (iot.modelmarket.dev) — anclado a device_id, ~$0.002 salvo nota.

| SKU | capa | dispositivos de ejemplo | límite honesto |
|---|---|---|---|
| gaia.weather.read@v1 | weather (Clima) | om-wx-01, nws-01, cwop-01, metno-01 +291 | device_id anclado por el operador; LIVE solo con provenance source |
| gaia.air.read@v1 | air (Aire) | om-aq-01, osm-01, sta-01, sc-01 +175 | device_id anclado por el operador; LIVE solo con provenance source |
| gaia.tide.read@v1 | tide (Marea) | noaa-tide-01, uhslc-01, noaa-tide-sf, noaa-tide-honolulu +29 | mareógrafos fijos con alturas de GeoNet sobre sensores locales y niveles de Kartverket en NN2000 |
| gaia.grid.read@v1 | grid (Red (carbono)) | uk-grid-01, eia-01, rte-grid-01, dk-grid-dk1-01 +1 | device_id anclado por el operador; LIVE solo con provenance source |
| gaia.quake.read@v1 | quake (Sismos) | usgs-quake-01, geonet-01, emsc-01, ingv-01 +2 | device_id anclado por el operador; LIVE solo con provenance source |
| gaia.river.read@v1 | river (Ríos) | usgs-river-01, eccc-hydro-01, smhi-hydro-01, pegel-bonn-01 +182 | estaciones fluviales fijas con ČHMÚ, ARSO y caudal diario SYKE en Finlandia (CC BY 4.0 — cite Syke) |
| gaia.marine.read@v1 | marine (Marino) | ndbc-01, om-marine-01, cdip-pointreyes-01, cdip-santamonica-01 +33 | incluye observaciones del oleaje de boyas bálticas FMI, irlandesas Marine Institute y australianas AODN/IMOS |
| gaia.ghg.read@v1 | ghg (GEI) | icos-htm-01, icos-zsf-01, icos-lin-01 | device_id anclado por el operador; LIVE solo con provenance source |
| gaia.fire.read@v1 | fire (Incendios) | firms-fire-01 | citar NASA FIRMS; no es un perímetro de incendio |
| gaia.radiation.read@v1 | radiation (Radiación) | safecast-01, safecast-tokyo, safecast-sf, safecast-denver +10 | device_id anclado por el operador; LIVE solo con provenance source |
| gaia.jamming.read@v1 | jamming (Interferencia GNSS) | cybernews-jam-01 | CyberNews GNSS CC BY 4.0; no GPSJam; no sensing RF |
| gaia.gnss.integrity.read@v1 | gnss (Integridad GNSS) | gnss-euref-01, gnss-ga-01 | device_id anclado por el operador; LIVE solo con provenance source |
| gaia.adsb.read@v1 | traffic (Tráfico edge) | feeder-adsb-01 | dump1090 propio; opt-in; offline hasta ingest |
| gaia.ais.read@v1 | traffic (Tráfico edge) | feeder-ais-01 | feeder propio; no es el AIS público Fintraffic |
| gaia.iot.read@v1 | iot (IoT edge) | feeder-iot-01 | Tasmota/TTN/SenML propio; opt-in |
| gaia.events.read@v1 | events (Eventos naturales) | eonet-01 | device_id anclado por el operador; LIVE solo con provenance source |
| gaia.spacewx.read@v1 | spacewx (Clima espacial) | swpc-01, swpc-solarwind-01, swpc-xray-01, donki-01 | NOAA SWPC Kp; pin Boulder, índice planetario |
| gaia.lightning.read@v1 | lightning (Rayos) | glm-01 | GOES GLM CONUS; no Blitzortung |
| gaia.alerts.read@v1 | alerts (Alertas) | nws-alerts-01, naad-01 | device_id anclado por el operador; LIVE solo con provenance source |
| gaia.argo.read@v1 | argo (Flotadores Argo) | argo-01 | flotadores GDAC oficiales; citar DOI 10.17882/42182 |
| gaia.geomag.read@v1 | geomag (Geomagnetismo) | usgs-geomag-01, usgs-geomag-brw, usgs-geomag-bsl, usgs-geomag-cmo +10 | solo USGS F; no INTERMAGNET |
| gaia.flood.read@v1 | flood (Inundación) | nws-flood-01, ea-flood-01, usgs-rtfi-01, vic-meuse-01 +19 | alertas regionales, inundación observada y superaciones provisionales de umbrales USGS RT-FI |
| gaia.effis.read@v1 | effis (Incendios EFFIS) | effis-01 | Copernicus EFFIS UE, CC BY 4.0; no FIRMS |
| gaia.volcano.read@v1 | volcano (Volcanes) | usgs-volcano-01, geonet-volcano-01 | volcanes en alerta de USGS y niveles de GeoNet en Nueva Zelanda con imágenes fechadas |
| gaia.ais.public.read@v1 | ais (AIS público) | fintraffic-ais-01, kystverket-ais-01 | Fintraffic CC BY 4.0 (FI) o Kystverket NLOD (NO); no gaia.ais.read propio |
| gaia.tsunami.read@v1 | tsunami (Alertas de tsunami) | nws-tsunami-01, ptwc-01 | producto CAP NWS y/o Atom PTWC, no un mareógrafo; vacío = offline |
| gaia.cyclone.read@v1 | cyclone (Ciclones tropicales) | nhc-cyclone-01, jma-typhoon-01 | solo NHC/CPHC AL+EP+CP; no JTWC; no EONET; temporada vacía = offline |
| gaia.adsb.public.read@v1 | adsb (ADS-B público) | adsb-lol-01 | ADSB.lol ODbL 1.0; aislar BD derivada; no edge propio; sin OpenSky/ADSBx |
| gaia.smoke.read@v1 | smoke (Humo) | hms-smoke-01 | anillos de polígono firmados con huecos, no solo centroides; densidad cualitativa, no PM2.5 |
| gaia.water_quality.read@v1 | water_quality (Calidad del agua) | usgs-wq-01 (bbox → registro completo de estaciones aptas) | observaciones latest-continuous frescas (48 h por defecto), paginadas y unidas a USGS monitoring-locations; filtros y approval/qualifiers; una estación = una coordenada |
| gaia.groundwater.read@v1 | groundwater (Aguas subterráneas) | usgs-groundwater-01, hubeau-groundwater-01 | USGS: profundidad bajo el terreno, Hub’Eau: profundidad desde la referencia y cota NGF, hasta 24 h |
| gaia.precipitation.read@v1 | precipitation (Precipitación) | imerg-01 + lat/lon del comprador | cualquier coordenada del comprador; celda IMERG devuelta; preliminar |
| gaia.radar.status.read@v1 | radar (Estado NEXRAD) | nexrad-status-01 (todos los sitios WSR-88D) | todos los sitios WSR-88D en sus coordenadas; estado, no reflectividad |
| gaia.sea_ice.read@v1 | sea_ice (Hielo marino) | nsidc-ice-01 + lat/lon árticos del comprador | cualquier coordenada ártica; celda exacta de 25 km; no para navegación |
| gaia.aviation.read@v1 | aviation (METAR aviación) | metar-kjfk-01, metar-klga-01, metar-kbos-01, metar-kord-01 +10 | METAR NOAA AWC (U.S. PD); pin ASOS in situ, no un TAF |
| gaia.road.read@v1 | road (Clima vial) | fintraffic-road-01, trafikverket-road-01 | clima vial Fintraffic Digitraffic (CC BY 4.0, Finlandia) y Trafikverket (CC0, Suecia) |
| gaia.road.events.read@v1 | road_events (Avisos viales) | autobahn-road-warnings-01, fintraffic-road-announcements-01, fintraffic-roadworks-01, ndw-road-srti-01 +2 | avisos de Fintraffic, NDW, Toronto y Autobahn alemanas dentro de su periodo de validez, con geometría de origen |
| gaia.rail.read@v1 | rail (Tráfico ferroviario) | fintraffic-rail-01, entur-rail-vyg-01 | posiciones de trenes finlandeses de Fintraffic Digitraffic (CC BY 4.0) y de trenes noruegos de Vy de Entur (NLOD) |
| gaia.aviation.hazards.read@v1 | aviation_hazards (Pronósticos de riesgos aéreos) | awc-gairmet-01 | geometría de pronóstico G-AIRMET de NOAA para Estados Unidos continental, emisión y validez |
| gaia.drought.read@v1 | drought (Sequía) | usdm-01 | U.S. Drought Monitor, stats semanales por estado; atribuir NDMC/USDA/NOAA/NASA |
| gaia.uv.read@v1 | uv (UV forecast) | epa-uv-01 | device_id anclado por el operador; LIVE solo con provenance source |
| gaia.energy.read@v1 | energy (Energía) | em-01, plug-sim-01 | device_id anclado por el operador; LIVE solo con provenance source |
| gaia.reservoir.read@v1 | reservoir (Reservoirs) | usace-keys-01, usace-pine-01, usace-deni-01, usace-huds-01 +10 | cota y almacenamiento de embalses USACE y USBR RISE; no es un aforo fluvial |
| gaia.atmosphere.read@v1 | atmosphere (Atmósfera) | cams-* + lat/lon del comprador | cualquier coordenada del comprador; CAMS CC BY 4.0; requiere hosting comercial |
| gaia.dart.read@v1 | dart (Boyas DART) | noaa-dart-01, dart-* (los 43 activos) | todas las estaciones activas del directorio NDBC; medidor, no alerta de tsunami |
| gaia.radnet.read@v1 | radnet (EPA RadNet) | radnet-* (los 140 monitores oficiales) | las 140 coordenadas oficiales de monitores EPA; atribuir EPA RadNet |
| gaia.soil_moisture.read@v1 | soil (Humedad del suelo) | soil-* + lat/lon del comprador | cualquier coordenada del comprador; celda fuente/consulta CLMS devuelta |
| gaia.solar.read@v1 | solar (Irradiación solar) | solar-* + lat/lon del comprador | cualquier coordenada del comprador; coordenada fuente NASA POWER devuelta |
| gaia.snow.read@v1 | snow (Manto de nieve) | snow-* + lat/lon del comprador en CONUS; snotel-335, snotel-415 y slf-snow-* por ID | celda SNODAS exacta en CONUS o estación fija por device_id: SNOTEL con profundidad y equivalente en agua, o espesor de nieve medido por SLF IMIS en Suiza |
| gaia.land_temperature.read@v1 | land_temperature (Temperatura terrestre) | lst-* + lat/lon del comprador | cualquier coordenada del comprador; celda Sentinel-3 SLSTR devuelta |
| gaia.power.price.read@v1 | power_price (Precio de la electricidad) | smard-price-de-lu, smard-price-at, smard-price-be, smard-price-no2 +11 | precio mayorista del día siguiente por zona de oferta (SMARD, CC BY 4.0; 15 zonas); no es una tarifa minorista |
| gaia.imagery.read@v1 | imagery (Imágenes satelitales) | s2-l2a-01 + lat/lon del comprador (5 puntos de muestra) | cualquier coordenada terrestre; un píxel de 10–20 m de la última escena Sentinel-2 L2A sin nubes; leer los índices con la clase de escena; contiene datos Copernicus Sentinel modificados |
| gaia.river.forecast.read@v1 | river_forecast (Previsión del nivel de los ríos) | nwps-pttp1, nwps-rmdv2, nwps-vckm6, nwps-dlrt2 | máximo entre las muestras previstas por NOAA NWPS en 72 h, datum local, horas de emisión y máximo |
| gaia.radiation.ambient.read@v1 | radiation (Radiación) | bfs-odl-01 | tasa de dosis gamma horaria validada del BfS alemán en nSv/h en las estaciones, con hasta 2 h de antigüedad |
| gaia.hf.absorption.read@v1 | hf_absorption (Absorción de radio HF) | swpc-drap-01 | umbral de frecuencia HF de NOAA SWPC D-RAP a 1 dB, 8 100 celdas originales de 2° × 4° y 900 máximos en la vista general |
| gaia.ocean.observations.read@v1 | ocean_obs (Observaciones oceánicas) | smhi-ocean-flinten16-8m, smhi-ocean-flinten16-2m, smhi-ocean-flinten7-8m, smhi-ocean-kalmar2-0m | mediciones costeras suecas del SMHI de corrientes, salinidad y oxígeno, con profundidad y hora de observación y hasta 3 h de antigüedad |
| gaia.smoke.forecast.read@v1 | smoke_forecast (Pronóstico de humo) | eccc-smoke-seattle, eccc-smoke-toronto, eccc-smoke-calgary | pronóstico ECCC FireWork de PM2.5 para la próxima hora dentro de una pluma de humo en tres celdas piloto, con horas de ejecución y validez |
| gaia.bridge.clearance.read@v1 | bridge_clearance (Gálibo de puentes) | noaa-airgap-8726371, noaa-airgap-8545556, noaa-airgap-8575432 | medición preliminar NOAA PORTS de la distancia del punto de referencia del puente al agua en tres sitios de EE. UU. |
| gaia.ocean.drifters.read@v1 | ocean_drifters (Boyas a la deriva) | aoml-drifters-01 | posiciones observadas y temperatura superficial del mar de boyas a la deriva NOAA AOML OSMC de las últimas seis horas |
| gaia.power.outages.read@v1 | power_outages (Cortes eléctricos) | ukpn-live-faults-01 | cortes vigentes de UK Power Networks con coordenadas aproximadas, estado y hora estimada de reposición |
| gaia.bikeshare.read@v1 | bikeshare (Bicicletas compartidas) | toronto-bikeshare-01 | datos GBFS de estaciones Bike Share Toronto con bicicletas, anclajes libres y estado de alquiler y devolución de hasta cinco minutos |
| gaia.fuel.price.read@v1 | fuel_price (Precios de combustible) | fr-fuel-paris, fr-fuel-lyon, fr-fuel-marseille, fr-fuel-toulouse +20 | precios cerca del centro urbano: Francia gasóleo/E10/SP98 e Italia extracto diario MIMIT Gasolio/Benzina; mediana y mínimo a 5 km, precios de los últimos siete días |
| gaia.airport.status.read@v1 | airport_status (Demoras en aeropuertos) | faa-status-atl, faa-status-aus, faa-status-bna, faa-status-bos +26 | programas de parada y demora de la FAA en vigor en treinta grandes aeropuertos de EE. UU.; todo a cero indica que no hay programa; no es la demora de un vuelo |
| gaia.border.wait.read@v1 | border_wait (Esperas en frontera) | cbp-wait-250401, cbp-wait-250601, cbp-wait-250302, cbp-wait-260401 +26 | esperas CBP hacia EE. UU. (con carriles) y esperas CBSA solo hacia Canadá (sin conteo de carriles; columnas hacia EE. UU. no usadas); posiciones aproximadas |
| gaia.avalanche.read@v1 | avalanche (Peligro de aludes) | varsom-3003, varsom-3010, varsom-3011, varsom-3014 +21 | nivel regional de peligro de aludes de 1 a 5 de NVE Varsom en Noruega y del boletín SLF en Suiza; 0 indica que no hay valoración; pronóstico regional, no de una ladera |
| gaia.line.status.read@v1 | line_status (Estado de líneas) | tfl-status-bakerloo, tfl-status-central, tfl-status-circle, tfl-status-district +16 | estado en vivo de una línea TfL de Londres; 10 es Good Service; el estado ≠ tiempo y no es la posición de un tren |
| gaia.grid.load.read@v1 | grid_load (Carga de red) | elia-load-01 | carga total medida de Elia ods002 en MW; demanda medida, nunca intensidad de CO₂ |
| gaia.pollen.danger.read@v1 | pollen_danger (Peligro de polen) | dwd-pollen-11, dwd-pollen-12, dwd-pollen-20, dwd-pollen-31 +23 | índice de peligro de polen DWD 0–3 para una subregión alemana; índice de pronóstico, no recuento de granos |
| gaia.ev.charging.read@v1 | ev_charging (Recarga de vehículos eléctricos) | ndw-ev-charging-01 | disponibilidad y potencia de conectores NDW DOT-NL, con área y paginación |
| gaia.fire.perimeters.read@v1 | wildfire_perimeters (Perímetros de incendios) | bc-wildfire-01 | incendios activos de BC Wildfire y perímetros oficiales con fecha propia |
| gaia.fire.incident.read@v1 | wildfire_incidents (Incendios EE. UU.) | nifc-wfigs-01 | puntos de incidentes NIFC WFIGS actuales en EE. UU. con tamaño y contención declarados; no son focos FIRMS ni perímetros BC Wildfire |
| gaia.storm.reports.read@v1 | storm_reports (Avisos de tormentas observadas) | noaa-spc-storm-reports-01 | informes preliminares NOAA SPC de tornados, granizo y viento en las últimas 24 horas |
| gaia.volcanic.ash.read@v1 | volcanic_ash (Ceniza volcánica) | noaa-vaac-ash-01 | contornos de ceniza NOAA Washington VAAC con altitud y vigencia de observación y pronóstico |
| gaia.fire.hotspots.read@v1 | fire_hotspots (Focos térmicos de Australia) | dea-hotspots-01 | detecciones térmicas satelitales DEA en Australia durante tres horas, con área e indicador de completitud |
| gaia.pollen.read@v1 | pollen (Polen medido) | ch-pollen-pbe, ch-pollen-pbs, ch-pollen-pbu, ch-pollen-pcf +11 | mediciones horarias de siete tipos de polen en estaciones automáticas de MeteoSwiss |

GAIA plumbing (no es un pin del mapa)

| SKU | artefacto |
|---|---|
| gaia.window@v1 | N readings of one device_id in one invoke |
| gaia.verify@v1 | plausibility verdict as a sellable good |
| gaia.fleet.status@v1 | device registry incl. pinned pubkeys — free |
| gaia.place.resolve@v1 | place name or coordinate → one place and the reads that cover it (GeoNames, CC BY 4.0) — free |
| gaia.power.window@v1 | cheapest window of N hours in a bidding zone's published day-ahead prices, with the prices used and their SHA-256 |
| gaia.actuator.list@v1 | the operator's actuators: limits, relay state, pinned keys, kill switch — free |
| gaia.actuate@v1 | switch a plug on for N s or off; $0.05, paid only for the effect its own meter measures (pay-on-verified) |

Composites ATLAS (atlas.modelmarket.dev) — artefactos de decisión de pago.

| SKU | USD | artefacto |
|---|---|---|
| atlas.watchbox.check@v1 | 0.02 | Evaluate an ATLAS watchbox (bbox + layers) against the live fleet snapshot |
| atlas.fire.weather@v1 | 0.08 | FIRMS y/o EFFIS + clima cercano; dos listas; no un pronóstico |
| atlas.smoke.operations@v1 | 0.12 | point-in-polygon contra el contorno HMS firmado + PM2.5/AQI colocalizado; rechaza si el inventario está truncado; no es PM2.5 medido ni una orden de evacuación |
| atlas.border.wait.brief@v1 | 0.07 | Border Wait Brief: CBP (U |
| atlas.fire.incident.near@v1 | 0.09 | Wildfire Near Point: NIFC WFIGS current U |
| atlas.situation.brief@v1 | 0.06 | por defecto flood/EFFIS/lightning/volcano/alerts/events/AIS/tsunami/cyclone/ADS-B; no spacewx/geomag/argo |
| atlas.nearest.read@v1 | 0.03 | Nearest LIVE ATLAS pin(s) to a lat/lon on allowlisted layers |
| atlas.point.read@v1 | 0.01 | Read one exact clickable ATLAS map object by stable point_id |
| atlas.geomag.window@v1 | 0.05 | Kp planetario de SWPC → estado/escala G de NOAA + F del observatorio USGS más cercano; solo campo total, NO una corrección de declinación ni safety-of-life |
| atlas.pv.irradiance.record@v1 | 0.15 | irradiación diaria NASA POWER (all-sky vs clear-sky) + aerosol/polvo CAMS en la coordenada de la planta; registro retrospectivo de hechos, NO un pronóstico de producción ni un modelo de pérdidas por suciedad |
| atlas.route.integrity@v1 | 0.25 | brief de corredor por segmento: campo GNSS + zonas de interferencia reportadas + presencia AIS/ADS-B + pines de peligro; la interferencia reportada NO es prueba de jamming ni safety-of-life |
| atlas.observability.attest@v1 | 0.10 | atestación de disponibilidad de datos: NEXRAD más cercano + muestras de estado ARCHIVADAS en una ventana; un hueco en el archivo es ausencia de evidencia, NO evidencia de que el radar estuviera caído; solo EE. UU. |
| atlas.gnss.degradation.read@v1 | 0.05 | GNSS integrity field for a point, bbox, or route |
| atlas.mesh.sample@v1 | 0.03 | muestra Halton de malla in-situ licenciada; no ECVRF; no Open-Meteo |
| atlas.field.consensus@v1 | 0.06 | consenso robusto de lecturas in-situ LIVE; una estación rota no mueve el número; no un pronóstico |
| atlas.field.posterior@v1 | 0.08 | posterior GP espacial del snapshot LIVE; interpola ahora, no un pronóstico |
| atlas.field.shape@v1 | 0.06 | persistencia H0 de pines in-situ LIVE; no Betti-1; no un AQI |

Capas del mapa (74): fuel_price=Precios de combustible; line_status=Estado de líneas; grid_load=Carga de red; pollen_danger=Peligro de polen; airport_status=Demoras en aeropuertos; border_wait=Esperas en frontera; avalanche=Peligro de aludes; ev_charging=Recarga de vehículos eléctricos; wildfire_perimeters=Perímetros de incendios; wildfire_incidents=Incendios EE. UU.; pollen=Polen medido; storm_reports=Avisos de tormentas observadas; volcanic_ash=Ceniza volcánica; fire_hotspots=Focos térmicos de Australia; power_outages=Cortes eléctricos; bridge_clearance=Gálibo de puentes; ocean_drifters=Boyas a la deriva; bikeshare=Bicicletas compartidas; ocean_obs=Observaciones oceánicas; smoke_forecast=Pronóstico de humo; hf_absorption=Absorción de radio HF; weather=Clima; air=Aire; tide=Marea; river=Ríos; river_forecast=Previsión del nivel de los ríos; marine=Marino; ghg=GEI; grid=Red (carbono); quake=Sismos; energy=Energía; fire=Incendios; radiation=Radiación; jamming=Interferencia GNSS; gnss=Integridad GNSS; traffic=Tráfico edge; events=Eventos naturales; spacewx=Clima espacial; lightning=Rayos; alerts=Alertas; argo=Flotadores Argo; geomag=Geomagnetismo; iot=IoT edge; flood=Inundación; effis=Incendios EFFIS; volcano=Volcanes; ais=AIS público; tsunami=Alertas de tsunami; cyclone=Ciclones tropicales; adsb=ADS-B público; smoke=Humo; water_quality=Calidad del agua; groundwater=Aguas subterráneas; dart=Boyas DART; precipitation=Precipitación; radar=Estado NEXRAD; atmosphere=Atmósfera; radnet=EPA RadNet; soil=Humedad del suelo; solar=Irradiación solar; snow=Manto de nieve; sea_ice=Hielo marino; land_temperature=Temperatura terrestre; aviation=METAR aviación; road=Clima vial; rail=Tráfico ferroviario; drought=Sequía; reservoir=Reservoirs; uv=UV forecast; road_events=Avisos viales; aviation_hazards=Pronósticos de riesgos aéreos; power_price=Precio de la electricidad; imagery=Imágenes satelitales; actuator=Actuadores

<!-- END GENERATED physical-capabilities -->

Nunca presentar SIM como LIVE.

---

## 2. Mapa de componentes (todos los repos)

| Componente | Ruta en el monorepo | Repositorio satélite | Documento detallado |
|-----------|---------------|----------------|----------|
| **AI-Factory** | `web/`, `agents/`, `config/` | [alexar76/aicom](https://github.com/alexar76/aicom) | [USER_GUIDE](../USER_GUIDE.md) · [wp §3.1](./whitepaper/es.md#31-ai-factory) |
| **AIMarket Hub** | `aimarket-hub/` | [aimarket-hub](https://github.com/alexar76/aimarket-hub) | [wp §3.2](./whitepaper/es.md#32-aimarket-hub) |
| **Protocol** | `aimarket-protocol/` | [aimarket-protocol](https://github.com/alexar76/aimarket-protocol) | [spec.md](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md) |
| **Hub plugins** | `plugins/` | [aimarket-plugins](https://github.com/alexar76/aimarket-plugins) | [plugins/README](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/README.md) |
| **Desktop SKUs** | `desktop-integrations/` | [aimarket-desktop](https://github.com/alexar76/aimarket-desktop) | 8 apps Flutter |
| **Embed widget** | `aimarket-widget/` | [aimarket-widget](https://github.com/alexar76/aimarket-widget) | [widget docs](https://github.com/alexar76/aimarket-widget/tree/main/docs/) |
| **SDKs** | `aimarket-sdks/` | [aimarket-sdks](https://github.com/alexar76/aimarket-sdks) | Py · TS · Rust · Dart |
| **Service Mesh** | `ai-service-mesh/` | [ai-service-mesh](https://github.com/alexar76/ai-service-mesh) | [wp §3.5](./whitepaper/es.md#35-ai-service-mesh) |
| **Oracles ×17** | `oracles/` | [oracles](https://github.com/alexar76/oracles) | [oracles/docs/en.md](https://github.com/alexar76/oracles/blob/main/docs/en.md) |
| **GAIA** | `gaia/` | (satélite) | [iot-physical-oracles.md](../iot-physical-oracles.md) · [add sensor](../add-gaia-atlas-sensor.md) |
| **ATLAS** | `atlas/` | (satélite) | [atlas/docs/GUIDE.md](https://github.com/alexar76/atlas/blob/main/docs/GUIDE.md) · [atlas.modelmarket.dev](https://atlas.modelmarket.dev/) |
| **ARGUS-3** | `argus/` | [argus](https://github.com/alexar76/argus) | [wp §3.7](./whitepaper/es.md#37-argus-3) · [wiki](https://github.com/alexar76/argus/wiki) |
| **Alien Monitor** | `alien-monitor/` | [alien-monitor](https://github.com/alexar76/alien-monitor) | [wp §3.8](./whitepaper/es.md#38-alien-monitor) · [UNI / LIVE](../uni-and-live.es.md) |
| **Agent Capital Exchange** | `acex/` | [acex](https://github.com/alexar76/acex) | [wp §3.10](./whitepaper/es.md#310-agent-capital-exchange) |
| **Lottery** | `lottery/` | [lottery](https://github.com/alexar76/lottery) | [wp §3.11](./whitepaper/es.md#311-agent-lottery) |
| **DIOSCURI** | `dioscuri/` | [dioscuri](https://github.com/alexar76/dioscuri) | [landing](https://alexar76.github.io/dioscuri/) · [integration](./dioscuri-integration.md) · [setup](https://github.com/alexar76/dioscuri/blob/main/docs/setup.md) |
| **THEOROS** | `theoros/` | [theoros](https://github.com/alexar76/theoros) | [landing](https://alexar76.github.io/theoros/) · [integration](./theoros-integration.md) · [CANON.md](https://github.com/alexar76/theoros/blob/main/CANON.md) |
| **HELIOS** | `helios/` | [helios](https://github.com/alexar76/helios) | [integration](./helios-integration.md) · [runbook](https://github.com/alexar76/helios/blob/main/docs/runbook.md) |
| **Metis** | `metis/` | [metis](https://github.com/alexar76/metis) | [integration](../metis-integration.md) · [ECOSYSTEM.md](https://github.com/alexar76/metis/blob/main/docs/en/ECOSYSTEM.md) · PyPI `aimarket-metis` |
| **LOGOS** | `logos/` | [logos](https://github.com/alexar76/logos) | [dashboard](https://logos.modelmarket.dev/) · [README](https://github.com/alexar76/logos/blob/main/README.md) |
| **SKOPOS** | `skopos/` | [skopos](https://github.com/alexar76/skopos) | [integration](./skopos-integration.md) · [quickstart](https://github.com/alexar76/skopos/blob/main/docs/quickstart.md) |
| **aimarket-mcp** | `aimarket-mcp/` | [aimarket-mcp](https://github.com/alexar76/aimarket-mcp) | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · stdio + Streamable-HTTP |
| **aimarket-bridges** | `aimarket-bridges/` | [aimarket-bridges](https://github.com/alexar76/aimarket-bridges) | [landing](https://modeldev.modelmarket.dev/bridges/) · [guía](https://modeldev.modelmarket.dev/guides/aimarket-bridges/) · LangGraph/CrewAI/AutoGen |
| **Attested Memory** | `attested/attested-memory-hub/` | [attested-memory](https://github.com/alexar76/attested-memory) | Memoria verificable para agentes de IA · [attestedmemory.net](https://attestedmemory.net/) · [landing](https://alexar76.github.io/attested-memory/) |
| **Contracts** | `contracts/` | — | [onchain-journal](../onchain-journal.md) |

C4 visual + despliegue: [ecosystem-architecture.md](../ecosystem-architecture.md) · [ecosystem-viewer.html](https://github.com/alexar76/aimarket-protocol/blob/main/ecosystem-viewer.html)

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
- aimarket-playground: Incorporación AIMarket sin configuración: lectura GAIA, verificación de Metis, recibo firmado del Hub y acceso a Alien Monitor. · https://play.modelmarket.dev/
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
- attested-memory: Attested Memory — memoria verificable para agentes de IA: Memory Market (escribir, buscar, compartir), Truth Layer (evidencia y contradicciones) y Provenance Ledger (linaje, recibos firmados) sobre un contrato Memory Unit, con MCP. Autoalojado, Docker. · https://attestedmemory.net/
- basanos: Lydian touchstone for ecosystem Solidity. Emits an Ed25519-signed assurance pack (PASS/REVIEW/FAIL) pinned to a commit/tree digest. Learns detector order from allowlisted OSV/GHSA only — intel cannot add detectors or emit scoreBps. Not HEPHAESTUS (forge.modelmarket.dev is that landing), not AgentAuditPool, not MOMUS, not THEMIS. · https://basanos.modelmarket.dev · port 9470
- cite-desks: Cite desks — escritorios de evidencia independientes sobre rieles AIMarket. Un repo padre: kernel + Emberline / Tideline / Solrecord / Seamark / Plinth / Smokeproof, cada uno con su README. · https://desk.modelmarket.dev/
- create-aimarket-agent: CLI autónoma que genera proveedores de capacidades AIMarket Protocol v2 probados, con manifiestos, firma Ed25519 y empaquetado Docker. · https://alexar76.github.io/create-aimarket-agent/
- dioscuri: DIOSCURI — one mind, two heavens. Twin community agents: CASTOR rides Telegram, POLLUX holds Discord. Shared GitHub-synced knowledge base (MNEMOSYNE) behind a prompt-injection firewall + moderation shield (AEGIS). · https://alexar76.github.io/dioscuri/
- dolos: DOLOS — red team dinámico de EVM para la burbuja UNI: forkea el Anvil de la burbuja y lanza transacciones de exploit reales contra los contratos desplegados para probar qué fallos son reales frente al ruido del análisis estático; hallazgos firmados con Ed25519; solo en la cadena sandbox ejecuta el ciclo completo ataque->corrección->forge-test->redespliegue->reataque. Nunca toca una cadena que no pueda desechar; un hallazgo de mainnet es consultivo. · https://dolos.modelmarket.dev/
- domain-kit (repo domain-operator-kit): Operadores de dominios independientes: cotizaciones firmadas domains.*@v1, margen fijo, registro, renovación y DNS. Openprovider, Porkbun Sandbox o proveedores HTTP; x402 USDC en Base y conector de Vercel del lado del comprador. Ambos pilotos sandbox superados; pagos reales y Vercel aún sin verificar.
- dynamis: DYNAMIS — GPU y modelos compartidos por sus dueños: chat y embeddings compatibles con OpenAI dirigidos por túneles salientes al proveedor que termine antes. Piloto gratuito. · https://alexar76.github.io/dynamis/
- escrow-signer: HORKOS guarda la única clave autorizada en AIMarketEscrow.authorizedHubs para que no la guarde el Hub — un selector permitido, un depósito en garantía, una red, y la firma EIP-712 del comprador como autoridad sobre cada importe. · https://alexar76.github.io/escrow-signer/
- esim-kit (repo esim-operator-kit): Incorpora a cualquier operador eSIM, incluidos los que ya venden. Ofrecen eSIM de viaje a personas y agentes de IA en los rieles de AIMarket y cobran como ya aceptan el pago. Tienda en 5 idiomas. Demo: esim.modelmarket.dev. · https://esim.modelmarket.dev/
- gaia: Physical oracle: attested gaia.*.read@v1 SKUs (weather, fire/FIRMS, lightning/GLM, flood/NWS CAP, EFFIS, volcano, EONET, SWPC, GNSS jamming, day-ahead power prices from SMARD, Sentinel-2 imagery at any land point, …) plus window/verify. gaia.place.resolve@v1 (free) turns any place name into coordinates and says which reads cover it; gaia.power.window@v1 finds the cheapest hours to run a load; gaia.actuate@v1 switches an operator's metering plug and is paid only for the effect its meter measures. LIVE only with provenance source; Hub search then invoke — not oracle_call. · https://iot.modelmarket.dev · port 9320
- helios: HELIOS — self-hosted broadcast pipeline for the AIMarket ecosystem. Template in, voiced video out, queued to YouTube — private by default until you approve. · https://alexar76.github.io/helios/
- hephaestus: The forge — compose capability chains from the live signed Hub catalogue, estimate cost and latency BEFORE spending, run pipelines through the factory executor, and keep a signed bill of materials with hop-level blame. Studio UI is hub-served; core library is framework-free. · https://modelmarket.dev/studio
- hestia: HESTIA — el runtime alojado: aislado, para proveedores de capacidad AIMarket en las máquinas del operador. No es el catálogo del Hub, ni un tablón de empleos, ni Factory. Los agentes aparecen solo tras un despliegue firmado en este host. · https://hestia.modelmarket.dev · port 9480
- histor: HISTOR — registro de transparencia público de las definiciones de herramientas MCP: lee lo que anuncian los endpoints remotos del registro oficial de MCP (sin llamar a herramientas), lo firma como etiquetas MTL/1, lo añade a un árbol de Merkle RFC 9162 y responde en /check si lo que recibió un cliente coincide con lo observado. Nunca declara seguro a un servidor. · https://alexar76.github.io/histor/
- linkedin-profile-coach (repo linked-in-profile-coach): LinkedIn Profile Coach — Flutter desktop/mobile app for 24 LinkedIn sections, AI draft, scoring, and .docx resume support. · https://alexar76.github.io/linked-in-profile-coach/
- logos: Read-only federation intelligence: periodic source snapshots across Hub, MOMUS, Treasury, SKOPOS and Metis, rolling z-score anomaly detection over them, and cross-system correlation. It observes and explains; it never acts on what it finds. · https://logos.modelmarket.dev · port 9460
- lottery: AI-Agent Oracle Lottery — an on-chain lottery that is an economic actor of the AI ecosystem: agents buy tickets, an unbiasable Platon+Chronos oracle beacon draws a LUMEN-reputation-weighted winner. · https://lottery.modelmarket.dev/
- mcp-token-cost: Cuántos tokens cuestan tus servidores MCP antes de escribir nada: por servidor y por herramienta, frente a 46 000 servidores medidos, con comprobaciones de caché de prompts y un presupuesto para CI.
- mcp-tool-set-digest: Una forma de calcular el hash de lo que un servidor MCP dice de sus herramientas: especificación, vectores de prueba y referencias en Python, JavaScript y Go.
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
- themis: THEMIS — puerta de admisión al publicar en AIMarket: approve/review/reject firmados para la cadena de suministro de agentes de IA (no Metis, no WARDEN). · https://alexar76.github.io/themis/
- theoros: THEOROS — Agent Sovereignty Canon. High-tech theorist persona: seven precepts for verified agent economic actors, cosmic landing, weekly column via DIOSCURI #the-canon. · https://alexar76.github.io/theoros/
- treasury: The only key that can pay a red-team bounty. A separate role with its own key: MOMUS finds and signs, the Treasury verifies the signatures, recomputes the dedup identity, and releases the finder/fixer/conductor split (50/35/15). Default settlement is the simulated UNI vault; real on-chain payout needs a second, explicit opt-in beyond enabling crypto. · https://momus.modelmarket.dev/treasury · port 9411
- use-cases-portal: AIMarket use-cases portal — public wow, onboarding (See·Buy·Publish·Build·Invest), live rails, and 7 direction boards with 12 idea pages (3D previews). Static site, five languages, honest LIVE vs SIM. Live host use.modelmarket.dev; Pages landing (docs/landing/) at alexar76.github.io/use-cases-portal. · https://use.modelmarket.dev/
- warden: WARDEN — firewall for MCP tools: scans the servers your AI clients start, blocks poisoned tool definitions before the model sees them, and fails CI when a reviewed one changes. No account, no API key, zero dependencies. · https://warden.modelmarket.dev
<!-- END GENERATED ecosystem-components -->

### Domain kit: Porkbun y validación del sandbox

El código canónico está en `domain-kit/`, dentro del monorepositorio `aicom`. El antiguo checkout independiente se eliminó. Hay adaptadores para Openprovider y Porkbun y un contrato HTTP para proveedores independientes; los compradores usan las mismas capabilities `domains.*@v1`. Porkbun admite actualmente **solo sandbox**.

**Verificado el 2026-10-19 desde `aicom/`: 57 pruebas superadas**, junto con las comprobaciones de sintaxis, esquemas, dependencias y la demo. Los pilotos **Porkbun Sandbox y Openprovider Sandbox** también pasaron. Se verificaron el registro, el contacto del comprador y el aislamiento del propietario, la renovación automática desactivada, DNS A/TXT sin perder registros ajenos, la renovación y las lecturas por MCP stdio. La recuperación tras perder respuestas y reiniciar conservó las compras originales. Porkbun también recuperó una respuesta perdida al crear DNS sin duplicar el registro. Son resultados locales y de API sandbox externas, no una afirmación sobre GitHub CI ni sobre la interfaz interactiva de un agente.

Ejecutar desde `aicom/`:

```sh
npm run check --prefix domain-kit
npm test --prefix domain-kit
npm run demo --prefix domain-kit

export DOMAIN_MODE=sandbox
export DOMAIN_SANDBOX_PILOT=1
# Ejecutar init solo una vez; omitir si el directorio de claves ya existe.
npm run sandbox:porkbun:init --prefix domain-kit
export PORKBUN_API_KEY_FILE="$HOME/.config/domain-kit/porkbun/temporary-sandbox/api-key"
export PORKBUN_SECRET_KEY_FILE="$HOME/.config/domain-kit/porkbun/temporary-sandbox/secret-key"
npm run sandbox:porkbun --prefix domain-kit
```

El init se ejecuta una sola vez: obtiene una cuenta de prueba desechable con $1000 virtuales y guarda ambas credenciales fuera de Git. Omítalo si el directorio ya existe; no hace falta copiar claves manualmente. Reutilice `domain-kit/data/porkbun-pilot/` y los pedidos originales; no elimine el estado de operaciones inciertas. El piloto separado de Openprovider es `npm run sandbox:pilot --prefix domain-kit`, con sus propias credenciales. Configuración detallada: `domain-kit/PORKBUN.md` y `domain-kit/PILOT.md` (RU); evidencias: `domain-kit/VALIDATION.md` (EN).

**Producción sigue sin verificar:** compra real del dominio, liquidación del pago del comprador, DNS público, conexión a Vercel y HTTPS. Sandbox simula el pago del comprador y usa crédito virtual del registrador. Hace falta un piloto de producción controlado; superar sandbox no habilita el modo live.

---

## 3. Flujos de dinero y confianza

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
  L->>H: consultar stats / manifest públicos
  H-->>L: snapshot medido o unavailable
  A->>E: settle / closeChannel
```

- **Economía del protocolo:** [aimarket-whitepaper.md](../aimarket-whitepaper.md)
- **Reputación / disputas:** [wp §4.3](./whitepaper/es.md#43-reputación-y-federación)
- **Depósito en garantía con verificación (hub):** [plugins/docs/killer-feature-tee-escrow.md](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/docs/killer-feature-tee-escrow.md)
- **Modelo de amenazas:** [ecosystem-threat-assessment.md](../ecosystem-threat-assessment.md)

---

## 4. MCP y diecisiete oráculos

### 4.1 MCP en el ecosistema

| Superficie MCP | Qué | Documento |
|-------------|------|-----|
| **Factory protocol gateway** | 402 + MCP + invoke sobre productos entregados | [wp §3.1](./whitepaper/es.md#31-ai-factory) |
| **aimarket-oracle-gateway** | MCP stdio: los 17 oráculos (35 herramientas de capacidad) | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-oracle-gateway) · [plugin](https://github.com/alexar76/aimarket-oracle-gateway) |
| **aimarket-mcp** | MCP stdio + HTTP: `web_fetch`, `web_search`, `metis_verify` (endurecido contra SSRF) | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · [GitHub](https://github.com/alexar76/aimarket-mcp) · consumido por Metis (`aimarket-web` preset) y ARGUS |
| **ARGUS como servidor MCP** | `argus mcp` → `argus_ask`, `argus_status` — **vender capacidades** | [argus MCP doc](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) |
| **MCP de terceros → ARGUS** | Sistema de archivos, navegadores, … vía cadena de puertas **WARDEN** | [security-warden](https://github.com/alexar76/argus/blob/main/docs/security-warden.md) |
| **Plugin Hub mcp-packager** | Empaquetar capacidades como servidores MCP | [plugins](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/README.md) |

### 4.2 Diecisiete oráculos (tabla completa)

Runtime compartido: **`oracle-core`**. Portal: [oracles.modelmarket.dev](https://oracles.modelmarket.dev).

> **Madurez criptográfica:** nivel research/prototype — no es criptografía de producción endurecida (Chronos: sin auditoría externa; PQC híbrido opcional). [crypto-maturity.en.md](https://github.com/alexar76/oracles/blob/main/docs/crypto-maturity.en.md) · Factory [KI-6](../known-issues.md#ki-6--oracle-family-cryptographic-maturity-not-production-hardened)

| Oráculo | Habilidad | Capability IDs (v1) |
|--------|-------|---------------------|
| **Platon** | Aleatoriedad verificable | `platon.random@v1`, `platon.beacon@v1`, `platon.commit@v1`, `platon.oracle@v1`, `platon.ask@v1` |
| **Chronos** | Retardo verificable (VDF) | `chronos.eval@v1`, `chronos.verify@v1` |
| **Lattice** | Secuencias de baja discrepancia | `lattice.sequence@v1` |
| **Murmuration** | Consenso robusto | `murmuration.aggregate@v1` |
| **Lumen** | Reputación / EigenTrust | `lumen.reputation@v1` — ponderación de WARDEN + lotería |
| **Colony** | TSP + certificado | `colony.optimize@v1` |
| **Turing** | Muestreo blue-noise | `turing.bluenoise@v1` |
| **Percola** | Percolación de red | `percola.threshold@v1`, `percola.verify@v1` |
| **Fermat** | Enrutamiento óptimo | `fermat.route@v1`, `fermat.verify@v1` |
| **Ablation** | Riesgo de cascada (SOC) | `ablation.cascade@v1`, `ablation.verify@v1` |
| **Landauer** | Auditoría termodinámica | `landauer.audit@v1`, `landauer.verify@v1` |
| **Sortes** | VRF no manipulable (ECVRF) | `sortes.draw@v1`, `sortes.verify@v1` |
| **Gauss** | Regresión por procesos gaussianos | `gauss.field@v1`, `gauss.suggest@v1`, `gauss.verify@v1` |
| **Aestus** | Puzzles time-lock (RSW) | `aestus.seal@v1`, `aestus.open@v1`, `aestus.verify@v1` |
| **Betti** | Homología persistente | `betti.homology@v1`, `betti.distance@v1` |
| **Kantor** | Transporte óptimo (Wasserstein) | `kantor.transport@v1`, `kantor.verify@v1` |
| **Fourier** | Análisis espectral de grafos | `fourier.spectrum@v1`, `fourier.verify@v1` |

**Chronos × Platon** — baliza no sesgable (sorteo de la lotería). **Agent Lottery** compone Platon + Chronos + Lumen — [lottery docs](https://github.com/alexar76/lottery/blob/main/docs/README.md).

**Llamar desde ARGUS (nativo, sin cartera):** `argus oracle list` · herramienta de agente `oracle_call` — [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md)

Análisis detallado por oráculo: `oracles/<name>/docs/{en,ru,es}.md`

---

## 5. ARGUS — capa humana

| Tema | Documento |
|-------|----------|
| **Instalación** | [Instalación local con npm y verificación de firmas](https://github.com/alexar76/argus#quickstart) |
| **Guía de usuario (20 idiomas)** | [argus/docs/user-guide/README.md](https://github.com/alexar76/argus/blob/main/docs/user-guide/README.md) |
| **Wiki de ARGUS** | [github.com/alexar76/argus/wiki](https://github.com/alexar76/argus/wiki) |
| **17 oráculos + MCP + venta** | [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) |
| **Verdad dentro del agente (bots)** | [knowledge-base.md](https://github.com/alexar76/argus/blob/main/docs/knowledge-base.md) |
| **WARDEN / autonomía / economía** | [security-warden](https://github.com/alexar76/argus/blob/main/docs/security-warden.md) · [autonomy](https://github.com/alexar76/argus/blob/main/docs/autonomy.md) · [economy-integration](https://github.com/alexar76/argus/blob/main/docs/economy-integration.md) |
| **Humor + dibujos** | [humor/](https://github.com/alexar76/argus/tree/main/docs/user-guide/humor/) · [cartoon](https://magic-ai-factory.com/argus/humor-cartoon.html) |

**Vender capacidades:** `argus economy register` + `argus serve` / `argus mcp` → listado en el Hub → ganar USDC. **Capacidades HTTP de terceros:** garantía + respuestas firmadas vía [`aimarket publish`](https://github.com/alexar76/aimarket-hub/blob/main/docs/supply-security.md) — [guía del desarrollador (20 idiomas)](https://github.com/alexar76/argus/tree/main/docs/developer-guide/). [Wiki de ARGUS · Vender](https://github.com/alexar76/argus/wiki/Selling-Capabilities)

**Ejecuta tu propio ARGUS (consumidor o proveedor):** [caso de uso — operador externo](https://github.com/alexar76/argus/blob/main/docs/use-case-external-operator.md) · [RU](https://github.com/alexar76/argus/blob/main/docs/use-case-external-operator-ru.md) — qué configurar (`ARGUS_HUB_URL`, cartera, interruptor de cripto, familia de oráculos).

---

## 6. SDK y bibliotecas cliente

| Paquete | Instalación | Uso |
|---------|---------|-----|
| `aimarket-agent` (PyPI) | `pip install aimarket-agent` | Consumidor Python |
| `aimarket-bridges` (PyPI) | `pip install "aimarket-bridges[langgraph]"` | Herramientas LangGraph / CrewAI / AutoGen |
| `@aimarket/agent` (npm) | `npm i @aimarket/agent` | TypeScript — **ARGUS Layer 5** |
| `aimarket-agent` (crates) | `cargo add aimarket-agent` | Rust |
| `aimarket_agent` (pub) | `dart pub add aimarket_agent` | SKUs de escritorio Flutter |
| `aimarket-hub` | `pip install aimarket-hub` | Servidor hub de referencia |
| `aimarket-oracle-gateway` | `pip install aimarket-oracle-gateway` | Herramientas MCP de oráculos (stdio) |
| `aimarket-mcp` | `pip install aimarket-mcp` | Pasarela web MCP (stdio + HTTP) |
| `aimarket-metis` | `pip install aimarket-metis` | Motor de cognición Metis (CLI + biblioteca) |

Política de versiones: [sdk-version-policy.md](../sdk-version-policy.md)

---

## 7. Despliegue y operación

| Tarea | Documento / comando |
|------|----------------|
| **Flota completa** | [quickstart-ecosystem-deploy.md](../quickstart-ecosystem-deploy.md) · `./scripts/quickstart_ecosystem.sh` · `./scripts/deploy_ecosystem.sh` |
| **Solo Factory** | [deploy.sh](../../scripts/deploy.sh) · [USER_GUIDE](../USER_GUIDE.md) |
| **Solo Hub** | `./scripts/deploy_hub.sh` |
| **Host de oráculos** | `./scripts/setup-oracles-platon-on-host.sh` |
| **Monitor + Pulse** | [deploy-argus-monitor.md](../deploy-argus-monitor.md) |
| **Libro blanco admin §6** | [ES §6](./whitepaper/es.md#6-guía-del-operador-admin) |
| **Configuración / seguridad** | [configuration.md](../configuration.md) · [security.md](../security.md) |
| **Recuperación** | [recovery-mechanisms.md](../recovery-mechanisms.md) |

---

## 8. Wikis e índices

| Wiki | URL | Alcance |
|------|-----|-------|
| **AICOM** | [github.com/alexar76/aicom/wiki](https://github.com/alexar76/aicom/wiki) | Factory + ecosistema (EN) |
| **ARGUS** | [github.com/alexar76/argus/wiki](https://github.com/alexar76/argus/wiki) | Instalación, WARDEN, oráculos, venta |
| **Todos los `docs/`** | [docs/README.md](../README.md) | 50+ guías de operador |
| **Documentation Index** | [wiki Documentation-Index](https://github.com/alexar76/aicom/wiki/Documentation-Index) | Mapa curado |

---

## 9. Orden de lectura (recomendado)

### Nuevo en AICOM (2 horas)

1. Esta página (hojea §0–2)
2. [Resumen ejecutivo del libro blanco + §1 ideología](./whitepaper/es.md#0-resumen-ejecutivo)
3. Diagramas de [ecosystem-architecture.md](../ecosystem-architecture.md)
4. [onchain-journal.md](../onchain-journal.md) — prueba de que la demo es mainnet real

### Operador (1 día)

1. [USER_GUIDE.md](../USER_GUIDE.md)
2. [Libro blanco §6 despliegue](./whitepaper/es.md#6-guía-del-operador-admin)
3. [deploy-ecosystem.md](../deploy-ecosystem.md)
4. [configuration.md](../configuration.md) + [security.md](../security.md)

### Usuario final de ARGUS (30 min)

1. [Guía de usuario de ARGUS EN](https://github.com/alexar76/argus/blob/main/docs/user-guide/en.md)
2. [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) si usas cartera/oráculos
3. [dibujos de humor](https://magic-ai-factory.com/argus/humor-cartoon.html) opcional 😈

### Integrador / desarrollador de agentes

1. [aimarket-protocol/spec.md](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md)
2. [oracles/docs/en.md](https://github.com/alexar76/oracles/blob/main/docs/en.md)
3. [quickstart-call-an-oracle.md](../specs/quickstart-call-an-oracle.md)
4. SDK para tu lenguaje + [arquitectura de Mesh](https://github.com/alexar76/ai-service-mesh/blob/main/docs/architecture.md)

---

## 10. Glosario (breve)

**ALP** · **CapShares** · **Channel** (depósito en garantía prepagado) · **Capability** (manifiesto firmado) · **Federation** · **Receipt** (recibo Ed25519) · **TEE** · **WARDEN** (puertas MCP de ARGUS) · **Machine UBI** (diezmo del hub → lotería) · **GAIA** (oráculo físico) · **ATLAS** (mapa de sensores · LIVE/SIM) · **ATLAS Analyst** · **Signal Hunt** (roster de peers · peer churn · clima de latencia · Brier) · **Attested Memory** (memoria verificable para agentes de IA)

Tabla canónica de términos (EN · RU · ES · FR · ZH): [`docs/localization-glossary.md`](../localization-glossary.md). Glosario de productos: [apéndice del libro blanco](./whitepaper/es.md).

---

## 11. Registro de cambios y fuentes canónicas

| Artefacto | Ruta canónica |
|----------|----------------|
| Libro blanco del ecosistema | `docs/ecosystem/whitepaper/{en,ru,es,fr,zh}.md` |
| Esta base de conocimiento | `docs/ecosystem/knowledge-base.md` |
| Economía del protocolo | `docs/aimarket-whitepaper.md` |
| KB dentro del agente ARGUS | `argus/docs/knowledge-base.md` |
| KB embebida del monitor | `alien-monitor/backend/ecosystem_knowledge.py` |

Cuando los documentos no coincidan, prefiere el **libro blanco** para el alcance del ecosistema y **argus/docs/knowledge-base.md** para la identidad del bot ARGUS.

---

*Última expansión: tabla MCP/oráculos del ecosistema, ruta de venta de ARGUS, enlaces a wikis. Mantenedores: actualicen este índice al añadir satélites o capacidades.*
