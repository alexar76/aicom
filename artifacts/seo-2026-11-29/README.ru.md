# SEO экосистемы — срез 29 ноября 2026

Чем мерили: `probe.py` (33 хоста, UA Googlebot: статус, title, description, canonical, og, JSON-LD, robots, sitemap) →
`probe-1129.json`; Google и DuckDuckGo (индекс Bing) через панель браузера, только переходами по страницам; логи nginx
за 23–29.11 на хосте HISTOR и на factory-vps. Предыдущий срез: память search-visibility-2026-10-21.

## Что видно

**Позиции в Google (29.11, en, без входа в аккаунт).** Ни по одному тематическому запросу нас нет в первой десятке:
«MCP rug pull detection», «MCP tool poisoning scanner», «MCP tool list token cost», «verify x402 payment refund»,
«MCP servers dataset tool definitions», «MCP server tool definition changed history». Места занимают статьи вендоров
(snyk, akto, invariantlabs, mcpmanager, reversinglabs), DEV, arXiv. По бренду «modelmarket» нас нет в первой десятке
(22.10 было 2-е место; теперь выше modelmarket.shop, магазины моделей, Instagram). «warden mcp firewall»: 3-е место
у репозитория на GitHub, 4-е у ai-powered.com, warden.modelmarket.dev в десятку не попал, 1-е место у чужого
icoretech/warden-mcp. «histor mcp»: 7-е место, статья блога.
По имени сервера («MakerRadar MCP server») выигрывают каталоги: ai-powered.com «X MCP server: install and tools», mcp.so,
aigate.me. Страница HISTOR этого же сервера в индексе есть, но в десятку не попадает.

**Индекс.** В Google страницы серверов HISTOR есть (site: отдаёт 5+ страниц выдачи). У части из них Google показывает
общий текст сайта вместо описания сервера. В Bing (DuckDuckGo) у HISTOR 5 страниц из 62 228 в sitemap.

**Обход HISTOR за неделю:** Googlebot 2 793 запроса, из них `/api/*` 1 349 (48 %), `/badge/*` 436, страницы серверов
`/s/*` 743. Bingbot 60, Yandex 8. Переходы из поиска: Google 54, Bing 13, DDG 4. Больше всего переходов даёт
alexar76.github.io (1 474). В robots.txt HISTOR закрыт только `/api/v1/admin/`.
На factory-vps в строках с реферером google 66 507 запросов, но это подделка сканеров (`/fonts/`, `/sitemap.xml`,
`/api/` с реферером Google), органику по этим логам не посчитать. Googlebot там 2 069, Bingbot 559.

**Техника (probe-1129.json):**
- Sitemap: HISTOR 62 228 страниц серверов и 10 страниц сайта; блог 84; tools 31; esim 36; pantheon 49; magic 32;
  ecosystem 15.
- Дубли главной: uni.modelmarket.dev с тем же title «modelmarket.dev — AI Economy Protocol» и canonical на себя;
  hub.modelmarket.dev с той же разметкой; iot = gaia (одна страница на двух хостах, canonical нет).
- В Bing проиндексирован JSON `modeldev.modelmarket.dev/api/public/ecosystem-status` (данные от 25.09); на главной в
  выдаче DDG устаревший счётчик «4004 invocations · 22 peers».
- Тонкие страницы-SPA (30–53 слова без JS): logos, oracles, iot/gaia, atlas, pulse, momus, registry.
- Нет robots.txt (404): atlas, hestia, hub, hunt, uni, themis, registry.
- Без canonical: ecosystem, esim, logos, oracles, iot, gaia, pulse, themis, verify, metis, skopos, desk, momus, magic,
  attestedmemory. verify без description, momus 21 символ.
- Organization на главной: в sameAs только GitHub, DEV, HF; нет Bluesky, PyPI, npm, Zenodo.
- Разметка Dataset на /datasets/ есть (Google Dataset Search). Кросспосты DEV: 27 из 40 ставят canonical на блог.
- Значок HISTOR ведёт на `/s/<id>`, каждый значок в чужом README даёт ссылку на страницу сервера.

## План по отдаче

| # | Что | Кто | Эффект |
|---|---|---|---|
| 1 | robots.txt HISTOR: закрыть `/api/` и `/badge/` для роботов (страницы серверов рендерятся на сервере) | я | вдвое больше обхода на `/s/*` |
| 2 | IndexNow: отправить все 62 тыс. страниц серверов (ключ на HISTOR уже есть, сейчас отправляются только 10 страниц сайта и /datasets/), потом ежедневно изменившиеся | я | Bing, Yandex, Seznam, Naver; через Bing ChatGPT search и DDG |
| 3 | Страницы серверов: title по запросу («X MCP server: tools, changes, history»), description с фактами (число инструментов, дата последнего изменения, сколько изменений) | я | шанс обогнать каталоги по 62 тыс. имён серверов |
| 4 | Тематические страницы HISTOR на наших данных под запросы выше: rug pull (сколько серверов меняли описания без смены версии за 30 дней, как поймать: /check, WARDEN lock), tool poisoning, token cost, dataset | я пишу, владелец одобряет тексты | вход в тематическую выдачу; данные собирают ссылки |
| 5 | Убрать дубли и мусор: свой title и noindex или canonical на главную у uni и hub; canonical iot → gaia; `X-Robots-Tag: noindex` на JSON `/api/` (modeldev, apex) | я, хабы и nginx | чище бренд, нет конкурирующих копий главной |
| 6 | Тонкие SPA: серверный текст 150–300 слов или noindex; robots.txt на 7 хостах без него | я | меньше «мягких» страниц |
| 7 | Organization sameAs: добавить Bluesky, PyPI, npm, Zenodo; единое имя бренда | я | панель знаний по бренду |
| 8 | Google Search Console: доменный ресурс modelmarket.dev (TXT в Timeweb) покрывает все поддомены, добавить sitemap HISTOR; Bing Webmaster: sitemap HISTOR | владелец | данные о запросах и индексе, ускорение индексации |
| 9 | Ссылки: значок HISTOR авторам серверов (только там, где нас спросили или мы уже в обсуждении, по правилу 29.11), датасет в списках awesome через PR колледжи (только по приглашению), ответная ссылка с arXiv-датасета MCP | по правилам | авторитет домена |

## Сделано 29.11 (владелец: «1–8»)

| # | Что | Где и когда (UTC) | Откат |
|---|---|---|---|
| 1, 3 | HISTOR: заголовок «X MCP server: tools and change history» на 5 языках, в описании сначала факты (инструменты, изменения, даты); robots закрывает `/api/v1/labels/`, `/api/v1/journey/`, `/badge/` (а `/api/v1/servers`, `/issuer`, `/changes`, `/log` открыты: из них страница рисуется, закрытие показало бы роботу «недоступно»); `X-Robots-Tag: noindex` на `/api/` и `/badge/` | образ histor-histor:seo-20261129 (1028fac3), 17:58 | `/root/histor-seo-20261129/switch.sh rollback` |
| 2 | IndexNow: страницы серверов HISTOR порциями, каждый день изменившиеся за 48 ч и следующие 8 000 из sitemap (весь набор примерно за неделю); первая порция 9 822 URL, HTTP 200; остальные сайты повторно, 267 URL | таймер aicom-indexnow-histor 06:20 на хосте HISTOR, /opt/aicom-indexnow, лог /var/log/aicom-indexnow.log | `systemctl disable --now aicom-indexnow-histor.timer` |
| 4–5 | nginx: noindex для JSON `/api/` и `/ai-market/` (главная, modeldev), `noindex, follow` для копий главной на uni и hub.modelmarket.dev; gaia уже отправляет на iot кодом 301 | factory-vps, competing-lab, 18:04–18:05 | архивы в /root/nginx-backups (README коммита) |
| 6 | robots.txt и sitemap на atlas, hestia, hub, hunt, uni, themis, registry (все 7 отвечают text/plain); текст для роботов 100–150 слов вместо 30–50 на logos, oracles, iot, momus, pulse, atlas (`<noscript>`), registry | factory-vps, admin-vps, attested, competing-lab, 18:06–18:12 | архивы в /root/nginx-backups |
| 7 | Главная: Organization с alternateName AIMarket и семью проверенными профилями (GitHub, DEV, Bluesky, PyPI, npm, HF, датасет HF) | образ atli-quote-20261129-homesameas-20261129, 18:08 | `/root/hub-homesameas-20261129`, `rollout_container.py modelmarket-hub --rollback` |
| 4 (тексты) | Черновик страницы с измерением: «4,282 MCP servers changed a tool description last week without changing their version» (неделя 22–29.11, публичный API HISTOR) и план ещё трёх | `topic-pages/mcp-rug-pull-measured.draft.md`, сводка `data/` | не опубликован, ждёт одобрения |

## Шаги для владельца (пункт 8)

1. Google Search Console → «Добавить ресурс» → «Доменный ресурс» → `modelmarket.dev`. Google покажет TXT вида
   `google-site-verification=…`. В Timeweb: Домены → modelmarket.dev → DNS-записи → добавить TXT для `@` с этим значением.
   Через 5–30 минут «Подтвердить». Доменный ресурс покрывает все поддомены (histor, ecosystem, esim, edu…); нынешний
   ресурс-префикс `https://modelmarket.dev/` их не покрывает.
2. Там же «Файлы Sitemap» → добавить по одному: `https://histor.modelmarket.dev/sitemap.xml`,
   `https://modelmarket.dev/blog/sitemap.xml`, `https://modelmarket.dev/tools/sitemap.xml`,
   `https://ecosystem.modelmarket.dev/sitemap.xml`, `https://esim.modelmarket.dev/sitemap.xml`,
   `https://edu.modelmarket.dev/sitemap.xml`, `https://modeldev.modelmarket.dev/sitemap.xml`.
3. Bing Webmaster Tools → «Импорт из Google Search Console» (после шага 1 подтянет доменный ресурс) или добавить
   `https://histor.modelmarket.dev/` → «Sitemaps» → `https://histor.modelmarket.dev/sitemap.xml`. Там же раздел
   IndexNow покажет, что принято из наших ежедневных отправок.
4. Пришлите скриншот после шага 1: я проверю TXT снаружи и через неделю сниму первые данные о запросах.
