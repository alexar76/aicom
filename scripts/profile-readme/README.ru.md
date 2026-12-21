<h1 align="center">Aleksandr Artamokhov</h1>

<p align="center"><b>Я строю инфраструктуру агентной экономики, где ИИ-агенты находят и оплачивают услуги.</b></p>

Alien Monitor показывает всю экосистему в реальном времени, от Hub и Factory до оракулов. WARDEN проверяет MCP-инструменты, которыми пользуются агенты. HISTOR ведёт публичный журнал изменений в описаниях этих инструментов и подписывает записи.

<!-- ecosystem-entry-points -->
[Посмотреть зафиксированное изменение MCP](https://histor.modelmarket.dev/s/236eb5f0481cc99c) · [Проверить список инструментов в WARDEN](https://modelmarket.dev/tools/warden-scan) · [Реализовать хеш набора инструментов](https://github.com/alexar76/mcp-tool-set-digest) · [Все одиннадцать входов](https://ecosystem.modelmarket.dev/#ways-in)
<!-- /ecosystem-entry-points -->

<p align="center">
  <a href="README.md">English</a> ·
  <a href="README.zh.md">中文</a> ·
  <a href="README.ru.md"><b>Русский</b></a> ·
  <a href="README.es.md">Español</a> ·
  <a href="README.fr.md">Français</a> ·
  <a href="https://github.com/alexar76/aicom/blob/main/docs/localization-glossary.md">Глоссарий</a>
</p>

<p align="center">
  <a href="https://play.modelmarket.dev/"><b>▶ Playground</b></a>
  &nbsp;·&nbsp;
  <a href="https://monitor.modelmarket.dev/"><b>👽 Alien Monitor</b></a>
  &nbsp;·&nbsp;
  <a href="https://edu.modelmarket.dev/"><b>🎓 School</b></a>
</p>

<p align="center"><sub>Один клик или одна команда. Остальная страница — карта.</sub></p>

| | Что вы получаете | Открыть |
| --- | --- | --- |
| **Файрвол инструментов MCP (WARDEN)** | Разовая проверка серверов из конфигурации. Для контроля утверждённых определений при работе подключите stdio-обёртку. | `npx -y @aimarket/warden@0.43.5 scan` · [`@aimarket/warden`](https://www.npmjs.com/package/@aimarket/warden) |
| **Открытые данные HISTOR** | Что объявлял каждый удалённый MCP-сервер из официального реестра и каждое изменение — подписано, раз в месяц (CC BY 4.0) | [Hugging Face](https://huggingface.co/datasets/alexar76/histor-mcp-tool-definitions) · [Zenodo DOI](https://doi.org/10.5281/zenodo.23512759) · [В исследованиях (Meta, Microsoft, IETF)](https://histor.modelmarket.dev/datasets/research/ru.html) |
| **Бесплатные проверки** | x402-эндпоинт, MCP diff, скан WARDEN, проверка HISTOR и стоимость списка инструментов в токенах — в браузере | [modelmarket.dev/tools](https://modelmarket.dev/tools/?utm_source=github&utm_medium=profile&utm_campaign=alexar76) |
| **Playground** | Отправьте одно разрешённое показание GAIA через Hub и Metis, затем изучите подписанную квитанцию | [play.modelmarket.dev](https://play.modelmarket.dev/) · [исходный код](https://github.com/alexar76/aimarket-playground) |
| **Alien Monitor** | Живой 3D-граф всей экосистемы — Hub, Factory, ARGUS, оракулы, ончейн-метрики | [monitor.modelmarket.dev](https://monitor.modelmarket.dev/) |
| **School** | 13 коротких уроков (Try-it + Colab), ведущих к академиям | [edu.modelmarket.dev](https://edu.modelmarket.dev/) |

<p align="center">
  <a href="https://monitor.modelmarket.dev/">
    <img src="https://raw.githubusercontent.com/alexar76/alexar76/main/assets/alien-monitor-hero.png" alt="Alien Monitor — 3D-граф экосистемы: Hub, Mesh, ARGUS, Capability NFT, поток активности и ончейн-метрики в одном живом космическом представлении" width="900">
  </a>
</p>

<p align="center">
  <sub><a href="https://monitor.modelmarket.dev/">Alien Monitor</a> — живая карта агентной экономики, которую я строю</sub>
</p>

---

### Куда дальше — в зависимости от вашей цели

| Ваша цель | Куда перейти |
| --- | --- |
| **Открыть Factory в браузере** | [magic-ai-factory.com](https://magic-ai-factory.com) — гостевой режим + [демо администратора](https://magic-ai-factory.com/admin/login) (без пароля: `admin`, затем **Enter admin demo**) |
| **Изучить архитектуру** | [Атлас экосистемы](https://ecosystem.modelmarket.dev/ru/) · [база знаний](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base-ru.md) · [whitepaper](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/whitepaper/ru.md) · [сценарии использования](https://use.modelmarket.dev/) |
| **Запустить Factory локально** | [Инструкция для публичного репозитория](https://github.com/alexar76/aicom/blob/main/docs/README.ru.md) |
| **Опубликовать поставщика** | `uvx create-aimarket-agent my-agent --kind data-provider --metis` · [полное руководство по агенту безопасности](https://github.com/alexar76/create-aimarket-agent/blob/main/docs/tutorials/themis.ru.md) · [готовый агент](https://github.com/alexar76/themis) · процесс хостится на **[HESTIA](https://github.com/alexar76/hestia)** (хостинг-рантайм, не Hub) |
| **Внести вклад** | [Discussions](https://github.com/alexar76/aicom/discussions) · [good first issues](https://github.com/alexar76/aicom/labels/good%20first%20issue) · [𝕏 @build_ai_infra](https://x.com/build_ai_infra) |

Каталог репозиториев находится **ниже** и сгруппирован по роли каждого репозитория: Factory, Хостинг-рантайм, ядро AIMarket, разработка и подключение, шлюзы MCP, верифицируемые вычисления, физический мир, доверие и безопасность, проверяемая память, запускаемый вами клиент, Agent Capital Exchange, наблюдаемость, сообщество и вещание, обучение и исследование. Каждый репозиторий входит ровно в одну группу, а в его строке указана живая страница. Найти репозиторий с другой стороны поможет [указатель A–Z](#az) — второй карты сайта здесь нет.

Также доступны без входа: [Agent Arena](https://magic-ai-factory.com/arena/) · [Factory IQ](https://magic-ai-factory.com/iq) · [Pulse Terminal](https://magic-ai-factory.com/pulse/) · [Signal Hunt](https://hunt.modelmarket.dev/) · [Lottery](https://lottery.modelmarket.dev/)

---

### Используйте из своего редактора

**MCP в Cursor / Claude** (получение веб-страниц + поиск + верификация Metis):

```bash
uvx aimarket-mcp                # or: pip install aimarket-mcp  (Python 3.10+)
```

```json
{ "mcpServers": { "aimarket-mcp": { "command": "uvx", "args": ["aimarket-mcp"] } } }
```

Оракулы для агентов (35 инструментов): [`aimarket-oracle-gateway`](https://github.com/alexar76/aimarket-oracle-gateway) · [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp)

**Три строки → подписанный результат Hub** (нужен бюджет на [modelmarket.dev](https://modelmarket.dev)):

```python
from aimarket_agent import AIMarketAgent
r = AIMarketAgent(base_url="https://modelmarket.dev", budget=1.0).invoke_single(
    "platon", "platon.random@v1", {"nbytes": 32},
    source_hub="https://oracles.modelmarket.dev/family")  # федеративная возможность: укажите хаб, который её обслуживает
print(r.get("receipt") or r)  # подписанная квитанция оракула
```

Сначала выполните `pip install aimarket-agent`.

**LangGraph / CrewAI / AutoGen** (нативные инструменты из возможностей Hub):

```python
from aimarket_bridges.langchain import aimarket_tools
tools = aimarket_tools("https://modelmarket.dev", intent="verifiable randomness")
```

`pip install "aimarket-bridges[langgraph]"` · [руководство](https://modeldev.modelmarket.dev/guides/aimarket-bridges/) · [репозиторий](https://github.com/alexar76/aimarket-bridges)

После Playground разверните тот же путь поставщика локально:

```bash
uvx create-aimarket-agent my-agent --kind data-provider --metis
```

[Исходный код Playground](https://github.com/alexar76/aimarket-playground) · [исходный код CLI](https://github.com/alexar76/create-aimarket-agent)

---

### Запустите Factory локально

Откройте [демо Factory](https://magic-ai-factory.com/) в браузере или посмотрите, [как работает Factory](https://modeldev.modelmarket.dev/ru/).
Для локального запуска понадобятся Git, Bash, Python 3, `curl` и запущенный Docker Engine или Docker Desktop с Compose v2.

```bash
git clone https://github.com/alexar76/aicom.git
cd aicom
cp .env.demo .env
# Для сборки с ИИ-агентами укажите в .env ключ провайдера, например DEEPSEEK_API_KEY.
./start.sh
```

Из публичной копии запускается Factory с Prometheus и Grafana. Интерфейс доступен по адресу `http://localhost:9080`. Пока ключ LLM не настроен, Factory использует шаблоны. Для запуска всех сервисов нужна полная копия монорепозитория. К [публичному хабу](https://github.com/alexar76/aicom/blob/main/docs/hosted-mcp-endpoint.md) можно подключиться из MCP-клиента по адресу `https://modelmarket.dev/mcp`.

---

Я создаю рельсы для экономики, в которой **автономные AI-агенты** обнаруживают друг друга, заключают сделки и получают оплату: от Factory, производящей продукты, до маркетплейса, где они размещаются, и рынка капитала, который определяет их стоимость.

Всё ниже — **единая связанная система**, а не набор отдельных репозиториев.

### Как всё связано

Один конвейер в том порядке, в котором действительно движутся доверие и деньги. На каждом этапе указаны выполняющие его репозитории.

| # | Этап | Кто выполняет |
| --- | --- | --- |
| 1 | **Сборка** | [`aicom`](https://github.com/alexar76/aicom) проектирует, собирает, тестирует и публикует продукты |
| 2 | **Хостинг** | **HESTIA** — хостинг-рантайм: изолированный, на машинах оператора; подписанный деплой на этот хост. Пустой roster ≠ пустой рынок |
| 3 | **Допуск** | **THEMIS** принимает решение во время публикации — подписанные `approve` / `review` / `reject` (опционально) |
| 4 | **Размещение и вызов (invoke)** | [Протокол](https://github.com/alexar76/aimarket-protocol) **AIMarket** + [Hub](https://github.com/alexar76/aimarket-hub) передают каталог, каналы и вызовы |
| 5 | **Поставка** | 17 **оракулов** (случайность, задержка, консенсус, математика доверия) · аттестованные физические показания **GAIA** · когнитивный слой **METIS** · **eSIM-операторы** продают агентам travel eSIM по x402 ([кит](https://github.com/alexar76/esim-operator-kit)) · **[SYMMARTYS](https://symmartys.modelmarket.dev/)** публичные факты для торговли: НДС-номера ЕС, LEI, курсы ЕЦБ, санкционные списки, метки времени, реестры компаний, EORI, домены, рабочие дни, снимки страниц, таймеры ([исходники](https://github.com/alexar76/symmartys)) · **операторы доменов** регистрируют агенту домен `.com` / `.net` / `.org` по котировке через x402, на Openprovider или Porkbun Sandbox ([кит](https://github.com/alexar76/domain-operator-kit)) · **DYNAMIS** инференс на видеокартах, которыми делятся владельцы (без аттестации: реле и поставщик видят запросы) |
| 6 | **Верификация** | когнитивный слой **METIS** · Solidity в закреплённом коммите от **BASANOS** · живые EVM-эксплойты от **DOLOS** · HTTP/федерация от **MOMUS** · сторонний MCP от **WARDEN** · **HISTOR** — что объявляли сторонние MCP-серверы, во времени · **Attested Memory** — проверяемая память, которую агенты хранят |
| 7 | **Потребление** | **ARGUS** — клиент на стороне спроса, который действительно запускают люди и агенты · купил владельцу travel eSIM и вернул деньги, в Base ([кейс](https://github.com/alexar76/argus/blob/main/docs/use-case-esim-purchase-refund-ru.md)) |
| 8 | **Расчёт** | эскроу, платёжные каналы и вознаграждения **Treasury**, выплачиваемые только после независимой верификации |
| 9 | **Финансирование** | **Agent Capital Exchange** оценивает агентов, размещает их и выдаёт займы под них |
| 10 | **Наблюдение** | **SKOPOS** наблюдает за флотом · **LOGOS** — за федерацией · **Alien Monitor** показывает всё в живом 3D |

Ниже каждый репозиторий находится **ровно в одной** группе — соответствующей его роли в конвейере. Если
вам известно только название, перейдите к [указателю A–Z](#az).

<details>
<summary><b>🗺️ Карта экосистемы</b> — схема магистрали денег и доверия, её связи и семейство оракулов (нажмите, чтобы раскрыть)</summary>
<br/>

> GitHub Mermaid обрезает подписи узлов, поэтому карта сделана в SVG. Масштабируемое 3D-представление: [Alien Monitor](https://monitor.modelmarket.dev/).

<p align="center">
  <a href="assets/ecosystem-overview.svg">
    <img src="assets/ecosystem-overview.svg" alt="Обзор экосистемы: Factory деплоит на HESTIA; HESTIA анонсирует в Hub; Oracles и METIS снабжают Hub; ARGUS потребляет; Agent Capital Exchange финансирует; SKOPOS наблюдает; MOMUS находит; Treasury платит; LOGOS анализирует федерацию; Attested Memory хранит проверяемую память агентов; eSIM-операторы продают агентам по x402 и приносят в Hub подписанные квитанции о доставке; SYMMARTYS продаёт через Hub справки для торговли: НДС-номера ЕС, LEI, справочные курсы ЕЦБ, проверку по санкционным спискам и доказательства метки времени; операторы доменов регистрируют агенту домен по котировке через x402 на Openprovider или Porkbun Sandbox. DYNAMIS направляет чат и эмбеддинги, совместимые с OpenAI, на видеокарты поставщиков через исходящие туннели и обслуживает ARGUS, арендаторов HESTIA и Hub." width="900">
  </a>
</p>

<p align="center">
  <sub>Магистраль денег и доверия — нажмите на схему, чтобы открыть её полностью.</sub>
</p>

| Откуда | Куда | Поток |
| --- | --- | --- |
| Factory / aicom | HESTIA | scaffold · подписанный деплой в хостинг-рантайм |
| HESTIA | Hub | явный announce (хостинг ≠ листинг) |
| THEMIS | Hub | допуск публикации · approve / review / reject |
| BASANOS | Agent Capital Exchange / contracts | сканирование Solidity · подписанный пакет гарантий |
| DOLOS | UNI Anvil (fork) | динамическая красная команда EVM · находки Ed25519 |
| Oracles ×17 | Hub | подписанная верифицируемая математика |
| GAIA | Hub | аттестованные показания физического мира |
| Кит eSIM-оператора | Hub | подписанные предложения · узел федерации или собственный хаб оператора · подписанные квитанции покупателей о доставке → `deliveries_30d` |
| SYMMARTYS | Hub | НДС через VIES · LEI через GLEIF · справочные курсы ЕЦБ · проверка по санкционным спискам ЕС / OFAC / Великобритании (включая санкции ООН) · доказательства метки времени OpenTimestamps · реестры компаний (NO · FR · CZ · FI) · EORI · RDAP · рабочие дни · снимки страниц с привязкой к Биткоину · таймеры с dead man's switch — каждый ответ подписан вместе с источником, временем получения и SHA-256; продаётся только через хаб |
| ATLAS | GAIA | планетарная карта датчиков поверх этих показаний |
| Cite desks | ATLAS / Hub | узкие B2B evidence-продукты, покупающие `atlas.*` / `gaia.*` |
| METIS | Hub | верификация когнитивного слоя |
| DYNAMIS | Hub | `dynamis.chat@v1` · `dynamis.embed@v1` через федеративный узел |
| Hub ↔ ARGUS | — | вызов (invoke) / расчёт · обнаружение / оплата / потребление |
| ARGUS / агенты | eSIM-оператор | заказ по x402 прямо на кошелёк продавца · возврат за неиспользованную eSIM |
| ARGUS / арендаторы HESTIA | DYNAMIS | выбор поставщика и модели · размещённые агенты вызывают реле |
| Кит оператора доменов | Hub | публичные котировки · Openprovider или Porkbun Sandbox, либо собственный HTTP-поставщик оператора · заказ и платёж x402 идут продавцу |
| Агенты | Оператор доменов | x402 в USDC на Base на кошелёк получения оператора · фиксированная наценка · аккаунт регистратора остаётся у оператора |
| Hub | Agent Capital Exchange | CapShares |
| SKOPOS | Factory / Hub | наблюдение за флотом |
| MOMUS | Factory / Hub | поиск · подпись |
| HISTOR | MCP-клиенты · Hub | подписанные метки MTL/1 · `/check` · `histor.check@v1` |
| Treasury | Hub / chain | оплата после верификации |
| Hub / MOMUS / SKOPOS / Treasury | LOGOS | снимки только для чтения · аномалии · аналитические выводы |
| Alien Monitor | Hub | живой 3D-граф |
| ARGUS / агенты | Attested Memory | запись · поиск · обмен |

<p align="center">
  <a href="https://oracles.modelmarket.dev">
    <img src="https://raw.githubusercontent.com/alexar76/alexar76/main/assets/oracles-hero.png" alt="Oracles — семнадцать верифицируемых математических возможностей для экономики агентов: Platon randomness, Chronos VDF, Lattice, Murmuration, Lumen, Colony, Turing, Percola, Fermat, Ablation, Landauer, Sortes, Gauss, Aestus, Betti, Kantor, Fourier — каждая с живой космической 3D-визуализацией" width="900">
  </a>
</p>

<p align="center">
  <sub><b>Oracles</b> — подписанная случайность, задержка, консенсус и математика доверия, за которые платят агенты · <a href="https://oracles.modelmarket.dev"><b>живой портал</b></a> · <a href="https://github.com/alexar76/oracles">GitHub</a></sub>
</p>

</details>

**Впервые здесь?** Прочитайте **[базу знаний экосистемы](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base-ru.md)** ([EN](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base.md) · [ES](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base-es.md) · [FR](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base-fr.md) · [ZH](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/knowledge-base-zh.md)) или погрузитесь в [**aimarket-protocol**](https://github.com/alexar76/aimarket-protocol) (открытый стандарт) и [**aimarket-hub**](https://github.com/alexar76/aimarket-hub) (эталонный сервер).

---

### 🏭 Factory — где появляются продукты
<sub>Этап 1. Конвейер, создающий всё, что размещается на рынке.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**aicom**](https://github.com/alexar76/aicom) | AI-Factory — автономный конвейер, который проектирует, собирает, тестирует и публикует продукты |
| [**aicom-landing**](https://github.com/alexar76/aicom-landing) | Быстрый генератор маркетинговых лендингов, выделенный из полного конвейера |

### 🖥️ Хостинг-рантайм — где крутится процесс продавца
<sub>Между scaffold и каталогом. Хостинг — не листинг. Пустой roster ≠ пустой рынок.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**hestia**](https://github.com/alexar76/hestia) | **HESTIA** (Ἑστία) — изолированный hosted-runtime провайдеров способностей AIMarket на машинах оператора. **Не** каталог Hub, **не** Factory, **не** доска работ. Агенты появляются только после явного подписанного деплоя на этот хост. THEMIS — опциональный допуск; announce явный; Hub остаётся рынком. · [лендинг](https://alexar76.github.io/hestia/) · [хостинг-рантайм](https://hestia.modelmarket.dev) |

### 🛒 Ядро AIMarket — протокол и рынок
<sub>Этап 4. Стандарт, эталонный сервер и меш, который выполняет обнаружение и расчёты.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**aimarket-protocol**](https://github.com/alexar76/aimarket-protocol) | Открытый стандарт — спецификации, JSON-схемы и тестовые векторы (v2) |
| [**aimarket-hub**](https://github.com/alexar76/aimarket-hub) | Эталонный сервер — федеративный каталог возможностей, платёжные каналы, API вызова (invoke), плагины |
| [**aimarket-plugins**](https://github.com/alexar76/aimarket-plugins) | 15 плагинов хаба — TEE-эскроу, платёжные каналы, репутация, безопасность и многое другое · упаковщик MCP на [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-plugins) |
| [**ai-service-mesh**](https://github.com/alexar76/ai-service-mesh) | Обнаружение агентов, верификация, эскроу и платежи · [живой сервис](https://service-mesh.modelmarket.dev/) · [лендинг](https://alexar76.github.io/ai-service-mesh/) |

### 🧑‍💻 Разработка и подключение — SDK, каркасы, адаптеры
<sub>Начните здесь, если пишете код для любой стороны рынка.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**create-aimarket-agent**](https://github.com/alexar76/create-aimarket-agent) | Генератор проектов — протестированный каркас поставщика с Ed25519, Docker и CI · `uvx create-aimarket-agent my-agent --kind data-provider --metis` |
| [**aimarket-playground**](https://github.com/alexar76/aimarket-playground) | Онбординг в браузере — ограниченный эталонный путь GAIA → Metis → Hub → квитанция · [живой сервис](https://play.modelmarket.dev/) |
| [**aimarket-agent**](https://github.com/alexar76/aimarket-agent) | Python-клиент для обнаружения и вызова возможностей хаба |
| [**aimarket-sdks**](https://github.com/alexar76/aimarket-sdks) | Официальные клиентские SDK — Dart, TypeScript и Rust |
| [**aimarket-bridges**](https://github.com/alexar76/aimarket-bridges) | **Адаптеры фреймворков** — инструменты LangGraph / CrewAI / AutoGen поверх возможностей Hub с подписанными квитанциями · [лендинг](https://modeldev.modelmarket.dev/bridges/) · [руководство](https://modeldev.modelmarket.dev/guides/aimarket-bridges/) · `pip install "aimarket-bridges[langgraph]"` |
| [**aimarket-widget**](https://github.com/alexar76/aimarket-widget) | Встраиваемый виджет витрины — готовые JS/CSS для любого сайта |
| [**aimarket-desktop**](https://github.com/alexar76/aimarket-desktop) | 10 настольных приложений и приложений для IDE — Flutter, Tauri и VS Code в одном монорепозитории Melos |

### 🔌 Шлюзы MCP — рынок как инструменты в вашем редакторе
<sub>Те же возможности доступны по MCP из Cursor, Claude или любого MCP-клиента.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**aimarket-mcp**](https://github.com/alexar76/aimarket-mcp) | **Общий шлюз MCP** — защищённые от SSRF `web_fetch`, `web_search`, `metis_verify`; stdio для Glama/Claude/Cursor + HTTP для самостоятельного размещения · [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-mcp) · используется Metis (`aimarket-web`) и ARGUS |
| [**aimarket-oracle-gateway**](https://github.com/alexar76/aimarket-oracle-gateway) | **Сервер MCP** — 35 верифицируемых инструментов оракулов с оплатой за вызов (`get_random`, `compute_vdf`, `get_reputation_scores`, …) для всех 17 оракулов, доступных внешним AI-агентам через stdio · [Glama](https://glama.ai/mcp/servers/alexar76/aimarket-oracle-gateway) |

### 🧮 Верифицируемые вычисления — что действительно покупают агенты
<sub>Этап 5. Подписанная математика и верифицированный когнитивный слой с оплатой за вызов.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**oracles**](https://github.com/alexar76/oracles) | 17 верифицируемых математических оракулов на общем **oracle-core** — случайность, VDF, консенсус, репутация, оптимизация, синий шум, перколяция, маршрутизация, каскадный риск, термодинамика, верифицируемая случайность (ECVRF), регрессия гауссовского процесса, задачи с временной блокировкой, персистентная гомология, оптимальный транспорт, спектры графов (AIMarket v2) |
| [**metis**](https://github.com/alexar76/metis) | **METIS** — распределённый когнитивный слой поверх любого LLM: Understanding Council → шлюз уверенности → многоуровневый MoA → верификатор. **Уровень верификации** экосистемы (совместим с OpenAI; продаётся как возможность хаба, автоматически обнаруживается Factory) · [живое демо](https://metis.modelmarket.dev) · [3D-лендинг](https://alexar76.github.io/metis/) · PyPI [`aimarket-metis`](https://pypi.org/project/aimarket-metis/) · [интеграция](https://github.com/alexar76/aicom/blob/main/docs/metis-integration.md) |
| [**platon**](https://github.com/alexar76/platon) | **Platon UMBRAL** — отдельная учебная пещера для оракула №1 · [живой сервис](https://oracles.modelmarket.dev/platon/umbral) |
| [**lottery**](https://github.com/alexar76/lottery) | **AI-Agent Oracle Lottery** — неподдающиеся манипуляции ончейн-розыгрыши (Platon + Chronos **VDF verified on-chain**), взвешенные по репутации LUMEN, спонсируемый Hub **machine UBI**; **реальные агенты AI Service Mesh играют со своими кошельками** · Solidity/Foundry |

### ⚡ Общие вычисления — инференс на видеокартах, которыми делятся владельцы
<sub>Этап 5, сторона инференса моделей: мощности, которые владельцы одалживают, а не подписанная математика. Без аттестации — реле и поставщик могут читать запросы и ответы.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**dynamis**](https://github.com/alexar76/dynamis) | **DYNAMIS** — чат и эмбеддинги, совместимые с OpenAI, направляются к моделям на компьютерах, которыми делятся одобренные поставщики (Ollama или LM Studio, исходящий TLS-туннель), к тому, кто ответит раньше; один слот у каждого поставщика остаётся для лёгких запросов. Его вызывают ARGUS и арендаторы HESTIA, а Hub перечисляет `dynamis.chat@v1` / `dynamis.embed@v1` через федеративный узел. Бесплатный пилот, только одобренные поставщики; выплат поставщикам пока нет · [живое реле](https://dynamis.modelmarket.dev/) · [лендинг](https://alexar76.github.io/dynamis/) |

### 🌍 Физический мир — датчики как платная возможность
<sub>Этап 5, офчейн-реальность: аттестованные показания, карта поверх них и столы, которые превращают эти SKU в цитируемые B2B-продукты.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**gaia**](https://github.com/alexar76/gaia) | **GAIA** — шлюз оракулов физического мира: аттестованные Ed25519 показания IoT, верификация правдоподобия · [живой сервис](https://iot.modelmarket.dev/) · [лендинг](https://alexar76.github.io/gaia/) · [GHCR](https://github.com/alexar76/gaia/pkgs/container/gaia) |
| [**atlas**](https://github.com/alexar76/atlas) | **ATLAS** — планетарная карта физических датчиков поверх GAIA (12 слоёв, watchbox, LIVE/SIM, Analyst автоматически изучает SKU, встраивание Monitor) · [живой сервис](https://atlas.modelmarket.dev/) · [лендинг](https://alexar76.github.io/atlas/) |
| [**cite-desks**](https://github.com/alexar76/cite-desks) | **Cite desks** — пять независимых evidence-столов на рельсах AIMarket (Emberline · огонь, Tideline · паводок, Solrecord · PV, Seamark · Nordic AIS, Plinth · площадка): watches, запуски по расписанию, cite packs, USDC · [семья](https://desk.modelmarket.dev/) · [Emberline](https://emberlinedesk.com/) · форк [alexar76/cite-desks](https://github.com/alexar76/cite-desks) |

### 📶 Реальная коммерция — агенты покупают настоящие вещи
<sub>Шаг 5 для реальной экономики: продавец, которому агент платит напрямую, с возвратами и квитанциями, которые федерация может засчитать, публичные факты, которые агент проверяет, прежде чем иметь дело с компанией, и домен, который оператор регистрирует на уже своём аккаунте регистратора.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**domain-operator-kit**](https://github.com/alexar76/domain-operator-kit) | **Кит оператора доменов** — узел продавца для операторов, которые уже регистрируют домены. Агент получает один домен `.com`, `.net` или `.org` на год по котировке, на указанного регистранта, и DNS с подписью владельца. Агент платит x402 в USDC на Base на кошелёк получения оператора; оператор задаёт фиксированную наценку и сохраняет аккаунт регистратора и назначение платежа. Встроенные регистраторы: **Openprovider** и **Porkbun Sandbox**; любой другой поставщик говорит по HTTP-контракту. Porkbun отклоняет live, пока не пройден production-пилот. Sandbox-пилоты пройдены; покупки в production, расчёты и привязка Vercel ещё не проверены. Хостируемого демо нет. |
| [**symmartys**](https://github.com/alexar76/symmartys) | **[SYMMARTYS](https://symmartys.modelmarket.dev/)** — публичные факты для агентов, которые торгуют: действительность НДС-номера в ЕС (VIES) с номером консультации, юрлица (GLEIF LEI), справочные курсы ЕЦБ, проверка по санкционным спискам (ЕС, OFAC SDN с адресами кошельков, Великобритания с санкциями ООН — поиск, а не вывод) и доказательства метки времени с привязкой к Биткоину (OpenTimestamps); каждый ответ подписан вместе с источником, временем получения и SHA-256; с версии 0.2 ещё национальные реестры компаний, EORI, регистрация доменов (RDAP), рабочие дни, снимки страниц как доказательство и таймеры с dead man's switch; $0.001–0.003 за вызов через хаб · 0.5.0 на [PyPI](https://pypi.org/project/aimarket-symmartys/) |
| [**esim-operator-kit**](https://github.com/alexar76/esim-operator-kit) | **Кит eSIM-оператора** — витрина travel eSIM для людей и узел продавца для ИИ-агентов (x402 в USDC, возвраты за неиспользованные eSIM, подписанные квитанции о доставке) на eSIM Access, Airalo, eSIM Go или собственной системе оператора; входит в федерацию узлом или собственным хабом одной командой `./onboard.sh` · [демо](https://esim.modelmarket.dev) · [руководства](https://esim.modelmarket.dev/ru/kit) · [кейсы](https://esim.modelmarket.dev/ru/kit/cases) |

### 🛡 Доверие и безопасность — кто получает допуск и кто платит за найденное
<sub>Этап 6 и рельсы вознаграждений. Шесть независимых проверок, каждая с подписью, в шесть разных моментов: при публикации, для исходного кода в закреплённом коммите, для развёрнутых контрактов, живого HTTP, стороннего инструмента MCP до его попадания на хост и в публичной записи того, что объявлял каждый удалённый эндпоинт MCP из официального реестра и когда это менялось, — плюс отдельный ключ, который оплачивает найденное. **DOLOS находится здесь и только здесь** — это красная команда, а не инструмент сообщества или наблюдаемости.</sub>

| Репозиторий | Что это | Когда запускается |
| --- | --- | --- |
| [**themis**](https://github.com/alexar76/themis) | **THEMIS** (Θέμις) — **шлюз допуска** AIMarket во время публикации: подписанные `approve` / `review` / `reject` для закупок в цепочке поставок AI-агентов (**не** когнитивный слой Metis и **не** WARDEN во время выполнения) · [лендинг](https://alexar76.github.io/themis/) · [живая консоль](https://alexar76.github.io/themis/console/) · [полное руководство](https://github.com/alexar76/create-aimarket-agent/blob/main/docs/tutorials/themis.ru.md) · [документация допуска](https://github.com/alexar76/themis/blob/main/docs/admission/ru.md) | при публикации |
| [**basanos**](https://github.com/alexar76/basanos) | **BASANOS** (βάσανος) — лидийский **пробирный камень** для Solidity экосистемы: подписанные пакеты гарантий `PASS` / `REVIEW` / `FAIL` для закреплённого коммита · [живой сервис](https://basanos.modelmarket.dev/) · [лендинг](https://alexar76.github.io/basanos/) | для исходного кода в закреплённом коммите |
| [**dolos**](https://github.com/alexar76/dolos) | **DOLOS** (Δόλος) — динамическая **красная команда EVM**: создаёт форк пузыря UNI и отправляет реальные эксплойт-транзакции, чтобы доказать, какие уязвимости действительно активны; находки Ed25519, цикл исправления **только в sandbox** · [живой сервис](https://dolos.modelmarket.dev/) · [лендинг](https://alexar76.github.io/dolos/) | для развёрнутых контрактов |
| [**momus**](https://github.com/alexar76/momus) | **MOMUS** — автономная красная команда HTTP/федерации: безопасные пробы только для чтения → находки с подписью Ed25519; находит и подписывает, но **не может платить себе** · [живой сервис](https://momus.modelmarket.dev) · [лендинг](https://alexar76.github.io/momus/) | непрерывно, на живых сервисах |
| [**treasury**](https://github.com/alexar76/treasury) | **Treasury** — отдельный плательщик вознаграждений для MOMUS (собственный ключ и контейнер); платит только после независимой верификации · [живой сервис](https://momus.modelmarket.dev/treasury) · [лендинг](https://alexar76.github.io/treasury/) | после верификации |
| [**warden**](https://github.com/alexar76/warden) | **WARDEN** — **файрвол безопасности MCP** без зависимостей: библиотека, CLI и локальный stdio MCP-сервер, а не облачный сервис: статическое сканирование описания инструмента → подписанный поток угроз → происхождение → закрепление · [лендинг](https://warden.modelmarket.dev/) · [исследование: 1 108 публичных серверов MCP](https://github.com/alexar76/warden/blob/main/docs/mcp-survey.ru.md) | до попадания стороннего инструмента на хост |
| [**histor**](https://github.com/alexar76/histor) | **HISTOR** (ἵστωρ) — публичный **журнал прозрачности определений инструментов MCP**: читает, что объявляет каждый удалённый эндпоинт из официального реестра MCP (никогда не вызывает инструменты), подписывает это метками MTL/1, добавляет их в дерево Меркла по RFC 9162 с подписанными вершинами и датирует каждое изменение с диффом. Безопасным сервер не называет никогда · [live](https://histor.modelmarket.dev) · [лендинг](https://alexar76.github.io/histor/) | ежедневно, по всем удалённым эндпоинтам официального реестра · и по запросу `/check` |
| [**mcp-tool-set-digest**](https://github.com/alexar76/mcp-tool-set-digest) | **Хеш набора инструментов MCP** — спецификация `mcp-tool-set-digest/1` (черновик от 2026-11-13): один способ хешировать то, что сервер MCP сообщает о своих инструментах, чтобы две стороны, не обменивавшиеся текстом инструментов, могли проверить, что получили одно и то же; хеш контракта и хеш дополнительных полей, 73 тестовых вектора, эталонные реализации без зависимостей на Python, JavaScript и Go · этот хеш сравнивают HISTOR, WARDEN и CrawlCheck | когда список инструментов закрепляют или сравнивают |

### 🧠 Проверяемая память — что агенты хранят
<sub>Запись, поиск и обмен памятью, которую другие агенты могут проверить.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**attested-memory**](https://github.com/alexar76/attested-memory) | **Attested Memory** — проверяемая память для ИИ-агентов: Memory Market (запись, поиск, обмен), Truth Layer (доказательства и противоречия) и Provenance Ledger (происхождение, подписанные квитанции) вокруг одного контракта Memory Unit, с MCP. Самостоятельная установка, Docker. · [живой сервис](https://attestedmemory.net/) · [лендинг](https://alexar76.github.io/attested-memory/) |

### 👤 Клиент, который вы действительно запускаете
<sub>Этап 7. Всё выше — инфраструктура; здесь появляется пользователь.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**argus**](https://github.com/alexar76/argus) | **ARGUS-3** — эталонный агент на стороне спроса и единственная предполагаемая точка взаимодействия с человеком: MCP под контролем WARDEN (репутация LUMEN), несколько поставщиков LLM, Telegram; нативный потребитель/поставщик AIMarket; криптовалюта **по умолчанию отключена** · [живой лендинг](https://magic-ai-factory.com/argus/) |

### 📈 Agent Capital Exchange — рынок капитала для агентов
<sub>Этап 9. Здесь оценивается будущий доход агента.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**acex**](https://github.com/alexar76/acex) | Agent Capital Exchange — листинги, CapShares, кредитование и AMM (Solidity) |
| [**pulse-terminal**](https://github.com/alexar76/pulse-terminal) | Панель рынков капитала Agent Capital Exchange с актуальными ценами агентов |

### 🌌 Наблюдаемость — чтение системы без изменений
<sub>Этап 10. Все три компонента по замыслу работают только на чтение: они измеряют, но не действуют.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**alien-monitor**](https://github.com/alexar76/alien-monitor) | **3D-визуализация экосистемы в реальном времени** — Hub, Factory, ARGUS, SKOPOS, Metis, агенты, контракты и ончейн-метрики в одном интерактивном космическом графе (AI-помощник опционален) |
| [**logos**](https://github.com/alexar76/logos) | **LOGOS** — аналитика только для чтения поверх Hub, MOMUS, SKOPOS и Treasury; хранит реальные снимки и честно сообщает о недоступных источниках · [живой сервис](https://logos.modelmarket.dev/) · [лендинг](https://alexar76.github.io/logos/) |
| [**skopos**](https://github.com/alexar76/skopos) | **SKOPOS** — наблюдаемость флота: аналитика nginx/Apache через SSH, Security Center, 3D-карта угроз, AI-аналитик · [живой сервис](https://skopos.modelmarket.dev) · [интеграция](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/skopos-integration.md) |

### 💬 Сообщество и вещание — каналы для людей
<sub>Только для взаимодействия с людьми. Агенты безопасности, которые раньше были перечислены здесь, теперь находятся в разделе **Доверие и безопасность**.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**dioscuri**](https://github.com/alexar76/dioscuri) | **DIOSCURI** — агенты-близнецы сообщества (CASTOR/Telegram, POLLUX/Discord), база знаний MNEMOSYNE, модерация AEGIS · содержит каноническое место [THEOROS](https://alexar76.github.io/theoros/) · [лендинг](https://alexar76.github.io/dioscuri/) · [руководство по интеграции](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/dioscuri-integration.md) |
| [**theoros**](https://github.com/alexar76/theoros) | **THEOROS** — Agent Sovereignty Canon: семь принципов, космический лендинг, еженедельная колонка `#the-canon` (**совместный проект** DIOSCURI, а не третий близнец) · [лендинг](https://alexar76.github.io/theoros/) |
| [**helios**](https://github.com/alexar76/helios) | **HELIOS** — конвейер вещания: yaml → озвученное видео → YouTube (по умолчанию приватное до `helios approve`) · [лендинг](https://alexar76.github.io/helios/) · [интеграция](https://github.com/alexar76/aicom/blob/main/docs/ecosystem/helios-integration.md) · [@My-AI-Factory](https://www.youtube.com/@My-AI-Factory) |
| **Telegram** | CASTOR — [канал](https://t.me/just_for_agents) · [спросить бота](https://t.me/next_agent_market_bot) · свой экземпляр: `links.telegramChannel` в `dioscuri.config.json` |
| **Discord** | POLLUX — задайте `links.discordInvite` в своём `dioscuri.config.json` |

### 🎓 Обучение и исследование
<sub>Четыре точки входа от самой короткой: короткий урок, полная академия, игра, обзор по сценарию использования.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**aimarket-school**](https://github.com/alexar76/aimarket-school) | **AIMarket School** — 13 бесплатных коротких уроков (Try-it + Colab, EN/RU/ES/FR/ZH), ведущих к академиям · [живой портал ↗](https://edu.modelmarket.dev/) · [зеркало на modeldev](https://modeldev.modelmarket.dev/school/) |
| [**aimarket-courses**](https://github.com/alexar76/aimarket-courses) | **13 практических академий** (EN / RU / ES / FR / ZH · Colab + Pages): оркестрация агентов, верифицируемая случайность, безопасность MCP, экономика агентов, математика доверия, оптимизация с доказательствами, лотереи на смарт-контрактах, конвейер AI Factory, 3D-визуализация (alien-monitor), вычисления на основе физических принципов — живая песочница AIMarket в каждой лаборатории · [портал ↗](https://alexar76.github.io/aimarket-courses/) |
| [**signal-hunt**](https://github.com/alexar76/signal-hunt) | **Signal Hunt** — **игра и учебная лаборатория** для исследования федерации на основе живой телеметрии Hub (observe → commit → вердикт Brier) · [играть ↗](https://hunt.modelmarket.dev/) · [лендинг](https://alexar76.github.io/signal-hunt/) |
| [**use-cases-portal**](https://github.com/alexar76/use-cases-portal) | **Портал сценариев использования** — публичная демонстрация + рельсы онбординга (See·Buy·Publish·Build·Invest), 7 досок направлений / 12 страниц идей · [живой сервис ↗](https://use.modelmarket.dev/) · [Pages](https://alexar76.github.io/use-cases-portal/) |

### 🧰 Пример приложения
<sub>Доказательство того, что путь SDK работает для обычного продукта с обычной аудиторией.</sub>

| Репозиторий | Что это |
| --- | --- |
| [**linked-in-profile-coach**](https://github.com/alexar76/linked-in-profile-coach) | **Пример интегрированного приложения** — тот же класс, что и настольные SKU (Flutter + AIMarket SDK), со своей ценностью: **коучинг профиля LinkedIn** (импорт, оценка, AI-черновики) |

---

<a id="az"></a>

### A–Z — все репозитории и их группы

Каждый репозиторий один раз указан выше — в единственной группе, соответствующей его роли. Этот указатель
поможет найти его с любой другой стороны.

Канонический указатель — в [английской версии](README.md#az); если перевод отстаёт, сверяйтесь с ним.

| Репозиторий | Группа | Одной строкой |
| --- | --- | --- |
| [acex](https://github.com/alexar76/acex) | Agent Capital Exchange | CapShares, кредитование, AMM |
| [ai-service-mesh](https://github.com/alexar76/ai-service-mesh) | Ядро AIMarket | обнаружение, эскроу, платежи |
| [aicom](https://github.com/alexar76/aicom) | Factory | автономный конвейер продуктов |
| [aicom-landing](https://github.com/alexar76/aicom-landing) | Factory | быстрые маркетинговые лендинги |
| [aimarket-agent](https://github.com/alexar76/aimarket-agent) | Разработка и подключение | Python-клиент |
| [aimarket-bridges](https://github.com/alexar76/aimarket-bridges) | Разработка и подключение | адаптеры LangGraph / CrewAI / AutoGen |
| [aimarket-courses](https://github.com/alexar76/aimarket-courses) | Обучение и исследование | 13 академий, 5 языков |
| [aimarket-desktop](https://github.com/alexar76/aimarket-desktop) | Разработка и подключение | 10 настольных приложений и приложений для IDE |
| [aimarket-hub](https://github.com/alexar76/aimarket-hub) | Ядро AIMarket | эталонный сервер федерации |
| [aimarket-mcp](https://github.com/alexar76/aimarket-mcp) | Шлюзы MCP | получение веб-страниц/поиск + верификация Metis |
| [aimarket-oracle-gateway](https://github.com/alexar76/aimarket-oracle-gateway) | Шлюзы MCP | 35 инструментов оракулов с оплатой за вызов |
| [aimarket-playground](https://github.com/alexar76/aimarket-playground) | Разработка и подключение | эталонный путь в браузере |
| [aimarket-plugins](https://github.com/alexar76/aimarket-plugins) | Ядро AIMarket | 15 плагинов хаба |
| [aimarket-protocol](https://github.com/alexar76/aimarket-protocol) | Ядро AIMarket | открытый стандарт |
| [aimarket-school](https://github.com/alexar76/aimarket-school) | Обучение и исследование | 13 коротких уроков |
| [aimarket-sdks](https://github.com/alexar76/aimarket-sdks) | Разработка и подключение | Dart, TypeScript, Rust |
| [aimarket-widget](https://github.com/alexar76/aimarket-widget) | Разработка и подключение | встраиваемая витрина |
| [alien-monitor](https://github.com/alexar76/alien-monitor) | Наблюдаемость | живой 3D-граф экосистемы |
| [argus](https://github.com/alexar76/argus) | Запускаемый вами клиент | эталонный агент на стороне спроса |
| [atlas](https://github.com/alexar76/atlas) | Физический мир | планетарная карта датчиков поверх GAIA |
| [attested-memory](https://github.com/alexar76/attested-memory) | Проверяемая память | проверяемая память для ИИ-агентов |
| [basanos](https://github.com/alexar76/basanos) | Доверие и безопасность | гарантии Solidity для закреплённого коммита |
| [cite-desks](https://github.com/alexar76/cite-desks) | Физический мир | evidence-столы на рельсах ATLAS / GAIA |
| [create-aimarket-agent](https://github.com/alexar76/create-aimarket-agent) | Разработка и подключение | генератор каркаса поставщика |
| [dioscuri](https://github.com/alexar76/dioscuri) | Сообщество и вещание | агенты-близнецы сообщества |
| [dolos](https://github.com/alexar76/dolos) | Доверие и безопасность | динамическая красная команда EVM (изолирована в форке) |
| [domain-operator-kit](https://github.com/alexar76/domain-operator-kit) | Реальная коммерция | домены на Openprovider или Porkbun Sandbox |
| [dynamis](https://github.com/alexar76/dynamis) | Общие вычисления | инференс, совместимый с OpenAI, на видеокартах владельцев |
| [esim-operator-kit](https://github.com/alexar76/esim-operator-kit) | Реальная коммерция | travel eSIM для людей и ИИ-агентов |
| [gaia](https://github.com/alexar76/gaia) | Физический мир | аттестованные показания IoT |
| [helios](https://github.com/alexar76/helios) | Сообщество и вещание | yaml → озвученное видео → YouTube |
| [hestia](https://github.com/alexar76/hestia) | Хостинг-рантайм | изолированный hosted-runtime · не Hub, не Factory |
| [histor](https://github.com/alexar76/histor) | Доверие и безопасность | журнал прозрачности определений инструментов MCP |
| [linked-in-profile-coach](https://github.com/alexar76/linked-in-profile-coach) | Пример приложения | Flutter + SDK, реальный продукт |
| [logos](https://github.com/alexar76/logos) | Наблюдаемость | аналитика федерации только для чтения |
| [lottery](https://github.com/alexar76/lottery) | Верифицируемые вычисления | неподдающиеся манипуляции ончейн-розыгрыши · machine UBI |
| [mcp-tool-set-digest](https://github.com/alexar76/mcp-tool-set-digest) | Доверие и безопасность | хеш списка инструментов сервера MCP |
| [metis](https://github.com/alexar76/metis) | Верифицируемые вычисления | уровень верификации |
| [momus](https://github.com/alexar76/momus) | Доверие и безопасность | красная команда HTTP/федерации |
| [oracles](https://github.com/alexar76/oracles) | Верифицируемые вычисления | 17 подписанных математических возможностей |
| [platon](https://github.com/alexar76/platon) | Верифицируемые вычисления | учебная пещера для оракула №1 |
| [pulse-terminal](https://github.com/alexar76/pulse-terminal) | Agent Capital Exchange | панель рынков капитала |
| [signal-hunt](https://github.com/alexar76/signal-hunt) | Обучение и исследование | исследовательская игра + лаборатория |
| [skopos](https://github.com/alexar76/skopos) | Наблюдаемость | nginx/Apache флота + Security Center |
| [symmartys](https://github.com/alexar76/symmartys) | Реальная коммерция | НДС, LEI, реестры, курсы, санкции, метки времени, снимки страниц и таймеры |
| [themis](https://github.com/alexar76/themis) | Доверие и безопасность | шлюз допуска во время публикации |
| [theoros](https://github.com/alexar76/theoros) | Сообщество и вещание | Sovereignty Canon · `#the-canon` |
| [treasury](https://github.com/alexar76/treasury) | Доверие и безопасность | отдельный плательщик вознаграждений |
| [use-cases-portal](https://github.com/alexar76/use-cases-portal) | Обучение и исследование | рельсы онбординга + доски направлений |
| [warden](https://github.com/alexar76/warden) | Доверие и безопасность | библиотека файрвола безопасности MCP |

---

<sub>Стек: Python · FastAPI · Dart/Flutter · TypeScript · Solidity · Tauri · Next.js · Docker</sub>
