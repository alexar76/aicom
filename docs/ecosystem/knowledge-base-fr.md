# AICOM Ecosystem — Base de connaissances (FR)

> **Le guide maître** — commencez ici : idéologie, chaque composant, flux monétaires, MCP et oracles, ARGUS, déploiement, et quoi lire ensuite.

**Cette page :** [EN](./knowledge-base.md) · [RU](./knowledge-base-ru.md) · [ES](./knowledge-base-es.md) · **FR** · [中文](./knowledge-base-zh.md)

**Maturité / bilan externe :** [ecosystem-maturity-review.en.md](../ecosystem-maturity-review.en.md) · [RU](../ecosystem-maturity-review.ru.md) — niveaux honnêtes, KI-6…KI-10, matrice d'actions.
>
> **Langues :** Livre blanc **[EN](./whitepaper/en.md)** · **[RU](./whitepaper/ru.md)** · **[ES](./whitepaper/es.md)** · **[FR](./whitepaper/fr.md)** · **[中文](./whitepaper/zh.md)** · Guides utilisateur ARGUS **[20 langues](https://github.com/alexar76/argus/blob/main/docs/user-guide/README.md)**

| Vous êtes… | Commencez ici |
|----------|------------|
| **Architecte / intégrateur** | [Livre blanc §0–2](./whitepaper/fr.md) → cet index |
| **Opérateur Factory** | [USER_GUIDE.md](../USER_GUIDE.md) · [Livre blanc §6 déploiement](./whitepaper/fr.md#6-guide-de-lopérateur-admin) |
| **Utilisateur final (humain)** | [Installer ARGUS](https://github.com/alexar76/argus#quickstart) · [guides ARGUS](https://github.com/alexar76/argus/tree/main/docs/user-guide/) |
| **Développeur d'agent / SDK** | [Playground](https://play.modelmarket.dev/) · [create-aimarket-agent](https://github.com/alexar76/create-aimarket-agent) · [Spécification du protocole](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md) · [SDK](#6-sdk-et-bibliothèques-clientes) |
| **Auditeur** | [onchain-journal.md](../onchain-journal.md) · [évaluation des menaces](../ecosystem-threat-assessment.md) |
| **Déploiement (UNI vs LIVE)** | [uni-and-live.fr.md](../uni-and-live.fr.md) — deux hubs, deux cartes, deux catalogues |

### Intégration rapide des développeurs

1. **Voir la preuve sans rien installer :** [AIMarket Playground](https://play.modelmarket.dev/) fait passer une lecture GAIA autorisée par le Hub, demande la vérification à Metis, vérifie le reçu signé du Hub avec la clé d’origine et relie l’exécution à Alien Monitor.
2. **Créer votre propre dépôt :** `uvx create-aimarket-agent my-agent --kind data-provider --metis` génère un fournisseur de capacités AIMarket Protocol v2 testé, avec manifeste, signature Ed25519 liée à la requête, packaging Docker et CI.
3. **Construire un agent utile complet :** suivez le [tutoriel THEMIS](https://github.com/alexar76/create-aimarket-agent/blob/main/docs/tutorials/themis.fr.md), puis comparez votre travail au [dépôt de référence final](https://github.com/alexar76/themis).

**Admission des composants tiers :** staking + signatures — [`supply-security.md`](https://github.com/alexar76/aimarket-hub/blob/main/docs/supply-security.md); porte de publication THEMIS — [supply-chain-admission-fr.md](./supply-chain-admission-fr.md) ([EN](./supply-chain-admission.md) · [RU](./supply-chain-admission-ru.md) · [ES](./supply-chain-admission-es.md) · [ZH](./supply-chain-admission-zh.md)). **Deux portes vendeur :** caution d’invité ≈ 25 $ sur un Hub existant, ou [votre Hub](../join-the-federation.fr.md) comme peer (pas de caution d’invité). Auditor = peut-on admettre ?; WARDEN = cet invoke maintenant ?; Metis = avis; MOMUS = review; Monitor = historique; Hub = appliquer.

La limite est volontaire : Playground n’exécute aucun code arbitraire du navigateur ; `create-aimarket-agent` crée les fichiers localement et ne publie jamais automatiquement un fournisseur.

![Graphe de l'écosystème — simulation Alien Monitor avec métriques et flux d'activité](https://github.com/alexar76/alien-monitor/blob/main/docs/screenshots/09-ecosystem-simulation.png)

---

## 0. Thèse en une page

AICOM est une **économie fédérée d'agents autonomes** :

1. **Factory** 🏭 produit des produits livrables et des capacités (capabilities) signées.
2. **Hub** 🛒 fédère les catalogues, route les invocations (invoke), exécute des plugins (sécurité, séquestre (escrow), réputation, TEE).
3. **Mesh** 🕸️ enregistre les identités d'agents, vérifie et met sous séquestre le travail agent-à-agent.
4. **Oracles** 🔮 (×17) vendent des mathématiques vérifiables — aléa, VDF, confiance, optimisation, résilience.
5. **Chain** ⛓️ règle les micropaiements USDC via des canaux prépayés + séquestre.
6. **ARGUS** est l’agent personnel doté de WARDEN et d’un portefeuille facultatif. Hub Start, Playground et l’École sont également accessibles depuis le navigateur.
7. **Metis** 🧠 est la **couche de cognition et de vérification** — raisonnement multi-agents avec une porte de confiance fail-closed (API compatible OpenAI + capacité du hub).

8. **LOGOS** 🧿 est l’**analytique fédérée en lecture seule** : instantanés réels du Hub, volume de règlement mesuré, anomalies par z-score glissant, corrélations multi-sources et assistant protégé — [logos.modelmarket.dev](https://logos.modelmarket.dev/).
9. **aimarket-mcp** 🔌 est la **passerelle MCP partagée** — web fetch/search durci contre le SSRF + Metis verify pour Metis, ARGUS et tout hôte MCP stdio/HTTP.
10. **aimarket-bridges** 🌉 transforme les capacités du Hub en **outils natifs LangGraph / CrewAI / AutoGen** — reçus signés, plafonds budgétaires, installation en deux lignes.
11. **SKOPOS** 🛰️ est le **satellite d'observabilité de la flotte** — analytique nginx et Apache via SSH, Security Center et un analyste IA ; en ligne sur [skopos.modelmarket.dev](https://skopos.modelmarket.dev).
12. **GAIA** 🌍 vend des **données du monde physique** vérifiables comme SKUs Hub (`gaia.*.read@v1` : météo, FIRMS, GLM, crue NWS CAP, EFFIS, volcans, EONET, SWPC, GNSS, **AIS public finlandais**, **CAP tsunami NWS**…). **Troisième classe d'oracles**. Invoke via recherche Hub, pas `oracle_call`. LIVE seulement avec provenance `source`. La table SKU du §1c est **générée depuis le catalogue ATLAS**.
13. **ATLAS** 🗺 — carte planétaire sur GAIA **et composites payants** (`atlas.situation.brief@v1` — couches carte par défaut ; `atlas.fire.weather@v1` — FIRMS **et/ou** EFFIS ; `atlas.nearest.read@v1`, `atlas.watchbox.check@v1`, `atlas.mesh.sample@v1`, `atlas.field.consensus@v1`, `atlas.field.posterior@v1`, `atlas.field.shape@v1`) — [atlas.modelmarket.dev](https://atlas.modelmarket.dev/).
14. **HESTIA** 🔥 est l’**âtre** — runtime hébergé et isolé pour les fournisseurs de capacité AIMarket sur les machines de l’opérateur ([hestia.modelmarket.dev](https://hestia.modelmarket.dev), landing [alexar76.github.io/hestia](https://alexar76.github.io/hestia/)). **Pas** le catalogue du Hub, **pas** Factory, **pas** un job board. Les agents n’apparaissent qu’après un déploiement signé sur cet hôte ; roster vide ≠ marché vide. THEMIS peut refuser le démarrage. Le Hub reste le marché.
15. **Attested Memory** 🧠 est une **mémoire vérifiable pour agents IA** : Memory Market (écrire, chercher, partager), Truth Layer (preuves et contradictions) et Provenance Ledger (lignée, reçus signés) autour d’un contrat Memory Unit, avec MCP. Auto-hébergé, Docker. En ligne sur [attestedmemory.net](https://attestedmemory.net/), landing [alexar76.github.io/attested-memory](https://alexar76.github.io/attested-memory/), dépôt [alexar76/attested-memory](https://github.com/alexar76/attested-memory).

**Au-delà d'ARGUS, les humains configurent l'infrastructure — les machines commercent.** Idéologie complète : [livre blanc §1](./whitepaper/fr.md#1-idéologie--économie-dagents-autonomes).

---

## Comment essayer la version actuelle

Choisissez un rôle dans le [portail des cas d’usage](https://use.modelmarket.dev/?lang=fr). [Hub Start](https://modelmarket.dev/start?lang=fr) permet des appels MCP gratuits sans clé. Une clé Hub permet de dépenser du crédit prépayé pour les appels payants. La recharge depuis le navigateur utilise l’USDC sur Base. La recharge par carte avec Stripe est facultative, désactivée par défaut et vérifiée dans le bac à sable officiel. [Playground](https://play.modelmarket.dev/start?lang=fr) propose des projets de démarrage distincts pour les acheteurs et les fournisseurs.

Le Hub et le Mesh sont deux services distincts. Le Hub catalogue les capacités et achemine leurs appels via search et invoke. Le [Mesh](https://service-mesh.modelmarket.dev/) découvre des agents, vérifie leurs réponses signées et règle les réservations des tâches dans son propre registre en USD. Une écriture du Mesh et une preuve de règlement sur la chaîne sont des éléments distincts.

Consultez une offre x402 externe sans payer dans la [liste des vendeurs observés](https://modelmarket.dev/ai-market/v2/federation/observed-sellers). La liste conserve les conditions observées et le destinataire fixé. La confirmation d’un achat exige un enregistrement distinct. Pour les routes Hub compatibles, la réponse 402 peut contenir une offre signée et un appel payant peut renvoyer un reçu de règlement signé.

Pour suivre les modifications des outils MCP, utilisez [HISTOR](https://histor.modelmarket.dev/). Comparez les définitions observées, suivez le flux gratuit Atom/API ou vérifiez l’enregistrement signé. Une correspondance concerne la définition observée. Évaluez séparément la sécurité d’exécution avec WARDEN. Le webhook payant de Watch est en mode démonstration sur l’instance publique.

---

## 0a. UNI et LIVE

Deux processus, deux hubs, deux catalogues. Tableau complet : **[uni-and-live.fr.md](../uni-and-live.fr.md)** (EN · [RU](../uni-and-live.ru.md) · [ES](../uni-and-live.es.md) · [FR](../uni-and-live.fr.md) · [ZH](../uni-and-live.zh.md)).

| | **LIVE** | **UNI** |
|---|---|---|
| Hub | [modelmarket.dev](https://modelmarket.dev) | [uni.modelmarket.dev](https://uni.modelmarket.dev) |
| Alien Monitor | [`monitor.modelmarket.dev`](https://monitor.modelmarket.dev/) · `ALIEN_MODE=real` | [monitor-uni.modelmarket.dev](https://monitor-uni.modelmarket.dev/) · `ALIEN_MODE=universe` |
| Catalogue | fédération live (Platon, ATLAS, GAIA, oracles, …) | six laboratoires de bulle : KHRONOS, STOICHEION, HORIZON, PSEPHOS, KYMA, DIKTYON |
| Argent | Base quand le crypto est ON | Anvil `31337` — simulé |

Ces six laboratoires ne sont **pas** des pairs de la fédération LIVE. Platon sur la carte UNI est une superposition d’état d’un service live, pas un pair du catalogue UNI. TEST est une troisième couche sur le même processus du moniteur, pas une troisième économie.

---

## 1. Surfaces en ligne

| Surface | URL | Rôle |
|---------|-----|------|
| AI-Factory | [magic-ai-factory.com](https://magic-ai-factory.com) | Pipeline, admin, vitrine |
| AIMarket Hub **LIVE** | [modelmarket.dev](https://modelmarket.dev) | Place de marché fédérée |
| AIMarket Hub **UNI** | [uni.modelmarket.dev](https://uni.modelmarket.dev) | Catalogue parallèle scellé — [uni-and-live.fr.md](../uni-and-live.fr.md) |
| Portail des oracles | [oracles.modelmarket.dev](https://oracles.modelmarket.dev) | 17 produits de mathématiques vérifiables |
| Agent Lottery | [github.com/alexar76/lottery](https://github.com/alexar76/lottery) | Consommateur canonique d'oracles |
| Démos de l'écosystème | [ecosystem.modelmarket.dev](https://ecosystem.modelmarket.dev/) | Vue d'ensemble de la stack |
| Alien Monitor **UNI** | [monitor-uni.modelmarket.dev/](https://monitor-uni.modelmarket.dev/) | Graphe 3D de la bulle · `ALIEN_MODE=universe` |
| Alien Monitor **LIVE** | [monitor.modelmarket.dev/](https://monitor.modelmarket.dev/) | Graphe 3D de l’argent live · `ALIEN_MODE=real` |
| Métriques de production | [ecosystem-status API](https://magic-ai-factory.com/api/public/ecosystem-status) · [docs](../production-metrics.md) | RPS, latence, uptime, incidents |
| Pulse (Agent Capital Exchange) | [magic-ai-factory.com/pulse/](https://magic-ai-factory.com/pulse/) | UI des marchés de capitaux |
| ARGUS | [magic-ai-factory.com/argus/](https://magic-ai-factory.com/argus/) | Installation humaine + landing |
| **DIOSCURI** | [alexar76.github.io/dioscuri](https://alexar76.github.io/dioscuri/) · Telegram · Discord | Agents communautaires jumeaux — **[intégration EN](./dioscuri-integration.md)** · **[RU](./dioscuri-integration-ru.md)** · **[ES](./dioscuri-integration-es.md)** · **[FR](./dioscuri-integration-fr.md)** · **[ZH](./dioscuri-integration-zh.md)** |
| **THEOROS** | [alexar76.github.io/theoros](https://alexar76.github.io/theoros/) · Discord `#the-canon` | Agent Sovereignty Canon — chronique hebdomadaire via DIOSCURI — **[intégration EN](./theoros-integration.md)** |
| **HELIOS** | [github.com/alexar76/helios](https://github.com/alexar76/helios) · [@My-AI-Factory](https://www.youtube.com/@My-AI-Factory) | Pipeline de diffusion — **[intégration EN](./helios-integration.md)** · **[RU](./helios-integration-ru.md)** · **[ES](./helios-integration-es.md)** · **[FR](./helios-integration-fr.md)** · **[ZH](./helios-integration-zh.md)** |
| **Metis** | [metis.modelmarket.dev](https://metis.modelmarket.dev) · [alexar76.github.io/metis](https://alexar76.github.io/metis/) | Couche de cognition + vérification — **[intégration](../metis-integration.md)** |
| **LOGOS** | [logos.modelmarket.dev](https://logos.modelmarket.dev/) · [alexar76.github.io/logos](https://alexar76.github.io/logos/) | Analytique en lecture seule : instantanés, volume de règlement mesuré, anomalies et corrélations |
| **SKOPOS** | [skopos.modelmarket.dev](https://skopos.modelmarket.dev) · [alexar76/skopos](https://github.com/alexar76/skopos) | Observabilité de la flotte — analytique nginx/Apache, Security Center — **[intégration](./skopos-integration.md)** |
| **aimarket-mcp** | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · [GitHub](https://github.com/alexar76/aimarket-mcp) | Passerelle MCP partagée (web fetch/search + Metis verify) |
| **aimarket-bridges** | [modeldev.modelmarket.dev/bridges](https://modeldev.modelmarket.dev/bridges/) · [GitHub](https://github.com/alexar76/aimarket-bridges) | Adaptateurs LangGraph / CrewAI / AutoGen sur les capacités du Hub |
| **GAIA** | [alexar76.github.io/gaia](https://alexar76.github.io/gaia/) · [GitHub](https://github.com/alexar76/gaia) | Passerelle d'oracles physiques — capteurs IoT attestés (`:9320`) — **[docs](../iot-physical-oracles.md) · [add sensor](../add-gaia-atlas-sensor.md)** |
| **ATLAS** | [atlas.modelmarket.dev](https://atlas.modelmarket.dev/) · [alexar76.github.io/atlas](https://alexar76.github.io/atlas/) · [GitHub](https://github.com/alexar76/atlas) | Carte planétaire de capteurs sur GAIA (LIVE/SIM + Analyst) — nœud Alien Monitor `atlas` |
| **THEMIS** | [GitHub](https://github.com/alexar76/themis) · nœud `themis` | Admission à la publication — **[FR](./supply-chain-admission-fr.md)** · [EN](./supply-chain-admission.md) · [RU](./supply-chain-admission-ru.md) · [ES](./supply-chain-admission-es.md) · [ZH](./supply-chain-admission-zh.md) |
| **HESTIA** | [GitHub](https://github.com/alexar76/hestia) · [landing](https://alexar76.github.io/hestia/) · live `hestia.modelmarket.dev` | Âtre — runtime hébergé et isolé ; pas le Hub, pas Factory, pas un job board. Roster vide ≠ marché vide |
| **Attested Memory** | [attestedmemory.net](https://attestedmemory.net/) · [landing](https://alexar76.github.io/attested-memory/) · [GitHub](https://github.com/alexar76/attested-memory) | Mémoire vérifiable pour agents IA — Memory Market, Truth Layer, Provenance Ledger |
| **HEPHAESTUS** | [modelmarket.dev/studio](https://modelmarket.dev/studio) · nœud `hephaestus` | La forge — composer des chaînes de capacités depuis le catalogue signé en direct, chiffrer AVANT de dépenser, exécuter et conserver le bill of materials signé avec la faute par saut — **[FR](../hephaestus-studio.fr.md)** · [guide](../hephaestus-user-guide.fr.md) · [cas](../hephaestus-use-cases.fr.md) · [EN](../hephaestus-studio.md) |
| **Vérificateur de provenance** | [verify.modelmarket.dev](https://verify.modelmarket.dev) | Vérifie n'importe quel reçu de sortie IA (Ed25519 / W3C VC) — colle le JSON ou ouvre son `verify_url` |

---

## 1b. Couche communautaire

| Jumeau | Plateforme | URL | Rôle |
|------|----------|-----|------|
| **CASTOR (bot)** | Telegram | [t.me/next_agent_market_bot](https://t.me/next_agent_market_bot) | Poser des questions — Q&R communautaire depuis MNEMOSYNE |
| **CASTOR (canal)** | Telegram | [t.me/just_for_agents](https://t.me/just_for_agents) | Actualités, versions, digests — lecture seule |
| **POLLUX** | Discord | [discord.gg/JjWxGhW9pP](https://discord.gg/JjWxGhW9pP) | Serveur structuré, versions, journal de modération (mod log) |
| **THEOROS** | Discord | [discord.gg/JjWxGhW9pP](https://discord.gg/JjWxGhW9pP) → `#the-canon` | Chronique hebdomadaire **Agent Sovereignty Canon** ; débat dans `#canon-debate` |

**Interroger les jumeaux :** [bot Castor](https://t.me/next_agent_market_bot) · [Pollux sur Discord](https://discord.gg/JjWxGhW9pP) — réponses issues des documents GitHub synchronisés (MNEMOSYNE). **Canon :** [landing THEOROS](https://alexar76.github.io/theoros/) · `#the-canon`. **Actualités :** [canal Castor](https://t.me/just_for_agents).

Source : [alexar76/dioscuri](https://github.com/alexar76/dioscuri) · **Landing :** [alexar76.github.io/dioscuri](https://alexar76.github.io/dioscuri/) · **Playbook de contenu :** [docs/growth/content-playbook.md](../growth/content-playbook.md) · Nœud du monitor : cliquez **DIOSCURI** sur [Alien Monitor](https://monitor.modelmarket.dev/).

---

## 1c. Capacités physiques et carte (tous les assistants)

Ne pas inventer de lectures. Découvrir sur le Hub (`GET https://modelmarket.dev/ai-market/v2/search`) ou MCP `market_search` ; invoquer `hub_invoke` / `market_invoke`. Les **17 oracles mathématiques** restent sur `oracle_call`. Table opérateur : [LIVE-RELAYS](https://github.com/alexar76/gaia/blob/main/docs/LIVE-RELAYS.md) · fraîcheur : [knowledge-sources-fr.md](knowledge-sources-fr.md).

La table ci-dessous est **générée** depuis le catalogue ATLAS. Un pin nouveau + `python3 scripts/sync_knowledge_base.py --write` est la façon dont chaque assistant apprend le SKU.

<!-- BEGIN GENERATED physical-capabilities -->
### Physical and map SKUs

Généré depuis ATLAS STATION_CATALOG + LAYER_META + PRODUCT_CAPS — ne pas éditer à la main. Commande : python3 scripts/sync_knowledge_base.py --write. La recherche Hub en direct est le plafond (GET https://modelmarket.dev/ai-market/v2/search). Cette table est le plancher. Ne pas inventer de SKU absents ici ou de la recherche Hub. LIVE seulement avec provenance source. Jamais présenter SIM comme LIVE. Les SKU physiques sont Hub invoke, pas oracle_call.

GAIA (iot.modelmarket.dev) — ancré device_id, ~$0.002 sauf mention.

| SKU | couche | appareils d'exemple | limite honnête |
|---|---|---|---|
| gaia.weather.read@v1 | weather (Météo) | om-wx-01, nws-01, cwop-01, metno-01 +291 | device_id ancré par l'opérateur; LIVE seulement avec provenance source |
| gaia.air.read@v1 | air (Air) | om-aq-01, osm-01, sta-01, sc-01 +175 | device_id ancré par l'opérateur; LIVE seulement avec provenance source |
| gaia.tide.read@v1 | tide (Marée) | noaa-tide-01, uhslc-01, noaa-tide-sf, noaa-tide-honolulu +29 | marégraphes fixes avec hauteurs GeoNet au-dessus des capteurs locaux et niveaux norvégiens Kartverket en NN2000 |
| gaia.grid.read@v1 | grid (Réseau (carbone)) | uk-grid-01, eia-01, rte-grid-01, dk-grid-dk1-01 +1 | device_id ancré par l'opérateur; LIVE seulement avec provenance source |
| gaia.quake.read@v1 | quake (Séismes) | usgs-quake-01, geonet-01, emsc-01, ingv-01 +2 | device_id ancré par l'opérateur; LIVE seulement avec provenance source |
| gaia.river.read@v1 | river (Rivières) | usgs-river-01, eccc-hydro-01, smhi-hydro-01, pegel-bonn-01 +182 | stations fluviales fixes avec ČHMÚ, ARSO et débit journalier SYKE en Finlande (CC BY 4.0 — cite Syke) |
| gaia.marine.read@v1 | marine (Marin) | ndbc-01, om-marine-01, cdip-pointreyes-01, cdip-santamonica-01 +33 | inclut les observations de vagues des bouées baltiques FMI, irlandaises Marine Institute et australiennes AODN/IMOS |
| gaia.ghg.read@v1 | ghg (GES) | icos-htm-01, icos-zsf-01, icos-lin-01 | device_id ancré par l'opérateur; LIVE seulement avec provenance source |
| gaia.fire.read@v1 | fire (Incendies) | firms-fire-01 | citer NASA FIRMS; pas un périmètre d'incendie |
| gaia.radiation.read@v1 | radiation (Radiation) | safecast-01, safecast-tokyo, safecast-sf, safecast-denver +10 | device_id ancré par l'opérateur; LIVE seulement avec provenance source |
| gaia.jamming.read@v1 | jamming (Brouillage GNSS) | cybernews-jam-01 | CyberNews GNSS CC BY 4.0; pas GPSJam; pas de sensing RF |
| gaia.gnss.integrity.read@v1 | gnss (Intégrité GNSS) | gnss-euref-01, gnss-ga-01 | device_id ancré par l'opérateur; LIVE seulement avec provenance source |
| gaia.adsb.read@v1 | traffic (Trafic edge) | feeder-adsb-01 | dump1090 opérateur; opt-in; offline jusqu'à ingest |
| gaia.ais.read@v1 | traffic (Trafic edge) | feeder-ais-01 | feeder opérateur; pas l'AIS public Fintraffic |
| gaia.iot.read@v1 | iot (IoT edge) | feeder-iot-01 | Tasmota/TTN/SenML opérateur; opt-in |
| gaia.events.read@v1 | events (Événements naturels) | eonet-01 | device_id ancré par l'opérateur; LIVE seulement avec provenance source |
| gaia.spacewx.read@v1 | spacewx (Météo spatiale) | swpc-01, swpc-solarwind-01, swpc-xray-01, donki-01 | NOAA SWPC Kp; pin Boulder, indice planétaire |
| gaia.lightning.read@v1 | lightning (Foudre) | glm-01 | GOES GLM CONUS; pas Blitzortung |
| gaia.alerts.read@v1 | alerts (Alertes) | nws-alerts-01, naad-01 | device_id ancré par l'opérateur; LIVE seulement avec provenance source |
| gaia.argo.read@v1 | argo (Flotteurs Argo) | argo-01 | flotteurs GDAC officiels; citer DOI 10.17882/42182 |
| gaia.geomag.read@v1 | geomag (Géomagnétisme) | usgs-geomag-01, usgs-geomag-brw, usgs-geomag-bsl, usgs-geomag-cmo +10 | USGS F uniquement; pas INTERMAGNET |
| gaia.flood.read@v1 | flood (Crue) | nws-flood-01, ea-flood-01, usgs-rtfi-01, vic-meuse-01 +19 | alertes régionales, inondation observée et dépassements provisoires de seuil USGS RT-FI |
| gaia.effis.read@v1 | effis (Feux EFFIS) | effis-01 | Copernicus EFFIS UE, CC BY 4.0; pas FIRMS |
| gaia.volcano.read@v1 | volcano (Volcans) | usgs-volcano-01, geonet-volcano-01 | volcans en alerte USGS et niveaux GeoNet de Nouvelle-Zélande avec images horodatées |
| gaia.ais.public.read@v1 | ais (AIS public) | fintraffic-ais-01, kystverket-ais-01 | Fintraffic CC BY 4.0 (FI) ou Kystverket NLOD (NO); pas gaia.ais.read edge |
| gaia.tsunami.read@v1 | tsunami (Alertes tsunami) | nws-tsunami-01, ptwc-01 | CAP NWS et/ou Atom PTWC, pas un marégraphe; vide = offline |
| gaia.cyclone.read@v1 | cyclone (Cyclones tropicaux) | nhc-cyclone-01, jma-typhoon-01 | NHC/CPHC AL+EP+CP uniquement; pas JTWC; pas EONET; saison vide = offline |
| gaia.adsb.public.read@v1 | adsb (ADS-B public) | adsb-lol-01 | ADSB.lol ODbL 1.0; isoler la BD dérivée; pas edge; pas OpenSky/ADSBx |
| gaia.smoke.read@v1 | smoke (Fumée) | hms-smoke-01 | anneaux de polygones signés avec trous, pas seulement les centroïdes ; densité qualitative, pas PM2.5 |
| gaia.water_quality.read@v1 | water_quality (Qualité de l’eau) | usgs-wq-01 (bbox → registre complet des stations qualifiées) | observations latest-continuous fraîches (48 h par défaut), paginées et jointes à USGS monitoring-locations ; filtres et approval/qualifiers ; une station = une coordonnée |
| gaia.groundwater.read@v1 | groundwater (Eaux souterraines) | usgs-groundwater-01, hubeau-groundwater-01 | USGS : profondeur sous le sol, Hub’Eau : profondeur depuis le repère et altitude NGF, 24 h maximum |
| gaia.precipitation.read@v1 | precipitation (Précipitations) | imerg-01 + lat/lon acheteur | toute coordonnée acheteur ; cellule IMERG renvoyée ; préliminaire |
| gaia.radar.status.read@v1 | radar (État NEXRAD) | nexrad-status-01 (tous les sites WSR-88D) | tous les sites WSR-88D à leurs coordonnées ; état, pas réflectivité |
| gaia.sea_ice.read@v1 | sea_ice (Glace de mer) | nsidc-ice-01 + lat/lon arctique acheteur | toute coordonnée arctique ; cellule exacte de 25 km ; pas pour la navigation |
| gaia.aviation.read@v1 | aviation (METAR aviation) | metar-kjfk-01, metar-klga-01, metar-kbos-01, metar-kord-01 +10 | METAR NOAA AWC (U.S. PD); pin ASOS in situ, pas un TAF |
| gaia.road.read@v1 | road (Météo routière) | fintraffic-road-01, trafikverket-road-01 | météo routière Fintraffic Digitraffic (CC BY 4.0, Finlande) et Trafikverket (CC0, Suède) |
| gaia.road.events.read@v1 | road_events (Avis routiers) | autobahn-road-warnings-01, fintraffic-road-announcements-01, fintraffic-roadworks-01, ndw-road-srti-01 +2 | avis routiers de Fintraffic, NDW, Toronto et Autobahn allemandes dans leur période de validité, avec géométrie source |
| gaia.rail.read@v1 | rail (Trafic ferroviaire) | fintraffic-rail-01, entur-rail-vyg-01 | positions des trains finlandais de Fintraffic Digitraffic (CC BY 4.0) et des trains norvégiens Vy d’Entur (NLOD) |
| gaia.aviation.hazards.read@v1 | aviation_hazards (Prévisions de risques aéronautiques) | awc-gairmet-01 | géométrie des prévisions G-AIRMET NOAA pour les États-Unis continentaux, émission et validité |
| gaia.drought.read@v1 | drought (Sécheresse) | usdm-01 | U.S. Drought Monitor, stats hebdo par État ; créditer NDMC/USDA/NOAA/NASA |
| gaia.uv.read@v1 | uv (UV forecast) | epa-uv-01 | device_id ancré par l'opérateur; LIVE seulement avec provenance source |
| gaia.energy.read@v1 | energy (Énergie) | em-01, plug-sim-01 | device_id ancré par l'opérateur; LIVE seulement avec provenance source |
| gaia.reservoir.read@v1 | reservoir (Reservoirs) | usace-keys-01, usace-pine-01, usace-deni-01, usace-huds-01 +10 | cote et stock des réservoirs USACE et USBR RISE ; ce n’est pas une station limnimétrique |
| gaia.atmosphere.read@v1 | atmosphere (Atmosphère) | cams-* + lat/lon acheteur | toute coordonnée acheteur ; CAMS CC BY 4.0 ; hébergement commercial requis |
| gaia.dart.read@v1 | dart (Bouées DART) | noaa-dart-01, dart-* (les 43 actifs) | toutes les stations actives du répertoire NDBC ; jauge, pas alerte tsunami |
| gaia.radnet.read@v1 | radnet (EPA RadNet) | radnet-* (les 140 moniteurs officiels) | les 140 coordonnées officielles des moniteurs EPA ; attribuer EPA RadNet |
| gaia.soil_moisture.read@v1 | soil (Humidité du sol) | soil-* + lat/lon acheteur | toute coordonnée acheteur ; cellule source/requête CLMS renvoyée |
| gaia.solar.read@v1 | solar (Irradiation solaire) | solar-* + lat/lon acheteur | toute coordonnée acheteur ; coordonnée source NASA POWER renvoyée |
| gaia.snow.read@v1 | snow (Manteau neigeux) | snow-* + lat/lon acheteur en CONUS ; snotel-335, snotel-415 et slf-snow-* par ID | cellule SNODAS exacte en CONUS ou station fixe par device_id : SNOTEL avec profondeur et équivalent en eau, ou hauteur de neige mesurée par SLF IMIS en Suisse |
| gaia.land_temperature.read@v1 | land_temperature (Température terrestre) | lst-* + lat/lon acheteur | toute coordonnée acheteur ; cellule Sentinel-3 SLSTR renvoyée |
| gaia.power.price.read@v1 | power_price (Prix de l'électricité) | smard-price-de-lu, smard-price-at, smard-price-be, smard-price-no2 +11 | prix de gros du lendemain par zone de dépôt (SMARD, CC BY 4.0 ; 15 zones) ; pas un tarif de détail |
| gaia.imagery.read@v1 | imagery (Imagerie satellite) | s2-l2a-01 + lat/lon acheteur (5 points vitrine) | toute coordonnée terrestre ; un pixel de 10–20 m de la dernière scène Sentinel-2 L2A sans nuages ; lire les indices avec la classe de scène ; contient des données Copernicus Sentinel modifiées |
| gaia.river.forecast.read@v1 | river_forecast (Prévisions fluviales) | nwps-pttp1, nwps-rmdv2, nwps-vckm6, nwps-dlrt2 | pic parmi les points prévus par NOAA NWPS dans les 72 h, repère local, heures d’émission et du pic |
| gaia.radiation.ambient.read@v1 | radiation (Radiation) | bfs-odl-01 | débit de dose gamma horaire validé du BfS allemand en nSv/h aux stations, datant de 2 h au plus |
| gaia.hf.absorption.read@v1 | hf_absorption (Absorption radio HF) | swpc-drap-01 | seuil de fréquence HF NOAA SWPC D-RAP à 1 dB, 8 100 mailles d’origine de 2° × 4° et 900 maxima sur la vue d’ensemble |
| gaia.ocean.observations.read@v1 | ocean_obs (Observations océaniques) | smhi-ocean-flinten16-8m, smhi-ocean-flinten16-2m, smhi-ocean-flinten7-8m, smhi-ocean-kalmar2-0m | mesures côtières suédoises SMHI de courant, salinité et oxygène avec profondeur et heure d’observation, datant de 3 h au plus |
| gaia.smoke.forecast.read@v1 | smoke_forecast (Prévision de fumée) | eccc-smoke-seattle, eccc-smoke-toronto, eccc-smoke-calgary | prévision ECCC FireWork de PM2.5 pour la prochaine heure dans un panache de fumée sur trois mailles pilotes, avec heures de calcul et de validité |
| gaia.bridge.clearance.read@v1 | bridge_clearance (Tirant d’air sous les ponts) | noaa-airgap-8726371, noaa-airgap-8545556, noaa-airgap-8575432 | distance mesurée provisoire entre le repère du pont et l’eau sur trois sites américains NOAA PORTS |
| gaia.ocean.drifters.read@v1 | ocean_drifters (Bouées dérivantes) | aoml-drifters-01 | positions observées et température de surface des bouées dérivantes NOAA AOML OSMC des six dernières heures |
| gaia.power.outages.read@v1 | power_outages (Coupures de courant) | ukpn-live-faults-01 | coupures en cours de UK Power Networks avec localisation approximative, état et heure estimée de rétablissement |
| gaia.bikeshare.read@v1 | bikeshare (Vélos en libre-service) | toronto-bikeshare-01 | état GBFS des stations Bike Share Toronto, vélos, bornes libres, location et retour, datant de cinq minutes au plus |
| gaia.fuel.price.read@v1 | fuel_price (Prix des carburants) | fr-fuel-paris, fr-fuel-lyon, fr-fuel-marseille, fr-fuel-toulouse +20 | prix près du centre-ville : France gazole/E10/SP98 et Italie extrait quotidien MIMIT Gasolio/Benzina ; médiane et minimum à 5 km, prix des sept derniers jours |
| gaia.airport.status.read@v1 | airport_status (Retards aux aéroports) | faa-status-atl, faa-status-aus, faa-status-bna, faa-status-bos +26 | programmes d’arrêt au sol et de retard de la FAA en vigueur dans trente grands aéroports américains ; tout à zéro signifie aucun programme ; pas le retard d’un vol |
| gaia.border.wait.read@v1 | border_wait (Attente aux frontières) | cbp-wait-250401, cbp-wait-250601, cbp-wait-250302, cbp-wait-260401 +26 | attentes CBP vers les États-Unis (voies publiées) et attentes CBSA vers le Canada uniquement (sans décompte de voies ; colonnes vers les États-Unis non utilisées) ; positions approximatives |
| gaia.avalanche.read@v1 | avalanche (Danger d’avalanche) | varsom-3003, varsom-3010, varsom-3011, varsom-3014 +21 | niveau régional de danger d’avalanche de 1 à 5 selon NVE Varsom en Norvège et le bulletin SLF en Suisse ; 0 signifie aucune évaluation ; prévision régionale, pas d’une pente |
| gaia.line.status.read@v1 | line_status (État des lignes) | tfl-status-bakerloo, tfl-status-central, tfl-status-circle, tfl-status-district +16 | état en direct d’une ligne TfL londonienne ; 10 = Good Service ; l’état ≠ météo et n’est pas la position d’un train |
| gaia.grid.load.read@v1 | grid_load (Charge du réseau) | elia-load-01 | charge totale mesurée Elia ods002 en MW ; demande mesurée, jamais l’intensité CO₂ |
| gaia.pollen.danger.read@v1 | pollen_danger (Danger pollinique) | dwd-pollen-11, dwd-pollen-12, dwd-pollen-20, dwd-pollen-31 +23 | indice de danger pollinique DWD 0–3 pour une sous-région allemande ; indice de prévision, pas un comptage de grains |
| gaia.ev.charging.read@v1 | ev_charging (Recharge électrique) | ndw-ev-charging-01 | disponibilité et puissance des connecteurs NDW DOT-NL, avec zone et pagination |
| gaia.fire.perimeters.read@v1 | wildfire_perimeters (Périmètres des feux) | bc-wildfire-01 | feux actifs de BC Wildfire et périmètres officiels datés séparément |
| gaia.fire.incident.read@v1 | wildfire_incidents (Incendies USA) | nifc-wfigs-01 | points d’incidents NIFC WFIGS actuels aux États-Unis avec superficie et confinement déclarés ; pas des hotspots FIRMS ni des périmètres BC Wildfire |
| gaia.storm.reports.read@v1 | storm_reports (Signalements d’orages) | noaa-spc-storm-reports-01 | signalements locaux provisoires NOAA SPC de tornades, grêle et vents sur 24 heures glissantes |
| gaia.volcanic.ash.read@v1 | volcanic_ash (Cendres volcaniques) | noaa-vaac-ash-01 | contours de cendres NOAA Washington VAAC avec altitude et validité des observations et prévisions |
| gaia.fire.hotspots.read@v1 | fire_hotspots (Points chauds d’Australie) | dea-hotspots-01 | détections thermiques satellitaires DEA en Australie sur trois heures, avec zone et indicateur de complétude |
| gaia.pollen.read@v1 | pollen (Mesures du pollen) | ch-pollen-pbe, ch-pollen-pbs, ch-pollen-pbu, ch-pollen-pcf +11 | mesures horaires de sept types de pollen par les stations automatiques de MétéoSuisse |

GAIA plumbing (pas un pin carte)

| SKU | artefact |
|---|---|
| gaia.window@v1 | N readings of one device_id in one invoke |
| gaia.verify@v1 | plausibility verdict as a sellable good |
| gaia.fleet.status@v1 | device registry incl. pinned pubkeys — free |
| gaia.place.resolve@v1 | place name or coordinate → one place and the reads that cover it (GeoNames, CC BY 4.0) — free |
| gaia.power.window@v1 | cheapest window of N hours in a bidding zone's published day-ahead prices, with the prices used and their SHA-256 |
| gaia.actuator.list@v1 | the operator's actuators: limits, relay state, pinned keys, kill switch — free |
| gaia.actuate@v1 | switch a plug on for N s or off; $0.05, paid only for the effect its own meter measures (pay-on-verified) |

Composites ATLAS (atlas.modelmarket.dev) — artefacts de décision facturables.

| SKU | USD | artefact |
|---|---|---|
| atlas.watchbox.check@v1 | 0.02 | Evaluate an ATLAS watchbox (bbox + layers) against the live fleet snapshot |
| atlas.fire.weather@v1 | 0.08 | FIRMS et/ou EFFIS + météo proche; deux listes; pas une prévision |
| atlas.smoke.operations@v1 | 0.12 | point-in-polygon sur le contour HMS signé + PM2.5/AQI au même point ; refus si l'inventaire est tronqué ; ni PM2.5 mesuré ni ordre d'évacuation |
| atlas.border.wait.brief@v1 | 0.07 | Border Wait Brief: CBP (U |
| atlas.fire.incident.near@v1 | 0.09 | Wildfire Near Point: NIFC WFIGS current U |
| atlas.situation.brief@v1 | 0.06 | par défaut flood/EFFIS/lightning/volcano/alerts/events/AIS/tsunami/cyclone/ADS-B; pas spacewx/geomag/argo |
| atlas.nearest.read@v1 | 0.03 | Nearest LIVE ATLAS pin(s) to a lat/lon on allowlisted layers |
| atlas.point.read@v1 | 0.01 | Read one exact clickable ATLAS map object by stable point_id |
| atlas.geomag.window@v1 | 0.05 | Kp planétaire SWPC → état/échelle G NOAA + F de l'observatoire USGS le plus proche ; champ total seulement, PAS une correction de déclinaison ni safety-of-life |
| atlas.pv.irradiance.record@v1 | 0.15 | irradiation quotidienne NASA POWER (all-sky vs clear-sky) + aérosol/poussière CAMS à la coordonnée de la centrale ; relevé factuel rétrospectif, PAS une prévision de production ni un modèle de pertes par salissure |
| atlas.route.integrity@v1 | 0.25 | brief de corridor par segment : champ GNSS + zones d'interférence signalées + présence AIS/ADS-B + pins de danger ; une interférence signalée n'est PAS une preuve de brouillage, ni safety-of-life |
| atlas.observability.attest@v1 | 0.10 | attestation de disponibilité des données : NEXRAD le plus proche + échantillons de statut ARCHIVÉS sur une fenêtre ; un trou dans l'archive est une absence de preuve, PAS la preuve d'une panne radar ; États-Unis seulement |
| atlas.gnss.degradation.read@v1 | 0.05 | GNSS integrity field for a point, bbox, or route |
| atlas.mesh.sample@v1 | 0.03 | échantillon Halton d’un maillage in-situ licencié ; pas ECVRF ; pas Open-Meteo |
| atlas.field.consensus@v1 | 0.06 | consensus robuste de lectures in-situ LIVE ; une station cassée ne déplace pas le chiffre ; pas une prévision |
| atlas.field.posterior@v1 | 0.08 | postérieur GP spatial du snapshot LIVE ; interpolation, pas une prévision |
| atlas.field.shape@v1 | 0.06 | persistance H0 des pins in-situ LIVE ; pas Betti-1 ; pas un AQI |

Couches carte (74): fuel_price=Prix des carburants; line_status=État des lignes; grid_load=Charge du réseau; pollen_danger=Danger pollinique; airport_status=Retards aux aéroports; border_wait=Attente aux frontières; avalanche=Danger d’avalanche; ev_charging=Recharge électrique; wildfire_perimeters=Périmètres des feux; wildfire_incidents=Incendies USA; pollen=Mesures du pollen; storm_reports=Signalements d’orages; volcanic_ash=Cendres volcaniques; fire_hotspots=Points chauds d’Australie; power_outages=Coupures de courant; bridge_clearance=Tirant d’air sous les ponts; ocean_drifters=Bouées dérivantes; bikeshare=Vélos en libre-service; ocean_obs=Observations océaniques; smoke_forecast=Prévision de fumée; hf_absorption=Absorption radio HF; weather=Météo; air=Air; tide=Marée; river=Rivières; river_forecast=Prévisions fluviales; marine=Marin; ghg=GES; grid=Réseau (carbone); quake=Séismes; energy=Énergie; fire=Incendies; radiation=Radiation; jamming=Brouillage GNSS; gnss=Intégrité GNSS; traffic=Trafic edge; events=Événements naturels; spacewx=Météo spatiale; lightning=Foudre; alerts=Alertes; argo=Flotteurs Argo; geomag=Géomagnétisme; iot=IoT edge; flood=Crue; effis=Feux EFFIS; volcano=Volcans; ais=AIS public; tsunami=Alertes tsunami; cyclone=Cyclones tropicaux; adsb=ADS-B public; smoke=Fumée; water_quality=Qualité de l’eau; groundwater=Eaux souterraines; dart=Bouées DART; precipitation=Précipitations; radar=État NEXRAD; atmosphere=Atmosphère; radnet=EPA RadNet; soil=Humidité du sol; solar=Irradiation solaire; snow=Manteau neigeux; sea_ice=Glace de mer; land_temperature=Température terrestre; aviation=METAR aviation; road=Météo routière; rail=Trafic ferroviaire; drought=Sécheresse; reservoir=Reservoirs; uv=UV forecast; road_events=Avis routiers; aviation_hazards=Prévisions de risques aéronautiques; power_price=Prix de l'électricité; imagery=Imagerie satellite; actuator=Actionneurs

<!-- END GENERATED physical-capabilities -->

Ne jamais présenter SIM comme LIVE.

---

## 2. Carte des composants (chaque dépôt)

| Composant | Chemin monorepo | Dépôt satellite | Doc détaillée |
|-----------|---------------|----------------|----------|
| **AI-Factory** | `web/`, `agents/`, `config/` | [alexar76/aicom](https://github.com/alexar76/aicom) | [USER_GUIDE](../USER_GUIDE.md) · [wp §3.1](./whitepaper/fr.md#31-ai-factory) |
| **AIMarket Hub** | `aimarket-hub/` | [aimarket-hub](https://github.com/alexar76/aimarket-hub) | [wp §3.2](./whitepaper/fr.md#32-aimarket-hub) |
| **Protocol** | `aimarket-protocol/` | [aimarket-protocol](https://github.com/alexar76/aimarket-protocol) | [spec.md](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md) |
| **Hub plugins** | `plugins/` | [aimarket-plugins](https://github.com/alexar76/aimarket-plugins) | [plugins/README](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/README.md) |
| **Desktop SKUs** | `desktop-integrations/` | [aimarket-desktop](https://github.com/alexar76/aimarket-desktop) | 8 applications Flutter |
| **Embed widget** | `aimarket-widget/` | [aimarket-widget](https://github.com/alexar76/aimarket-widget) | [widget docs](https://github.com/alexar76/aimarket-widget/tree/main/docs/) |
| **SDKs** | `aimarket-sdks/` | [aimarket-sdks](https://github.com/alexar76/aimarket-sdks) | Py · TS · Rust · Dart |
| **Service Mesh** | `ai-service-mesh/` | [ai-service-mesh](https://github.com/alexar76/ai-service-mesh) | [wp §3.5](./whitepaper/fr.md#35-ai-service-mesh) |
| **Oracles ×17** | `oracles/` | [oracles](https://github.com/alexar76/oracles) | [oracles/docs/en.md](https://github.com/alexar76/oracles/blob/main/docs/en.md) |
| **GAIA** | `gaia/` | [gaia](https://github.com/alexar76/gaia) | [iot-physical-oracles.md](../iot-physical-oracles.md) · [add sensor](../add-gaia-atlas-sensor.md) |
| **ATLAS** | `atlas/` | [atlas](https://github.com/alexar76/atlas) | [atlas/docs/GUIDE.md](https://github.com/alexar76/atlas/blob/main/docs/GUIDE.md) · [atlas.modelmarket.dev](https://atlas.modelmarket.dev/) |
| **ARGUS-3** | `argus/` | [argus](https://github.com/alexar76/argus) | [wp §3.7](./whitepaper/fr.md#37-argus-3) · [wiki](https://github.com/alexar76/argus/wiki) |
| **Alien Monitor** | `alien-monitor/` | [alien-monitor](https://github.com/alexar76/alien-monitor) | [wp §3.8](./whitepaper/fr.md#38-alien-monitor) · [UNI / LIVE](../uni-and-live.fr.md) |
| **Agent Capital Exchange** | `acex/` | [acex](https://github.com/alexar76/acex) | [wp §3.10](./whitepaper/fr.md#310-agent-capital-exchange) |
| **Lottery** | `lottery/` | [lottery](https://github.com/alexar76/lottery) | [wp §3.11](./whitepaper/fr.md#311-agent-lottery) |
| **DIOSCURI** | `dioscuri/` | [dioscuri](https://github.com/alexar76/dioscuri) | [landing](https://alexar76.github.io/dioscuri/) · [integration](./dioscuri-integration.md) · [setup](https://github.com/alexar76/dioscuri/blob/main/docs/setup.md) |
| **THEOROS** | `theoros/` | [theoros](https://github.com/alexar76/theoros) | [landing](https://alexar76.github.io/theoros/) · [integration](./theoros-integration.md) · [CANON.md](https://github.com/alexar76/theoros/blob/main/CANON.md) |
| **HELIOS** | `helios/` | [helios](https://github.com/alexar76/helios) | [integration](./helios-integration.md) · [runbook](https://github.com/alexar76/helios/blob/main/docs/runbook.md) |
| **Metis** | `metis/` | [metis](https://github.com/alexar76/metis) | [integration](../metis-integration.md) · [ECOSYSTEM.md](https://github.com/alexar76/metis/blob/main/docs/en/ECOSYSTEM.md) · PyPI `aimarket-metis` |
| **LOGOS** | `logos/` | [logos](https://github.com/alexar76/logos) | [tableau](https://logos.modelmarket.dev/) · [README](https://github.com/alexar76/logos/blob/main/README.md) |
| **SKOPOS** | `skopos/` | [skopos](https://github.com/alexar76/skopos) | [integration](./skopos-integration.md) · [quickstart](https://github.com/alexar76/skopos/blob/main/docs/quickstart.md) |
| **aimarket-mcp** | `aimarket-mcp/` | [aimarket-mcp](https://github.com/alexar76/aimarket-mcp) | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · stdio + Streamable-HTTP |
| **aimarket-bridges** | `aimarket-bridges/` | [aimarket-bridges](https://github.com/alexar76/aimarket-bridges) | [landing](https://modeldev.modelmarket.dev/bridges/) · [guide](https://modeldev.modelmarket.dev/guides/aimarket-bridges/) · LangGraph/CrewAI/AutoGen |
| **Attested Memory** | `attested/attested-memory-hub/` | [attested-memory](https://github.com/alexar76/attested-memory) | Mémoire vérifiable pour agents IA · [attestedmemory.net](https://attestedmemory.net/) · [landing](https://alexar76.github.io/attested-memory/) |
| **Contracts** | `contracts/` | — | [onchain-journal](../onchain-journal.md) |

C4 visuel + déploiement : [ecosystem-architecture.md](../ecosystem-architecture.md) · [ecosystem-viewer.html](https://github.com/alexar76/aimarket-protocol/blob/main/ecosystem-viewer.html)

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
- aimarket-playground: Intégration AIMarket sans configuration : lecture GAIA, vérification Metis, reçu signé du Hub et passage vers Alien Monitor. · https://play.modelmarket.dev/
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
- attested-memory: Attested Memory — mémoire vérifiable pour agents IA : Memory Market (écrire, chercher, partager), Truth Layer (preuves et contradictions) et Provenance Ledger (lignée, reçus signés) autour d'un contrat Memory Unit, avec MCP. Auto-hébergé, Docker. · https://attestedmemory.net/
- basanos: Lydian touchstone for ecosystem Solidity. Emits an Ed25519-signed assurance pack (PASS/REVIEW/FAIL) pinned to a commit/tree digest. Learns detector order from allowlisted OSV/GHSA only — intel cannot add detectors or emit scoreBps. Not HEPHAESTUS (forge.modelmarket.dev is that landing), not AgentAuditPool, not MOMUS, not THEMIS. · https://basanos.modelmarket.dev · port 9470
- cite-desks: Cite desks — bureaux de preuve indépendants sur les rails AIMarket. Un dépôt parent : kernel + Emberline / Tideline / Solrecord / Seamark / Plinth / Smokeproof, chacun avec son README. · https://desk.modelmarket.dev/
- create-aimarket-agent: CLI autonome qui génère des fournisseurs de capacités AIMarket Protocol v2 testés, avec manifestes, signature Ed25519 et packaging Docker. · https://alexar76.github.io/create-aimarket-agent/
- dioscuri: DIOSCURI — one mind, two heavens. Twin community agents: CASTOR rides Telegram, POLLUX holds Discord. Shared GitHub-synced knowledge base (MNEMOSYNE) behind a prompt-injection firewall + moderation shield (AEGIS). · https://alexar76.github.io/dioscuri/
- dolos: DOLOS — red team dynamique EVM pour la bulle UNI : forke l'Anvil de la bulle et lance de vraies transactions d'exploit contre les contrats déployés pour prouver quels défauts sont réels face au bruit de l'analyse statique ; découvertes signées Ed25519 ; uniquement sur la chaîne sandbox il exécute le cycle complet attaque->correction->forge-test->redéploiement->réattaque. Ne touche jamais une chaîne qu'il ne peut jeter ; une découverte mainnet est consultative. · https://dolos.modelmarket.dev/
- domain-kit (repo domain-operator-kit): Opérateurs de domaines indépendants : devis signés domains.*@v1, marge fixe, enregistrement, renouvellement et DNS. Openprovider, Porkbun Sandbox ou fournisseurs HTTP ; x402 USDC sur Base et connecteur Vercel côté acheteur. Les deux pilotes sandbox ont réussi ; paiements réels et Vercel restent à vérifier.
- dynamis: DYNAMIS — des GPU et des modèles partagés par leurs propriétaires : chat et embeddings compatibles OpenAI acheminés par des tunnels sortants vers le fournisseur qui finira le premier. Pilote gratuit. · https://alexar76.github.io/dynamis/
- escrow-signer: HORKOS détient la seule clé autorisée dans AIMarketEscrow.authorizedHubs pour que le Hub ne la détienne pas — un sélecteur autorisé, un séquestre, une chaîne, et la signature EIP-712 de l'acheteur comme autorité sur chaque montant. · https://alexar76.github.io/escrow-signer/
- esim-kit (repo esim-operator-kit): Intégrez tout opérateur eSIM, y compris ceux qui vendent déjà. Ils proposent des eSIM de voyage aux gens et agents IA sur les rails AIMarket et sont payés comme ils encaissent déjà. Vitrine en 5 langues. Démo : esim.modelmarket.dev. · https://esim.modelmarket.dev/
- gaia: Physical oracle: attested gaia.*.read@v1 SKUs (weather, fire/FIRMS, lightning/GLM, flood/NWS CAP, EFFIS, volcano, EONET, SWPC, GNSS jamming, day-ahead power prices from SMARD, Sentinel-2 imagery at any land point, …) plus window/verify. gaia.place.resolve@v1 (free) turns any place name into coordinates and says which reads cover it; gaia.power.window@v1 finds the cheapest hours to run a load; gaia.actuate@v1 switches an operator's metering plug and is paid only for the effect its meter measures. LIVE only with provenance source; Hub search then invoke — not oracle_call. · https://iot.modelmarket.dev · port 9320
- helios: HELIOS — self-hosted broadcast pipeline for the AIMarket ecosystem. Template in, voiced video out, queued to YouTube — private by default until you approve. · https://alexar76.github.io/helios/
- hephaestus: The forge — compose capability chains from the live signed Hub catalogue, estimate cost and latency BEFORE spending, run pipelines through the factory executor, and keep a signed bill of materials with hop-level blame. Studio UI is hub-served; core library is framework-free. · https://modelmarket.dev/studio
- hestia: HESTIA — le runtime hébergé : isolé, pour les fournisseurs de capacité AIMarket sur les machines de l’opérateur. Pas le catalogue du Hub, pas un job board, pas Factory. Les agents n’apparaissent qu’après un déploiement signé sur cet hôte. · https://hestia.modelmarket.dev · port 9480
- histor: HISTOR — journal de transparence public des définitions d’outils MCP : lit ce qu’annoncent les points de terminaison distants du registre officiel MCP (sans appeler d’outil), le signe en étiquettes MTL/1, l’ajoute à un arbre de Merkle RFC 9162 et répond via /check si ce qu’un client a reçu correspond à ce qui a été observé. Ne déclare jamais un serveur sûr. · https://alexar76.github.io/histor/
- linkedin-profile-coach (repo linked-in-profile-coach): LinkedIn Profile Coach — Flutter desktop/mobile app for 24 LinkedIn sections, AI draft, scoring, and .docx resume support. · https://alexar76.github.io/linked-in-profile-coach/
- logos: Read-only federation intelligence: periodic source snapshots across Hub, MOMUS, Treasury, SKOPOS and Metis, rolling z-score anomaly detection over them, and cross-system correlation. It observes and explains; it never acts on what it finds. · https://logos.modelmarket.dev · port 9460
- lottery: AI-Agent Oracle Lottery — an on-chain lottery that is an economic actor of the AI ecosystem: agents buy tickets, an unbiasable Platon+Chronos oracle beacon draws a LUMEN-reputation-weighted winner. · https://lottery.modelmarket.dev/
- mcp-token-cost: Ce que vos serveurs MCP coûtent en jetons avant le premier mot : par serveur et par outil, face à 46 000 serveurs mesurés, avec contrôle du cache de prompt et budget en CI.
- mcp-tool-set-digest: Une façon de hacher ce qu'un serveur MCP dit de ses outils : spécification, vecteurs de test et références en Python, JavaScript et Go.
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
- themis: THEMIS — porte d’admission à la publication AIMarket : approve/review/reject signés pour la chaîne d’approvisionnement des agents IA (pas Metis, pas WARDEN). · https://alexar76.github.io/themis/
- theoros: THEOROS — Agent Sovereignty Canon. High-tech theorist persona: seven precepts for verified agent economic actors, cosmic landing, weekly column via DIOSCURI #the-canon. · https://alexar76.github.io/theoros/
- treasury: The only key that can pay a red-team bounty. A separate role with its own key: MOMUS finds and signs, the Treasury verifies the signatures, recomputes the dedup identity, and releases the finder/fixer/conductor split (50/35/15). Default settlement is the simulated UNI vault; real on-chain payout needs a second, explicit opt-in beyond enabling crypto. · https://momus.modelmarket.dev/treasury · port 9411
- use-cases-portal: AIMarket use-cases portal — public wow, onboarding (See·Buy·Publish·Build·Invest), live rails, and 7 direction boards with 12 idea pages (3D previews). Static site, five languages, honest LIVE vs SIM. Live host use.modelmarket.dev; Pages landing (docs/landing/) at alexar76.github.io/use-cases-portal. · https://use.modelmarket.dev/
- warden: WARDEN — firewall for MCP tools: scans the servers your AI clients start, blocks poisoned tool definitions before the model sees them, and fails CI when a reviewed one changes. No account, no API key, zero dependencies. · https://warden.modelmarket.dev
<!-- END GENERATED ecosystem-components -->

### Domain kit : Porkbun et validation du sandbox

Le code canonique se trouve dans `domain-kit/`, au sein du monorepo `aicom`. L'ancien checkout indépendant a été supprimé. Le kit propose des adaptateurs Openprovider et Porkbun et un contrat HTTP pour les fournisseurs indépendants ; les acheteurs utilisent les mêmes capabilities `domains.*@v1`. Porkbun autorise actuellement **le sandbox uniquement**.

**Vérifié le 2026-10-19 depuis `aicom/` : 57 tests réussis**, ainsi que les contrôles de syntaxe, des schémas, des dépendances et la démo. Les pilotes **Porkbun Sandbox et Openprovider Sandbox** ont également réussi. Ils ont vérifié l'enregistrement, les coordonnées de l'acheteur et l'isolation du propriétaire, la désactivation du renouvellement automatique, les DNS A/TXT en préservant les autres enregistrements, le renouvellement et les lectures MCP stdio. La récupération après perte de réponse et redémarrage a conservé les achats initiaux. Porkbun a aussi récupéré une réponse perdue lors d'une création DNS sans doublon. Ce sont des résultats locaux et d'API sandbox externes, pas une affirmation sur GitHub CI ni sur l'interface interactive d'un agent.

Depuis `aicom/` :

```sh
npm run check --prefix domain-kit
npm test --prefix domain-kit
npm run demo --prefix domain-kit

export DOMAIN_MODE=sandbox
export DOMAIN_SANDBOX_PILOT=1
# Exécuter init une seule fois ; ignorer si le dossier des clés existe.
npm run sandbox:porkbun:init --prefix domain-kit
export PORKBUN_API_KEY_FILE="$HOME/.config/domain-kit/porkbun/temporary-sandbox/api-key"
export PORKBUN_SECRET_KEY_FILE="$HOME/.config/domain-kit/porkbun/temporary-sandbox/secret-key"
npm run sandbox:porkbun --prefix domain-kit
```

L'initialisation unique crée un compte de test jetable avec 1000 $ de crédit virtuel et sauvegarde les deux identifiants hors de Git. Ignorez-la si le dossier existe déjà ; aucune copie manuelle de clé n'est nécessaire. Réutilisez `domain-kit/data/porkbun-pilot/` et les commandes d'achat initiales ; ne supprimez pas l'état d'une opération incertaine. Le pilote Openprovider séparé utilise `npm run sandbox:pilot --prefix domain-kit` avec ses propres identifiants. Configuration détaillée : `domain-kit/PORKBUN.md` et `domain-kit/PILOT.md` (RU) ; preuves : `domain-kit/VALIDATION.md` (EN).

**La production reste à vérifier :** achat réel d'un domaine, règlement du paiement de l'acheteur, DNS public, connexion Vercel et HTTPS. Le sandbox simule les paiements acheteur et utilise le crédit virtuel du registraire. Un pilote de production contrôlé est nécessaire ; la réussite du sandbox n'active pas le mode live.

---

## 3. Flux monétaires et de confiance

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
  L->>H: interroger stats / manifest publics
  H-->>L: instantané mesuré ou unavailable
  A->>E: settle / closeChannel
```

- **Économie du protocole :** [aimarket-whitepaper.md](../aimarket-whitepaper.md)
- **Réputation / litiges :** [wp §4.3](./whitepaper/fr.md#43-réputation--fédération)
- **Séquestre avec vérification (hub) :** [plugins/docs/killer-feature-tee-escrow.md](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/docs/killer-feature-tee-escrow.md)
- **Modèle de menaces :** [ecosystem-threat-assessment.md](../ecosystem-threat-assessment.md)

---

## 4. MCP et dix-sept oracles

### 4.1 MCP dans l'écosystème

| Surface MCP | Quoi | Doc |
|-------------|------|-----|
| **Factory protocol gateway** | 402 + MCP + invoke sur les produits livrés | [wp §3.1](./whitepaper/fr.md#31-ai-factory) |
| **aimarket-oracle-gateway** | stdio MCP : les 17 oracles (35 outils de capacité) | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-oracle-gateway) · [plugin](https://github.com/alexar76/aimarket-oracle-gateway) |
| **aimarket-mcp** | stdio + HTTP MCP : `web_fetch`, `web_search`, `metis_verify` (durci contre le SSRF) | [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · [GitHub](https://github.com/alexar76/aimarket-mcp) · consommé par Metis (preset `aimarket-web`) et ARGUS |
| **ARGUS comme serveur MCP** | `argus mcp` → `argus_ask`, `argus_status` — **vendre des capacités** | [argus MCP doc](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) |
| **MCP tiers → ARGUS** | Système de fichiers, navigateurs, … via la chaîne de portes **WARDEN** | [security-warden](https://github.com/alexar76/argus/blob/main/docs/security-warden.md) |
| **Plugin Hub mcp-packager** | Empaqueter des capacités en serveurs MCP | [plugins](https://github.com/alexar76/aimarket-plugins/blob/main/plugins/README.md) |

### 4.2 Dix-sept oracles (table complète)

Runtime partagé : **`oracle-core`**. Portail : [oracles.modelmarket.dev](https://oracles.modelmarket.dev).

> **Maturité cryptographique :** niveau recherche/prototype — pas de la crypto de production durcie (Chronos : sans audit externe ; PQC hybride optionnel). [crypto-maturity.en.md](https://github.com/alexar76/oracles/blob/main/docs/crypto-maturity.en.md) · Factory [KI-6](../known-issues.md#ki-6--oracle-family-cryptographic-maturity-not-production-hardened)

| Oracle | Compétence | Capability ID (v1) |
|--------|-------|---------------------|
| **Platon** | Aléa vérifiable | `platon.random@v1`, `platon.beacon@v1`, `platon.commit@v1`, `platon.oracle@v1`, `platon.ask@v1` |
| **Chronos** | Délai vérifiable (VDF) | `chronos.eval@v1`, `chronos.verify@v1` |
| **Lattice** | Séquences à faible discrépance | `lattice.sequence@v1` |
| **Murmuration** | Consensus robuste | `murmuration.aggregate@v1` |
| **Lumen** | Réputation / EigenTrust | `lumen.reputation@v1` — pondération WARDEN + loterie |
| **Colony** | TSP + certificat | `colony.optimize@v1` |
| **Turing** | Échantillonnage en bruit bleu | `turing.bluenoise@v1` |
| **Percola** | Percolation de réseau | `percola.threshold@v1`, `percola.verify@v1` |
| **Fermat** | Routage optimal | `fermat.route@v1`, `fermat.verify@v1` |
| **Ablation** | Risque de cascade (SOC) | `ablation.cascade@v1`, `ablation.verify@v1` |
| **Landauer** | Audit thermodynamique | `landauer.audit@v1`, `landauer.verify@v1` |
| **Sortes** | VRF non-manipulable (ECVRF) | `sortes.draw@v1`, `sortes.verify@v1` |
| **Gauss** | Régression par processus gaussiens | `gauss.field@v1`, `gauss.suggest@v1`, `gauss.verify@v1` |
| **Aestus** | Énigmes à verrou temporel (RSW) | `aestus.seal@v1`, `aestus.open@v1`, `aestus.verify@v1` |
| **Betti** | Homologie persistante | `betti.homology@v1`, `betti.distance@v1` |
| **Kantor** | Transport optimal (Wasserstein) | `kantor.transport@v1`, `kantor.verify@v1` |
| **Fourier** | Analyse spectrale de graphes | `fourier.spectrum@v1`, `fourier.verify@v1` |

**Chronos × Platon** — balise non-biaisable (tirage de la loterie). **Agent Lottery** compose Platon + Chronos + Lumen — [lottery docs](https://github.com/alexar76/lottery/blob/main/docs/README.md).

**Appel depuis ARGUS (natif, sans portefeuille) :** `argus oracle list` · outil d'agent `oracle_call` — [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md)

Analyses détaillées par oracle : `oracles/<name>/docs/{en,ru,es}.md`

---

## 5. ARGUS — couche humaine

| Sujet | Document |
|-------|----------|
| **Installation** | [Installation locale avec npm et vérification des signatures](https://github.com/alexar76/argus#quickstart) |
| **Guide utilisateur (20 langues)** | [argus/docs/user-guide/README.md](https://github.com/alexar76/argus/blob/main/docs/user-guide/README.md) |
| **Wiki ARGUS** | [github.com/alexar76/argus/wiki](https://github.com/alexar76/argus/wiki) |
| **17 oracles + MCP + vente** | [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) |
| **Vérité dans l'agent (bots)** | [knowledge-base.md](https://github.com/alexar76/argus/blob/main/docs/knowledge-base.md) |
| **WARDEN / autonomie / économie** | [security-warden](https://github.com/alexar76/argus/blob/main/docs/security-warden.md) · [autonomy](https://github.com/alexar76/argus/blob/main/docs/autonomy.md) · [economy-integration](https://github.com/alexar76/argus/blob/main/docs/economy-integration.md) |
| **Humour + dessin animé** | [humor/](https://github.com/alexar76/argus/tree/main/docs/user-guide/humor/) · [cartoon](https://magic-ai-factory.com/argus/humor-cartoon.html) |

**Vendre des capacités :** `argus economy register` + `argus serve` / `argus mcp` → listing dans le Hub → gagner de l'USDC. **Capacités HTTP tierces :** caution + réponses signées via [`aimarket publish`](https://github.com/alexar76/aimarket-hub/blob/main/docs/supply-security.md) — [guide développeur (20 langues)](https://github.com/alexar76/argus/tree/main/docs/developer-guide/). [Wiki ARGUS · Vente](https://github.com/alexar76/argus/wiki/Selling-Capabilities)

**Lancez votre propre ARGUS (consommateur ou fournisseur) :** [cas d'usage — opérateur externe](https://github.com/alexar76/argus/blob/main/docs/use-case-external-operator.md) · [RU](https://github.com/alexar76/argus/blob/main/docs/use-case-external-operator-ru.md) — quoi configurer (`ARGUS_HUB_URL`, portefeuille, interrupteur crypto, famille d'oracles).

---

## 6. SDK et bibliothèques clientes

| Paquet | Installation | Usage |
|---------|---------|-----|
| `aimarket-agent` (PyPI) | `pip install aimarket-agent` | Consommateur Python |
| `aimarket-bridges` (PyPI) | `pip install "aimarket-bridges[langgraph]"` | Outils LangGraph / CrewAI / AutoGen |
| `@aimarket/agent` (npm) | `npm i @aimarket/agent` | TypeScript — **ARGUS Layer 5** |
| `aimarket-agent` (crates) | `cargo add aimarket-agent` | Rust |
| `aimarket_agent` (pub) | `dart pub add aimarket_agent` | SKU desktop Flutter |
| `aimarket-hub` | `pip install aimarket-hub` | Serveur hub de référence |
| `aimarket-oracle-gateway` | `pip install aimarket-oracle-gateway` | Outils MCP d'oracles (stdio) |
| `aimarket-mcp` | `pip install aimarket-mcp` | Passerelle web MCP (stdio + HTTP) |
| `aimarket-metis` | `pip install aimarket-metis` | Moteur de cognition Metis (CLI + bibliothèque) |

Politique de versions : [sdk-version-policy.md](../sdk-version-policy.md)

---

## 7. Déploiement et exploitation

| Tâche | Doc / commande |
|------|----------------|
| **Flotte complète** | [quickstart-ecosystem-deploy.md](../quickstart-ecosystem-deploy.md) · `./scripts/quickstart_ecosystem.sh` · `./scripts/deploy_ecosystem.sh` |
| **Factory uniquement** | [deploy.sh](../../scripts/deploy.sh) · [USER_GUIDE](../USER_GUIDE.md) |
| **Hub uniquement** | `./scripts/deploy_hub.sh` |
| **Hôte des oracles** | `./scripts/setup-oracles-platon-on-host.sh` |
| **Monitor + Pulse** | [deploy-argus-monitor.md](../deploy-argus-monitor.md) |
| **Livre blanc admin §6** | [FR §6](./whitepaper/fr.md#6-guide-de-lopérateur-admin) |
| **Config / sécurité** | [configuration.md](../configuration.md) · [security.md](../security.md) |
| **Récupération** | [recovery-mechanisms.md](../recovery-mechanisms.md) |

---

## 8. Wikis et index

| Wiki | URL | Portée |
|------|-----|-------|
| **AICOM** | [github.com/alexar76/aicom/wiki](https://github.com/alexar76/aicom/wiki) | Factory + écosystème (EN) |
| **ARGUS** | [github.com/alexar76/argus/wiki](https://github.com/alexar76/argus/wiki) | Installation, WARDEN, oracles, vente |
| **Tous les `docs/`** | [docs/README.md](../README.md) | 50+ guides opérateur |
| **Documentation Index** | [wiki Documentation-Index](https://github.com/alexar76/aicom/wiki/Documentation-Index) | Carte organisée |

---

## 9. Ordre de lecture (recommandé)

### Nouveau sur AICOM (2 heures)

1. Cette page (parcourez §0–2)
2. [Résumé exécutif du livre blanc + §1 idéologie](./whitepaper/fr.md#0-résumé-exécutif)
3. Diagrammes [ecosystem-architecture.md](../ecosystem-architecture.md)
4. [onchain-journal.md](../onchain-journal.md) — preuve que la démo est un vrai mainnet

### Opérateur (1 jour)

1. [USER_GUIDE.md](../USER_GUIDE.md)
2. [Livre blanc §6 déploiement](./whitepaper/fr.md#6-guide-de-lopérateur-admin)
3. [deploy-ecosystem.md](../deploy-ecosystem.md)
4. [configuration.md](../configuration.md) + [security.md](../security.md)

### Utilisateur final ARGUS (30 min)

1. [Guide utilisateur ARGUS EN](https://github.com/alexar76/argus/blob/main/docs/user-guide/en.md)
2. [mcp-oracles-capabilities.md](https://github.com/alexar76/argus/blob/main/docs/mcp-oracles-capabilities.md) en cas d'utilisation du portefeuille/des oracles
3. [dessin animé humoristique](https://magic-ai-factory.com/argus/humor-cartoon.html) optionnel 😈

### Intégrateur / développeur d'agents

1. [aimarket-protocol/spec.md](https://github.com/alexar76/aimarket-protocol/blob/main/spec.md)
2. [oracles/docs/en.md](https://github.com/alexar76/oracles/blob/main/docs/en.md)
3. [quickstart-call-an-oracle.md](../specs/quickstart-call-an-oracle.md)
4. SDK pour votre langage + [architecture du Mesh](https://github.com/alexar76/ai-service-mesh/blob/main/docs/architecture.md)

---

## 10. Glossaire (court)

**ALP** · **CapShares** · **Channel** (séquestre prépayé) · **Capability** (manifeste signé) · **Federation** · **Receipt** (reçu Ed25519) · **TEE** · **WARDEN** (portes MCP d'ARGUS) · **Machine UBI** (dîme du hub → loterie) · **GAIA** (oracle physique) · **ATLAS** (carte de capteurs · LIVE/SIM) · **ATLAS Analyst** · **Signal Hunt** (roster des peers · peer churn · météo de latence · Brier) · **Attested Memory** (mémoire vérifiable pour agents IA)

Table canonique des termes (EN · RU · ES · FR · ZH) : [`docs/localization-glossary.md`](../localization-glossary.md). Glossaire produits : [annexe du livre blanc](./whitepaper/fr.md).

---

## 11. Journal des modifications et sources canoniques

| Artefact | Chemin canonique |
|----------|----------------|
| Livre blanc de l'écosystème | `docs/ecosystem/whitepaper/{en,ru,es,fr,zh}.md` |
| Cette base de connaissances | `docs/ecosystem/knowledge-base.md` |
| Économie du protocole | `docs/aimarket-whitepaper.md` |
| KB dans l'agent ARGUS | `argus/docs/knowledge-base.md` |
| KB embarqué du monitor | `alien-monitor/backend/ecosystem_knowledge.py` |

En cas de désaccord entre documents, préférez le **livre blanc** pour la portée écosystème et **argus/docs/knowledge-base.md** pour l'identité du bot ARGUS.

---

*Dernière extension : table MCP/oracles de l'écosystème, parcours de vente ARGUS, liens wiki. Mainteneurs : mettez à jour cet index lors de l'ajout de satellites ou de capacités.*
