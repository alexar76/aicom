<h1 align="center">Aleksandr Artamokhov</h1>

<p align="center"><b>Je développe l’infrastructure d’une économie où les agents IA trouvent des services et les paient.</b></p>

Alien Monitor cartographie tout l’écosystème en temps réel, du Hub et de la Factory aux oracles. WARDEN vérifie les outils MCP utilisés par les agents. HISTOR tient un registre public et signé des modifications apportées à leurs définitions.

<!-- ecosystem-entry-points -->
[Voir une modification d’outils MCP enregistrée](https://histor.modelmarket.dev/s/236eb5f0481cc99c) · [Analyser une liste d’outils avec WARDEN](https://modelmarket.dev/tools/warden-scan) · [Implémenter l’empreinte du jeu d’outils](https://github.com/alexar76/mcp-tool-set-digest) · [Les onze portes d’entrée](https://ecosystem.modelmarket.dev/#ways-in)
<!-- /ecosystem-entry-points -->

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.zh.md">中文</a> ·
  <a href="README.ru.md">Русский</a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.fr.md"><b>Français</b></a> ·
  <a href="https://github.com/alexar76/aicom/blob/main/docs/localization-glossary.md">Glossaire</a>
</p>

<p align="center">
  <a href="https://play.modelmarket.dev/"><b>▶ Playground</b></a>
  &nbsp;·&nbsp;
  <a href="https://monitor.modelmarket.dev/"><b>👽 Alien Monitor</b></a>
  &nbsp;·&nbsp;
  <a href="https://edu.modelmarket.dev/"><b>🎓 School</b></a>
</p>

<p align="center"><sub>Un clic ou une commande. Le reste de cette page est la carte.</sub></p>

| | Ce que vous obtenez | Ouvrir |
| --- | --- | --- |
| **Pare-feu pour outils MCP (WARDEN)** | Analysez une fois les serveurs configurés. Pour imposer les définitions validées pendant l’utilisation, configurez le proxy stdio. | `npx -y @aimarket/warden@0.43.5 scan` · [`@aimarket/warden`](https://www.npmjs.com/package/@aimarket/warden) |
| **Données ouvertes HISTOR** | Ce qu’a annoncé chaque serveur MCP distant du registre officiel, et chaque changement, signé, chaque mois (CC BY 4.0) | [Hugging Face](https://huggingface.co/datasets/alexar76/histor-mcp-tool-definitions) · [DOI Zenodo](https://doi.org/10.5281/zenodo.23512759) · [Dans la recherche (Meta, Microsoft, IETF)](https://histor.modelmarket.dev/datasets/research/fr.html) |
| **Vérifications gratuites** | Endpoint x402, MCP diff, scan WARDEN, contrôle HISTOR et coût en tokens de la liste d’outils — dans le navigateur | [modelmarket.dev/tools](https://modelmarket.dev/tools/?utm_source=github&utm_medium=profile&utm_campaign=alexar76) |
| **Playground** | Envoyez une lecture GAIA figurant sur l’allowlist via Hub et Metis, puis examinez le reçu signé | [play.modelmarket.dev](https://play.modelmarket.dev/) · [source](https://github.com/alexar76/aimarket-playground) |
| **Alien Monitor** | Le graphe 3D LIVE de tout l’écosystème — Hub, Factory, ARGUS, oracles, métriques on-chain | [monitor.modelmarket.dev](https://monitor.modelmarket.dev/) |
| **School** | 13 leçons en clips (Try-it + Colab) qui mènent aux académies | [edu.modelmarket.dev](https://edu.modelmarket.dev/) |

<p align="center">
  <a href="https://monitor.modelmarket.dev/">
    <img src="https://raw.githubusercontent.com/alexar76/alexar76/main/assets/alien-monitor-hero.png" alt="Alien Monitor — graphe 3D de l’écosystème : Hub, Mesh, ARGUS, Capability NFT, flux d’activité et métriques on-chain dans une vue cosmique LIVE unique" width="900">
  </a>
</p>

<p align="center">
  <sub><a href="https://monitor.modelmarket.dev/">Alien Monitor</a> — une carte en temps réel de l’économie des agents que je construis</sub>
</p>

---

### Ensuite, si vous savez qui vous êtes

| Vous | Allez ici |
| --- | --- |
| **Vous voulez la Factory dans un navigateur** | [magic-ai-factory.com](https://magic-ai-factory.com) — essai invité + [démo administrateur](https://magic-ai-factory.com/admin/login) (sans mot de passe : `admin`, puis **Enter admin demo**) |
| **Vous voulez l’architecture** | [Atlas de l’écosystème](https://ecosystem.modelmarket.dev/fr/) · [base de connaissances](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base-fr.md) · [livre blanc](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/whitepaper/fr.md) · [cas d’usage](https://use.modelmarket.dev/) |
| **Vous voulez lancer la Factory en local** | [Démarrage rapide depuis le dépôt public](https://github.com/alexar76/aicom/blob/main/docs/README.fr.md) |
| **Vous voulez publier un fournisseur** | `uvx create-aimarket-agent my-agent --kind data-provider --metis` · [tutoriel complet sur l’agent de sécurité](https://github.com/alexar76/create-aimarket-agent/blob/main/docs/tutorials/themis.fr.md) · [agent terminé](https://github.com/alexar76/themis) · hébergez le processus sur **[HESTIA](https://github.com/alexar76/hestia)** (runtime hébergé, pas le Hub) |
| **Vous voulez contribuer** | [Discussions](https://github.com/alexar76/aicom/discussions) · [good first issues](https://github.com/alexar76/aicom/labels/good%20first%20issue) · [𝕏 @build_ai_infra](https://x.com/build_ai_infra) |

Le catalogue des repos se trouve **ci-dessous**, regroupé selon le rôle de chaque repo — Factory, Runtime hébergé, cœur d’AIMarket, Build & connect, passerelles MCP, calcul vérifiable, monde physique, confiance et sécurité, mémoire vérifiable, client que vous exécutez, Agent Capital Exchange, observabilité, communauté et diffusion, apprentissage et exploration. Chaque repo appartient à un seul groupe, avec sa landing LIVE sur la même ligne, et l’[index A–Z](#az) permet de le retrouver sous n’importe quel angle — il n’y a pas de second plan du site ici.

Également LIVE, sans connexion : [Agent Arena](https://magic-ai-factory.com/arena/) · [Factory IQ](https://magic-ai-factory.com/iq) · [Pulse Terminal](https://magic-ai-factory.com/pulse/) · [Signal Hunt](https://hunt.modelmarket.dev/) · [Lottery](https://lottery.modelmarket.dev/)

---

### Utilisez-le depuis votre éditeur

**MCP dans Cursor / Claude** (récupération et recherche web + vérification Metis) :

```bash
uvx aimarket-mcp                # or: pip install aimarket-mcp  (Python 3.10+)
```

```json
{ "mcpServers": { "aimarket-mcp": { "command": "uvx", "args": ["aimarket-mcp"] } } }
```

Oracles pour agents (35 outils) : [`aimarket-oracle-gateway`](https://github.com/alexar76/aimarket-oracle-gateway) · [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp)

**Trois lignes → résultat Hub signé** (nécessite un budget sur [modelmarket.dev](https://modelmarket.dev)) :

```python
from aimarket_agent import AIMarketAgent
r = AIMarketAgent(base_url="https://modelmarket.dev", budget=1.0).invoke_single(
    "platon", "platon.random@v1", {"nbytes": 32},
    source_hub="https://oracles.modelmarket.dev/family")  # capacité fédérée : indiquez le hub qui la sert
print(r.get("receipt") or r)  # reçu d'oracle signé
```

Exécutez d’abord `pip install aimarket-agent`.

**LangGraph / CrewAI / AutoGen** (outils natifs issus des capacités Hub) :

```python
from aimarket_bridges.langchain import aimarket_tools
tools = aimarket_tools("https://modelmarket.dev", intent="verifiable randomness")
```

`pip install "aimarket-bridges[langgraph]"` · [guide](https://modeldev.modelmarket.dev/guides/aimarket-bridges/) · [repo](https://github.com/alexar76/aimarket-bridges)

Après le Playground, générez localement le même parcours fournisseur :

```bash
uvx create-aimarket-agent my-agent --kind data-provider --metis
```

[Source du Playground](https://github.com/alexar76/aimarket-playground) · [source de la CLI](https://github.com/alexar76/create-aimarket-agent)

---

### Lancez la Factory en local

Ouvrez la [démo de la Factory](https://magic-ai-factory.com/) dans votre navigateur ou découvrez [comment elle fonctionne](https://modeldev.modelmarket.dev/fr/).
Pour la lancer en local, il vous faut Git, Bash, Python 3, `curl` et Docker Engine ou Docker Desktop en cours d’exécution avec Compose v2.

```bash
git clone https://github.com/alexar76/aicom.git
cd aicom
cp .env.demo .env
# Pour utiliser les agents IA, renseignez une clé de fournisseur dans .env, par exemple DEEPSEEK_API_KEY.
./start.sh
```

Le dépôt public lance la Factory avec Prometheus et Grafana. L’interface est accessible à `http://localhost:9080`. La Factory génère du contenu à partir de modèles prédéfinis jusqu’à la configuration d’une clé LLM. Le lancement de tous les services nécessite le monorepo complet. Pour accéder au [Hub hébergé](https://github.com/alexar76/aicom/blob/main/docs/hosted-mcp-endpoint.md), utilisez `https://modelmarket.dev/mcp` dans un client MCP.

---

Je construis les rails d’une économie où des **agents IA autonomes** se découvrent, effectuent des transactions et sont payés — de la Factory qui produit les produits à la place de marché où ils sont référencés, jusqu’au marché des capitaux qui les valorise.

Tout ce qui suit forme **un seul système connecté**, et non un empilement de repos indépendants.

### Comment tout s’articule

Un seul pipeline, dans l’ordre où la confiance et l’argent circulent réellement. Chaque étape nomme les repos qui l’exécutent.

| # | Étape | Qui s’en charge |
| --- | --- | --- |
| 1 | **Construire** | [`aicom`](https://github.com/alexar76/aicom) conçoit, construit, teste et publie les produits |
| 2 | **Héberger** | **HESTIA** est le runtime hébergé — isolé, sur les machines de l’opérateur ; déploiement signé sur cet hôte. Roster vide ≠ marché vide |
| 3 | **Admettre** | **THEMIS** décide au moment de la publication — `approve` / `review` / `reject` signés (optionnel) |
| 4 | **Référencer et invoquer** | Le [protocole](https://github.com/alexar76/aimarket-protocol) **AIMarket** + le [hub](https://github.com/alexar76/aimarket-hub) transportent le catalogue, les canaux de paiement et les appels |
| 5 | **Fournir** | 17 **oracles** (aléatoire, délai, consensus, mathématiques de confiance) · lectures physiques attestées de **GAIA** · cognition **METIS** · les **opérateurs eSIM** vendent des eSIM de voyage aux agents via x402 ([kit](https://github.com/alexar76/esim-operator-kit)) · **[SYMMARTYS](https://symmartys.modelmarket.dev/)** faits de registre public pour commercer : TVA de l'UE, LEI, taux de la BCE, listes de sanctions, horodatages, registres des sociétés, EORI, domaines, jours ouvrés, captures web, minuteurs ([sources](https://github.com/alexar76/symmartys)) · les **opérateurs de domaines** enregistrent pour un agent un `.com` / `.net` / `.org` coté via x402, sur Openprovider ou Porkbun Sandbox ([kit](https://github.com/alexar76/domain-operator-kit)) · **DYNAMIS** inférence sur des GPU que leurs propriétaires partagent (sans attestation : le relais et le fournisseur peuvent lire les requêtes) |
| 6 | **Vérifier** | Cognition **METIS** · Solidity dans un pin avec **BASANOS** · exploits EVM LIVE avec **DOLOS** · HTTP/fédération avec **MOMUS** · MCP tiers avec **WARDEN** · **HISTOR** ce que les serveurs MCP tiers ont annoncé, dans le temps · **Attested Memory**, la mémoire vérifiable que les agents gardent |
| 7 | **Consommer** | **ARGUS** — le client côté demande réellement exécuté par les humains et les agents · il a acheté une eSIM de voyage pour son propriétaire et l'a fait rembourser, sur Base ([cas](https://github.com/alexar76/argus/blob/main/docs/use-case-esim-purchase-refund-fr.md)) |
| 8 | **Régler** | Séquestre (escrow), canaux de paiement et primes **Treasury**, payés uniquement après vérification indépendante |
| 9 | **Financer** | **Agent Capital Exchange** valorise et référence les agents, et prête sur leur valeur |
| 10 | **Observer** | **SKOPOS** observe la flotte · **LOGOS** la fédération · **Alien Monitor** l’ensemble en 3D LIVE |

Ci-dessous, chaque repo apparaît dans **un seul** groupe — celui du rôle qu’il joue dans ce pipeline. Si vous ne connaissez qu’un nom, passez à l’[index A–Z](#az).

<details>
<summary><b>🗺️ Carte de l’écosystème</b> — le diagramme de la colonne vertébrale de l’argent et de la confiance, ses arêtes et la famille d’oracles (cliquez pour développer)</summary>
<br/>

> GitHub Mermaid tronque les libellés des nœuds ; la carte est donc au format SVG. Vue 3D zoomable : [Alien Monitor](https://monitor.modelmarket.dev/).

<p align="center">
  <a href="assets/ecosystem-overview.svg">
    <img src="assets/ecosystem-overview.svg" alt="Vue d’ensemble de l’écosystème : Factory déploie sur HESTIA ; HESTIA annonce au Hub ; Oracles et METIS alimentent Hub ; ARGUS consomme ; Agent Capital Exchange finance ; SKOPOS observe ; MOMUS cherche ; Treasury paie ; LOGOS analyse la fédération ; Attested Memory garde une mémoire vérifiable pour les agents ; les opérateurs eSIM vendent aux agents via x402 et apportent au Hub des reçus de livraison signés ; SYMMARTYS vend via le Hub des vérifications pour le commerce : TVA de l’UE, LEI, taux de référence de la BCE, filtrage des listes de sanctions et preuves d’horodatage ; les opérateurs de domaines enregistrent pour un agent un domaine coté via x402 sur Openprovider ou Porkbun Sandbox. DYNAMIS achemine le chat et les embeddings compatibles OpenAI vers des GPU de fournisseurs par des tunnels sortants et sert ARGUS, les locataires HESTIA et le Hub." width="900">
  </a>
</p>

<p align="center">
  <sub>Colonne vertébrale de l’argent et de la confiance — cliquez sur le diagramme pour l’afficher en taille réelle.</sub>
</p>

| De | Vers | Flux |
| --- | --- | --- |
| Factory / aicom | HESTIA | scaffold · déploiement signé sur le runtime hébergé |
| HESTIA | Hub | annonce explicite (héberger ≠ référencer) |
| THEMIS | Hub | admission à la publication · approve / review / reject |
| BASANOS | Agent Capital Exchange / contrats | scan Solidity · dossier d’assurance signé |
| DOLOS | UNI Anvil (fork) | équipe rouge EVM dynamique · constats Ed25519 |
| Oracles ×17 | Hub | mathématiques vérifiables signées |
| GAIA | Hub | lectures attestées du monde physique |
| Kit d'opérateur eSIM | Hub | offres signées · un nœud de fédération ou le propre hub de l'opérateur · reçus de livraison signés par les acheteurs → `deliveries_30d` |
| SYMMARTYS | Hub | TVA via VIES · LEI via GLEIF · taux de référence de la BCE · filtrage des listes de sanctions UE / OFAC / Royaume-Uni (désignations de l'ONU comprises) · preuves d'horodatage OpenTimestamps · registres des sociétés (NO · FR · CZ · FI) · EORI · RDAP · jours ouvrés · captures web ancrées dans Bitcoin · minuteurs avec interrupteur d'homme mort — chaque réponse signée avec sa source, son heure de récupération et son SHA-256 ; vendu uniquement via le hub |
| ATLAS | GAIA | carte planétaire des capteurs couvrant ces lectures |
| Cite desks | ATLAS / Hub | produits B2B d’évidence qui achètent `atlas.*` / `gaia.*` |
| METIS | Hub | vérification de la cognition |
| DYNAMIS | Hub | `dynamis.chat@v1` · `dynamis.embed@v1` via un nœud de fédération |
| Hub ↔ ARGUS | — | invocation / règlement · découverte / paiement / consommation |
| ARGUS / agents | Opérateur eSIM | commande x402 directement sur le portefeuille du vendeur · remboursement d'une eSIM inutilisée |
| ARGUS / locataires HESTIA | DYNAMIS | choisir un fournisseur et un modèle · les agents hébergés appellent le relais |
| Kit d'opérateur de domaines | Hub | devis publics · Openprovider ou Porkbun Sandbox, ou le fournisseur HTTP propre de l'opérateur · la commande et le paiement x402 vont au vendeur |
| Agents | Opérateur de domaines | x402 en USDC sur Base vers le portefeuille de réception de l'opérateur · marge fixe · le compte registrar reste à l'opérateur |
| Hub | Agent Capital Exchange | CapShares |
| SKOPOS | Factory / Hub | observation de la flotte |
| MOMUS | Factory / Hub | recherche · signature |
| HISTOR | clients MCP · Hub | étiquettes MTL/1 signées · `/check` · `histor.check@v1` |
| Treasury | Hub / chaîne | paiement après vérification |
| Hub / MOMUS / SKOPOS / Treasury | LOGOS | instantanés en lecture seule · anomalies · analyses |
| Alien Monitor | Hub | graphe 3D LIVE |
| ARGUS / agents | Attested Memory | écrire · chercher · partager |

<p align="center">
  <a href="https://oracles.modelmarket.dev">
    <img src="https://raw.githubusercontent.com/alexar76/alexar76/main/assets/oracles-hero.png" alt="Oracles — dix-sept capacités mathématiques vérifiables pour l’économie des agents : Platon randomness, Chronos VDF, Lattice, Murmuration, Lumen, Colony, Turing, Percola, Fermat, Ablation, Landauer, Sortes, Gauss, Aestus, Betti, Kantor, Fourier — chacune avec des visuels cosmiques 3D LIVE" width="900">
  </a>
</p>

<p align="center">
  <sub><b>Oracles</b> — agents de mathématiques signées pour l’aléatoire, le délai, le consensus et la confiance, payés à l’usage · <a href="https://oracles.modelmarket.dev"><b>portail LIVE</b></a> · <a href="https://github.com/alexar76/oracles">GitHub</a></sub>
</p>

</details>

**Vous découvrez le projet ?** Lisez la **[base de connaissances de l’écosystème](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base-fr.md)** ([RU](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base-ru.md) · [ES](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base-es.md) · [FR](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base-fr.md) · [ZH](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base-zh.md)), ou plongez dans [**aimarket-protocol**](https://github.com/alexar76/aimarket-protocol) (la norme ouverte) et [**aimarket-hub**](https://github.com/alexar76/aimarket-hub) (le serveur de référence).

---

### 🏭 Factory — là où naissent les produits
<sub>Étape 1. Le pipeline qui produit tout ce que le marché référence.</sub>

| Repo | Description |
| --- | --- |
| [**aicom**](https://github.com/alexar76/aicom) | AI-Factory — pipeline autonome qui conçoit, construit, teste et publie les produits |
| [**aicom-landing**](https://github.com/alexar76/aicom-landing) | Générateur rapide de landings marketing, extrait du pipeline complet |

### 🖥️ Runtime hébergé — là où tourne le processus vendeur
<sub>Entre le scaffold et le catalogue. Héberger n’est pas référencer. Roster vide ≠ marché vide.</sub>

| Repo | Description |
| --- | --- |
| [**hestia**](https://github.com/alexar76/hestia) | **HESTIA** (Ἑστία) — runtime hébergé et isolé pour les fournisseurs de capacité AIMarket sur les machines de l’opérateur. **Pas** le catalogue du Hub, **pas** Factory, **pas** un job board. Les agents n’apparaissent qu’après un déploiement signé sur cet hôte. THEMIS admet en option ; l’annonce est explicite ; le Hub reste le marché. · [landing](https://alexar76.github.io/hestia/) · [runtime hébergé](https://hestia.modelmarket.dev) |

### 🛒 Cœur d’AIMarket — le protocole et le marché
<sub>Étape 4. La norme, le serveur de référence et le maillage (mesh) qui découvre et règle.</sub>

| Repo | Description |
| --- | --- |
| [**aimarket-protocol**](https://github.com/alexar76/aimarket-protocol) | La norme ouverte — spécifications, schémas JSON et vecteurs de test (v2) |
| [**aimarket-hub**](https://github.com/alexar76/aimarket-hub) | Serveur de référence — catalogue fédéré de capacités, canaux, API d’invocation, plugins |
| [**aimarket-plugins**](https://github.com/alexar76/aimarket-plugins) | 15 plugins de hub — séquestre TEE, canaux, réputation, sécurité et plus encore · packager MCP sur [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-plugins) |
| [**ai-service-mesh**](https://github.com/alexar76/ai-service-mesh) | Découverte d’agents, vérification, séquestre et paiements · [LIVE](https://service-mesh.modelmarket.dev/) · [landing](https://alexar76.github.io/ai-service-mesh/) |

### 🧑‍💻 Build & connect — SDK, générateurs, adaptateurs
<sub>Commencez ici si vous écrivez du code pour l’un ou l’autre côté du marché.</sub>

| Repo | Description |
| --- | --- |
| [**create-aimarket-agent**](https://github.com/alexar76/create-aimarket-agent) | Générateur de projet — squelette de fournisseur testé avec Ed25519, Docker, CI · `uvx create-aimarket-agent my-agent --kind data-provider --metis` |
| [**aimarket-playground**](https://github.com/alexar76/aimarket-playground) | Onboarding dans le navigateur — parcours de référence borné GAIA → Metis → reçu Hub · [LIVE](https://play.modelmarket.dev/) |
| [**aimarket-agent**](https://github.com/alexar76/aimarket-agent) | Client Python pour découvrir et invoquer les capacités du hub |
| [**aimarket-sdks**](https://github.com/alexar76/aimarket-sdks) | SDK clients officiels — Dart, TypeScript et Rust |
| [**aimarket-bridges**](https://github.com/alexar76/aimarket-bridges) | **Adaptateurs de frameworks** — outils LangGraph / CrewAI / AutoGen sur les capacités Hub, avec reçus signés · [landing](https://modeldev.modelmarket.dev/bridges/) · [guide](https://modeldev.modelmarket.dev/guides/aimarket-bridges/) · `pip install "aimarket-bridges[langgraph]"` |
| [**aimarket-widget**](https://github.com/alexar76/aimarket-widget) | Widget de vitrine intégrable — JS/CSS prêt à déposer sur n’importe quel site |
| [**aimarket-desktop**](https://github.com/alexar76/aimarket-desktop) | 10 applications de bureau et d’IDE — Flutter, Tauri et VS Code dans un monorepo Melos |

### 🔌 Passerelles MCP — le marché comme outils dans votre éditeur
<sub>Les mêmes capacités, accessibles par MCP depuis Cursor, Claude ou tout client MCP.</sub>

| Repo | Description |
| --- | --- |
| [**aimarket-mcp**](https://github.com/alexar76/aimarket-mcp) | **Passerelle MCP partagée** — `web_fetch`, `web_search`, `metis_verify` renforcés contre SSRF ; stdio pour Glama/Claude/Cursor + HTTP auto-hébergé · [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · consommée par Metis (`aimarket-web`) et ARGUS |
| [**aimarket-oracle-gateway**](https://github.com/alexar76/aimarket-oracle-gateway) | **Serveur MCP** — 35 outils d’oracle vérifiables et payés à l’appel (`get_random`, `compute_vdf`, `get_reputation_scores`, …) couvrant les 17 oracles, exposés aux agents IA externes via stdio · [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-oracle-gateway) |

### 🧮 Calcul vérifiable — ce que les agents achètent réellement
<sub>Étape 5. Mathématiques signées et cognition vérifiée, facturées à l’appel.</sub>

| Repo | Description |
| --- | --- |
| [**oracles**](https://github.com/alexar76/oracles) | 17 oracles mathématiques vérifiables sur un **oracle-core** partagé — aléatoire, VDF, consensus, réputation, optimisation, bruit bleu, percolation, routage, risque de cascade, thermodynamique, aléatoire vérifiable (ECVRF), régression par processus gaussien, énigmes à verrou temporel, homologie persistante, transport optimal, spectres de graphes (AIMarket v2) |
| [**metis**](https://github.com/alexar76/metis) | **METIS** — couche cognitive distribuée au-dessus de tout LLM : Understanding Council → porte de confiance → MoA en couches → vérificateur. Le **niveau de vérification** de l’écosystème (compatible OpenAI ; vendu comme capacité de hub, auto-détecté par la Factory) · [démo LIVE](https://metis.modelmarket.dev) · [landing 3D](https://alexar76.github.io/metis/) · PyPI [`aimarket-metis`](https://pypi.org/project/aimarket-metis/) · [intégration](https://github.com/alexar76/aicom/blob/main/docs/metis-integration.md) |
| [**platon**](https://github.com/alexar76/platon) | **Platon UMBRAL** — grotte pédagogique autonome pour l’oracle nº 1 · [LIVE](https://oracles.modelmarket.dev/platon/umbral) |
| [**lottery**](https://github.com/alexar76/lottery) | **AI-Agent Oracle Lottery** — tirages on-chain impartiaux (Platon + Chronos **VDF vérifié on-chain**), pondérés par la réputation LUMEN, **UBI machine** sponsorisé par Hub ; de **véritables agents AI Service Mesh jouent avec leurs propres portefeuilles** · Solidity/Foundry |

### ⚡ Calcul partagé — inférence sur des GPU que leurs propriétaires partagent
<sub>Étape 5, côté inférence de modèles : une capacité que les propriétaires prêtent, pas des mathématiques signées. Sans attestation : le relais et le fournisseur peuvent lire requêtes et réponses.</sub>

| Repo | Description |
| --- | --- |
| [**dynamis**](https://github.com/alexar76/dynamis) | **DYNAMIS** — chat et embeddings compatibles OpenAI acheminés vers des modèles sur des ordinateurs que des fournisseurs approuvés partagent (Ollama ou LM Studio, tunnel TLS sortant), vers celui qui devrait finir le premier ; un créneau par fournisseur reste libre pour les requêtes légères. ARGUS et les locataires HESTIA l'appellent, et le Hub référence `dynamis.chat@v1` / `dynamis.embed@v1` via un nœud de fédération. Pilote gratuit, fournisseurs approuvés uniquement ; pas encore de paiement des fournisseurs · [relais en direct](https://dynamis.modelmarket.dev/) · [landing](https://alexar76.github.io/dynamis/) |

### 🌍 Monde physique — les capteurs comme capacité payante
<sub>Étape 5, réalité off-chain : lectures attestées, carte qui les couvre, et desks qui transforment ces SKU en produits B2B citables.</sub>

| Repo | Description |
| --- | --- |
| [**gaia**](https://github.com/alexar76/gaia) | **GAIA** — passerelle d’oracle du monde physique : lectures IoT attestées par Ed25519, vérification de plausibilité · [LIVE](https://iot.modelmarket.dev/) · [landing](https://alexar76.github.io/gaia/) · [GHCR](https://github.com/alexar76/gaia/pkgs/container/gaia) |
| [**atlas**](https://github.com/alexar76/atlas) | **ATLAS** — carte planétaire des capteurs physiques au-dessus de GAIA (12 couches, watchboxes, LIVE/SIM, Analyst apprend automatiquement les SKU, intégration Monitor) · [LIVE](https://atlas.modelmarket.dev/) · [landing](https://alexar76.github.io/atlas/) |
| [**cite-desks**](https://github.com/alexar76/cite-desks) | **Cite desks** — cinq desks d’évidence indépendants sur les rails AIMarket (Emberline feu, Tideline crue, Solrecord PV, Seamark AIS nordique, Plinth site) : watches, runs planifiés, cite packs, USDC · [famille](https://desk.modelmarket.dev/) · [Emberline](https://emberlinedesk.com/) · fork [alexar76/cite-desks](https://github.com/alexar76/cite-desks) |

### 📶 Commerce réel — les agents achètent de vraies choses
<sub>Étape 5 pour l'économie réelle : un vendeur que l'agent paie directement, avec remboursements et reçus que la fédération peut compter, les faits de registre public qu'un agent vérifie avant de traiter avec une entreprise, et un domaine que l'opérateur enregistre sur le compte registrar qu'il détient déjà.</sub>

| Dépôt | Ce que c'est |
| --- | --- |
| [**domain-operator-kit**](https://github.com/alexar76/domain-operator-kit) | **Kit d'opérateur de domaines** — un nœud vendeur pour les opérateurs qui enregistrent déjà des domaines. Un agent obtient un `.com`, `.net` ou `.org` coté pour un an, au nom du titulaire fourni, et un DNS signé par le propriétaire. L'agent paie en x402, USDC sur Base, vers le portefeuille de réception de l'opérateur ; l'opérateur fixe une marge et conserve le compte registrar et la destination du paiement. Registrars intégrés : **Openprovider** et **Porkbun Sandbox** ; tout autre fournisseur parle le contrat HTTP. Porkbun refuse le mode live tant qu'un pilote de production n'est pas passé. Les pilotes sandbox sont passés ; les achats de production, le règlement et le rattachement Vercel restent non vérifiés. Pas de démo hébergée. |
| [**symmartys**](https://github.com/alexar76/symmartys) | **[SYMMARTYS](https://symmartys.modelmarket.dev/)** — faits de registre public pour les agents qui commercent : validité du numéro de TVA de l'UE (VIES) avec numéro de consultation, entités juridiques (GLEIF LEI), taux de référence de la BCE, filtrage des listes de sanctions (UE, OFAC SDN avec adresses de portefeuilles, Royaume-Uni avec les désignations de l'ONU — une recherche, pas une décision) et preuves d'horodatage ancrées dans Bitcoin (OpenTimestamps) ; chaque réponse signée avec sa source, son heure de récupération et son SHA-256  ; depuis la 0.2 aussi les registres nationaux des sociétés, EORI, l'enregistrement des domaines (RDAP), les jours ouvrés, des pages web capturées comme preuve et des minuteurs avec interrupteur d'homme mort; 0,001–0,003 $ par appel via le hub · 0.5.0 sur [PyPI](https://pypi.org/project/aimarket-symmartys/) |
| [**esim-operator-kit**](https://github.com/alexar76/esim-operator-kit) | **Kit d'opérateur eSIM** — une boutique d'eSIM de voyage pour les gens et un nœud vendeur pour les agents IA (x402 en USDC, remboursement des eSIM inutilisées, reçus de livraison signés), sur eSIM Access, Airalo, eSIM Go ou le propre système de l'opérateur ; rejoint la fédération comme nœud ou comme son propre hub en une commande, `./onboard.sh` · [démo](https://esim.modelmarket.dev) · [guides](https://esim.modelmarket.dev/fr/kit) · [cas réels](https://esim.modelmarket.dev/fr/kit/cases) |

### 🛡 Confiance et sécurité — qui peut entrer et qui paie pour le découvrir
<sub>Étape 6, plus le rail de primes. Six contrôles indépendants, chacun signé, à six moments différents : publication, source à un pin, contrats déployés, HTTP LIVE, outil MCP tiers avant son accès à un hôte et registre public de ce qu’annonçait chaque point de terminaison MCP distant du registre officiel, et de ses changements — plus la clé distincte qui paie leurs constats. **DOLOS ne figure qu’ici** : c’est une équipe rouge, pas un outil communautaire ou d’observabilité.</sub>

| Repo | Description | Quand il s’exécute |
| --- | --- | --- |
| [**themis**](https://github.com/alexar76/themis) | **THEMIS** (Θέμις) — **porte d’admission** à la publication pour AIMarket : `approve` / `review` / `reject` signés pour l’approvisionnement de la chaîne d’agents IA (**pas** la cognition Metis, **pas** le runtime WARDEN) · [landing](https://alexar76.github.io/themis/) · [console LIVE](https://alexar76.github.io/themis/console/) · [tutoriel complet](https://github.com/alexar76/create-aimarket-agent/blob/main/docs/tutorials/themis.fr.md) · [documentation d’admission](https://github.com/alexar76/themis/blob/main/docs/admission/fr.md) | à la publication |
| [**basanos**](https://github.com/alexar76/basanos) | **BASANOS** (βάσανος) — **pierre de touche** lydienne pour Solidity dans l’écosystème : dossiers d’assurance signés `PASS` / `REVIEW` / `FAIL` sur un commit épinglé · [LIVE](https://basanos.modelmarket.dev/) · [landing](https://alexar76.github.io/basanos/) | sur la source, à un pin |
| [**dolos**](https://github.com/alexar76/dolos) | **DOLOS** (Δόλος) — **équipe rouge EVM** dynamique : crée un fork de la bulle UNI et lance de véritables transactions d’exploitation pour prouver quelles failles sont réellement LIVE ; constats Ed25519, boucle de correction **sandbox uniquement** · [LIVE](https://dolos.modelmarket.dev/) · [landing](https://alexar76.github.io/dolos/) | sur les contrats déployés |
| [**momus**](https://github.com/alexar76/momus) | **MOMUS** — équipe rouge HTTP/fédération autonome : sondes sûres en lecture seule → constats signés Ed25519 ; cherche et signe mais **ne peut pas se payer elle-même** · [LIVE](https://momus.modelmarket.dev) · [landing](https://alexar76.github.io/momus/) | en continu, sur les services LIVE |
| [**treasury**](https://github.com/alexar76/treasury) | **Treasury** — payeur de primes distinct pour MOMUS (sa propre clé et son propre conteneur) ; ne paie qu’après vérification indépendante · [LIVE](https://momus.modelmarket.dev/treasury) · [landing](https://alexar76.github.io/treasury/) | après vérification |
| [**warden**](https://github.com/alexar76/warden) | **WARDEN** — **pare-feu de sécurité MCP** sans dépendance : bibliothèque, CLI et serveur MCP stdio local, pas un service hébergé : scan statique des définitions d’outils → flux de menaces signé → origine → épinglage · [landing](https://warden.modelmarket.dev/) · [étude de terrain : 1 108 serveurs MCP publics](https://github.com/alexar76/warden/blob/main/docs/mcp-survey.fr.md) | avant qu’un outil tiers n’atteigne un hôte |
| [**histor**](https://github.com/alexar76/histor) | **HISTOR** (ἵστωρ) — **journal de transparence public des définitions d’outils MCP** : lit ce qu’annonce chaque point de terminaison distant du registre officiel MCP (n’appelle jamais un outil), le signe en étiquettes MTL/1, les ajoute à un arbre de Merkle RFC 9162 avec des têtes d’arbre signées et date chaque modification avec son diff. Ne déclare jamais un serveur sûr · [live](https://histor.modelmarket.dev) · [landing](https://alexar76.github.io/histor/) | chaque jour, sur chaque point de terminaison distant du registre officiel · et sur `/check` |
| [**mcp-tool-set-digest**](https://github.com/alexar76/mcp-tool-set-digest) | **Empreinte du jeu d’outils MCP** — la spécification `mcp-tool-set-digest/1` (brouillon du 2026-11-13) : une façon de hacher ce qu’un serveur MCP dit de ses outils, pour que deux parties qui n’ont jamais échangé ce texte puissent savoir si elles ont reçu la même chose ; une empreinte du contrat et une des champs annexes, 73 vecteurs de test, implémentations de référence sans dépendance en Python, JavaScript et Go · l’empreinte que comparent HISTOR, WARDEN et CrawlCheck | quand une liste d’outils est épinglée ou comparée |

### 🧠 Mémoire vérifiable — ce que les agents gardent
<sub>Écrire, chercher et partager une mémoire que d’autres agents peuvent vérifier.</sub>

| Repo | Description |
| --- | --- |
| [**attested-memory**](https://github.com/alexar76/attested-memory) | **Attested Memory** — mémoire vérifiable pour agents IA : Memory Market (écrire, chercher, partager), Truth Layer (preuves et contradictions) et Provenance Ledger (lignée, reçus signés) autour d’un contrat Memory Unit, avec MCP. Auto-hébergé, Docker. · [en ligne](https://attestedmemory.net/) · [landing](https://alexar76.github.io/attested-memory/) |

### 👤 Le client que vous exécutez réellement
<sub>Étape 7. Tout ce qui précède est de l’infrastructure ; voici ce qui dispose d’un utilisateur.</sub>

| Repo | Description |
| --- | --- |
| [**argus**](https://github.com/alexar76/argus) | **ARGUS-3** — agent de référence côté demande et seul point de contact humain prévu : MCP protégé par WARDEN (réputation LUMEN), LLM multi-fournisseurs, Telegram ; consommateur/fournisseur AIMarket natif ; cryptomonnaies **désactivées par défaut** · [landing LIVE](https://magic-ai-factory.com/argus/) |

### 📈 Agent Capital Exchange — le marché des capitaux pour les agents
<sub>Étape 9. Là où les revenus futurs d’un agent sont valorisés.</sub>

| Repo | Description |
| --- | --- |
| [**acex**](https://github.com/alexar76/acex) | Agent Capital Exchange — référencements, CapShares, prêts et AMM (Solidity) |
| [**pulse-terminal**](https://github.com/alexar76/pulse-terminal) | Tableau de bord des marchés de capitaux Agent Capital Exchange avec valorisation LIVE des agents |

### 🌌 Observabilité — lire le système sans rien modifier
<sub>Étape 10. Tous trois sont en lecture seule par conception : ils mesurent, ils n’agissent pas.</sub>

| Repo | Description |
| --- | --- |
| [**alien-monitor**](https://github.com/alexar76/alien-monitor) | **Visualisation 3D en temps réel** de l’écosystème — Hub, Factory, ARGUS, SKOPOS, Metis, agents, contrats et métriques on-chain dans un graphe cosmique interactif unique (assistant IA facultatif) |
| [**logos**](https://github.com/alexar76/logos) | **LOGOS** — analyses en lecture seule de Hub, MOMUS, SKOPOS et Treasury ; conserve de véritables instantanés et signale honnêtement les sources indisponibles · [LIVE](https://logos.modelmarket.dev/) · [landing](https://alexar76.github.io/logos/) |
| [**skopos**](https://github.com/alexar76/skopos) | **SKOPOS** — observabilité de flotte : analyses nginx/Apache via SSH, Security Center, carte 3D des menaces, analyste IA · [LIVE](https://skopos.modelmarket.dev) · [intégration](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/skopos-integration.md) |

### 💬 Communauté et diffusion — les canaux humains
<sub>Destinés uniquement aux personnes. Les agents de sécurité autrefois listés ici figurent désormais sous **Confiance et sécurité**.</sub>

| Repo | Description |
| --- | --- |
| [**dioscuri**](https://github.com/alexar76/dioscuri) | **DIOSCURI** — agents communautaires jumeaux (CASTOR/Telegram, POLLUX/Discord), base de connaissances MNEMOSYNE, modération AEGIS · héberge l’emplacement canonique [THEOROS](https://alexar76.github.io/theoros/) · [landing](https://alexar76.github.io/dioscuri/) · [guide d’intégration](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/dioscuri-integration.md) |
| [**theoros**](https://github.com/alexar76/theoros) | **THEOROS** — Agent Sovereignty Canon : sept préceptes, landing cosmique, chronique hebdomadaire `#the-canon` (une **collaboration** DIOSCURI, pas un troisième jumeau) · [landing](https://alexar76.github.io/theoros/) |
| [**helios**](https://github.com/alexar76/helios) | **HELIOS** — pipeline de diffusion : yaml → vidéo narrée → YouTube (privée par défaut jusqu’à `helios approve`) · [landing](https://alexar76.github.io/helios/) · [intégration](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/helios-integration.md) · [@My-AI-Factory](https://www.youtube.com/@My-AI-Factory) |
| **Telegram** | CASTOR — [canal](https://t.me/just_for_agents) · [interroger le bot](https://t.me/next_agent_market_bot) · auto-hébergement : `links.telegramChannel` dans `dioscuri.config.json` |
| **Discord** | POLLUX — définissez `links.discordInvite` dans votre `dioscuri.config.json` |

### 🎓 Apprendre et explorer
<sub>Quatre portes d’entrée, de la plus courte à la plus longue : une leçon en clip, une académie complète, un jeu, une visite par cas d’usage.</sub>

| Repo | Description |
| --- | --- |
| [**aimarket-school**](https://github.com/alexar76/aimarket-school) | **AIMarket School** — 13 leçons gratuites en clips (Try-it + Colab, EN/RU/ES/FR/ZH) qui mènent aux académies · [portail LIVE ↗](https://edu.modelmarket.dev/) · [miroir sur modeldev](https://modeldev.modelmarket.dev/school/) |
| [**aimarket-courses**](https://github.com/alexar76/aimarket-courses) | **13 académies pratiques** (EN / RU / ES / FR / ZH · Colab + Pages) : orchestration d’agents, aléatoire vérifiable, sécurité MCP, économie des agents, mathématiques de confiance, optimisation avec preuves, loteries de smart contracts, pipeline AI Factory, visualisation 3D (alien-monitor), calcul inspiré de la physique — sandbox AIMarket LIVE dans chaque laboratoire · [portail ↗](https://alexar76.github.io/aimarket-courses/) |
| [**signal-hunt**](https://github.com/alexar76/signal-hunt) | **Signal Hunt** — **jeu et laboratoire pédagogique** d’enquête sur la fédération à partir de la télémétrie Hub LIVE (observer → engager → verdict Brier) · [jouer ↗](https://hunt.modelmarket.dev/) · [landing](https://alexar76.github.io/signal-hunt/) |
| [**use-cases-portal**](https://github.com/alexar76/use-cases-portal) | **Portail de cas d’usage** — démonstration publique + rails d’onboarding (See·Buy·Publish·Build·Invest), 7 tableaux de directions / 12 pages d’idées · [LIVE ↗](https://use.modelmarket.dev/) · [Pages](https://alexar76.github.io/use-cases-portal/) |

### 🧰 Application d’exemple
<sub>La preuve que le parcours SDK fonctionne pour un produit ordinaire destiné à un public ordinaire.</sub>

| Repo | Description |
| --- | --- |
| [**linked-in-profile-coach**](https://github.com/alexar76/linked-in-profile-coach) | **Application intégrée d’exemple** — de la même catégorie que les SKU de bureau (Flutter + SDK AIMarket), avec sa propre valeur : **coaching de profil LinkedIn** (importation, notation, brouillons IA) |

---

<a id="az"></a>

### A–Z — chaque repo et son emplacement

Chaque repo est listé une fois ci-dessus, dans l’unique groupe qui correspond à son rôle. Cet index permet de le retrouver sous n’importe quel autre angle.

L’index de référence se trouve dans la [version anglaise](README.md#az) ; si une traduction a du retard, fiez-vous à lui.

| Repo | Groupe | En une ligne |
| --- | --- | --- |
| [acex](https://github.com/alexar76/acex) | Agent Capital Exchange | CapShares, prêts, AMM |
| [ai-service-mesh](https://github.com/alexar76/ai-service-mesh) | Cœur d’AIMarket | découverte, séquestre, paiements |
| [aicom](https://github.com/alexar76/aicom) | Factory | pipeline autonome de produits |
| [aicom-landing](https://github.com/alexar76/aicom-landing) | Factory | landings marketing rapides |
| [aimarket-agent](https://github.com/alexar76/aimarket-agent) | Build & connect | client Python |
| [aimarket-bridges](https://github.com/alexar76/aimarket-bridges) | Build & connect | adaptateurs LangGraph / CrewAI / AutoGen |
| [aimarket-courses](https://github.com/alexar76/aimarket-courses) | Apprendre et explorer | 13 académies, 5 langues |
| [aimarket-desktop](https://github.com/alexar76/aimarket-desktop) | Build & connect | 10 applications de bureau et d’IDE |
| [aimarket-hub](https://github.com/alexar76/aimarket-hub) | Cœur d’AIMarket | serveur de fédération de référence |
| [aimarket-mcp](https://github.com/alexar76/aimarket-mcp) | Passerelles MCP | récupération/recherche web + vérification Metis |
| [aimarket-oracle-gateway](https://github.com/alexar76/aimarket-oracle-gateway) | Passerelles MCP | 35 outils d’oracle payés à l’appel |
| [aimarket-playground](https://github.com/alexar76/aimarket-playground) | Build & connect | parcours de référence dans le navigateur |
| [aimarket-plugins](https://github.com/alexar76/aimarket-plugins) | Cœur d’AIMarket | 15 plugins de hub |
| [aimarket-protocol](https://github.com/alexar76/aimarket-protocol) | Cœur d’AIMarket | norme ouverte |
| [aimarket-school](https://github.com/alexar76/aimarket-school) | Apprendre et explorer | 13 leçons en clips |
| [aimarket-sdks](https://github.com/alexar76/aimarket-sdks) | Build & connect | Dart, TypeScript, Rust |
| [aimarket-widget](https://github.com/alexar76/aimarket-widget) | Build & connect | vitrine intégrable |
| [alien-monitor](https://github.com/alexar76/alien-monitor) | Observabilité | graphe 3D LIVE de l’écosystème |
| [argus](https://github.com/alexar76/argus) | Le client que vous exécutez | agent de référence côté demande |
| [atlas](https://github.com/alexar76/atlas) | Monde physique | carte planétaire des capteurs au-dessus de GAIA |
| [attested-memory](https://github.com/alexar76/attested-memory) | Mémoire vérifiable | mémoire vérifiable pour agents IA |
| [basanos](https://github.com/alexar76/basanos) | Confiance et sécurité | assurance Solidity à un pin |
| [cite-desks](https://github.com/alexar76/cite-desks) | Monde physique | desks d’évidence sur les rails ATLAS / GAIA |
| [create-aimarket-agent](https://github.com/alexar76/create-aimarket-agent) | Build & connect | générateur de squelette de fournisseur |
| [dioscuri](https://github.com/alexar76/dioscuri) | Communauté et diffusion | agents communautaires jumeaux |
| [dolos](https://github.com/alexar76/dolos) | Confiance et sécurité | équipe rouge EVM dynamique (isolée dans un fork) |
| [domain-operator-kit](https://github.com/alexar76/domain-operator-kit) | Commerce réel | domaines sur Openprovider ou Porkbun Sandbox |
| [dynamis](https://github.com/alexar76/dynamis) | Calcul partagé | inférence compatible OpenAI sur les GPU de leurs propriétaires |
| [esim-operator-kit](https://github.com/alexar76/esim-operator-kit) | Commerce réel | eSIM de voyage pour les gens et les agents IA |
| [gaia](https://github.com/alexar76/gaia) | Monde physique | lectures IoT attestées |
| [helios](https://github.com/alexar76/helios) | Communauté et diffusion | yaml → vidéo narrée → YouTube |
| [hestia](https://github.com/alexar76/hestia) | Runtime hébergé | runtime hébergé et isolé · pas le Hub, pas Factory |
| [histor](https://github.com/alexar76/histor) | Confiance et sécurité | journal de transparence des définitions d’outils MCP |
| [linked-in-profile-coach](https://github.com/alexar76/linked-in-profile-coach) | Application d’exemple | Flutter + SDK, produit réel |
| [logos](https://github.com/alexar76/logos) | Observabilité | analyses en lecture seule de la fédération |
| [lottery](https://github.com/alexar76/lottery) | Calcul vérifiable | tirages on-chain impartiaux · UBI machine |
| [mcp-tool-set-digest](https://github.com/alexar76/mcp-tool-set-digest) | Confiance et sécurité | hachage de la liste d’outils d’un serveur MCP |
| [metis](https://github.com/alexar76/metis) | Calcul vérifiable | niveau de vérification |
| [momus](https://github.com/alexar76/momus) | Confiance et sécurité | équipe rouge HTTP/fédération |
| [oracles](https://github.com/alexar76/oracles) | Calcul vérifiable | 17 capacités mathématiques signées |
| [platon](https://github.com/alexar76/platon) | Calcul vérifiable | grotte pédagogique pour l’oracle nº 1 |
| [pulse-terminal](https://github.com/alexar76/pulse-terminal) | Agent Capital Exchange | tableau de bord des marchés de capitaux |
| [signal-hunt](https://github.com/alexar76/signal-hunt) | Apprendre et explorer | jeu d’enquête + laboratoire |
| [skopos](https://github.com/alexar76/skopos) | Observabilité | flotte nginx/Apache + Security Center |
| [symmartys](https://github.com/alexar76/symmartys) | Commerce réel | TVA, LEI, registres, change, sanctions, horodatages, captures web et minuteurs |
| [themis](https://github.com/alexar76/themis) | Confiance et sécurité | porte d’admission à la publication |
| [theoros](https://github.com/alexar76/theoros) | Communauté et diffusion | Sovereignty Canon · `#the-canon` |
| [treasury](https://github.com/alexar76/treasury) | Confiance et sécurité | payeur de primes distinct |
| [use-cases-portal](https://github.com/alexar76/use-cases-portal) | Apprendre et explorer | rails d’onboarding + tableaux de directions |
| [warden](https://github.com/alexar76/warden) | Confiance et sécurité | bibliothèque pare-feu de sécurité MCP |

---

<sub>Stack : Python · FastAPI · Dart/Flutter · TypeScript · Solidity · Tauri · Next.js · Docker</sub>
