# MCP Observatory: разбор двух medium toxic-flow предупреждений

21 декабря 2026 UTC. Локальная ревизия `59ae64a45`; отчёты Observatory анализировали другие снимки (`af9fad2` ARGUS, `4643304` Hub, analyzer v41). Проверены публичные карточки, текущие исходники и синтетические сценарии без сети, реальных учётных данных и платежей. Это разбор предупреждений, а не исправление приложения.

## Внешнее предупреждение

- [ARGUS](https://mcpobservatory.com/servers/github%3Aalexar76/argus/security) — B, risk 15/100, 1 medium, 2 low.
- [AIMarket Hub](https://mcpobservatory.com/servers/github%3Aalexar76/aimarket-hub/security) — B, risk 26/100, 1 medium, 2 low.

Обе карточки описывают комбинацию доступа к частным данным, получения недоверенного контента и отправки по сети (lethal trifecta), причём одна из возможностей установлена только по исходникам проекта. Анализатор не предоставляет доказательства конкретного сквозного эксплойта. Ниже установлены реальные границы и отдельные пробелы.

## ARGUS

Публичный stdio MCP предоставляет три инструмента. `argus_ask` в [mcp_server.ts:225](../../argus/src/channels/mcp_server.ts#L225) вызывает обычный `Agent.run` с approver, всегда возвращающим false. `cmdMcp` собирает обычный runtime и agent через [channels.ts:189](../../argus/src/cli/commands/channels.ts#L189). Встроенные инструменты и мосты WARDEN используют его конфигурацию. Почтовое чтение и отправка имеют собственные команды Telegram; AI drafting ([mail.ts:230](../../argus/src/telegram/mail.ts#L230)) делает запрос без tools и проверяет результат до подготовки черновика. Это ограничивает прямой путь из произвольного сообщения в отправку письма.

### Подтверждённый путь чувствительного контекста

1. [Agent.run:309](../../argus/src/core/agent.ts#L309) автоматически загружает релевантные lessons из памяти, включает их в system prompt. Фильтрация выражений prompt injection и усечение текста не определяют конфиденциальность.
2. [builtin.ts:200](../../argus/src/tools/builtin.ts#L200) `recall_memory` возвращает до пяти lessons, а [agent.ts:390](../../argus/src/core/agent.ts#L390) добавляет результат в следующий model request.
3. У запросов к модели в [agent.ts:368](../../argus/src/core/agent.ts#L368) не задан `sensitivity`. При выборе DYNAMIS [market.ts:183](../../argus/src/providers/market.ts#L183) использует настроенную чувствительность либо `public`. Fallback на рынок может потребовать отдельного согласия, но ранее сохранённое согласие повторно не спрашивается. Приватный контекст должен быть классифицирован независимо от этого согласия. В текущем коде может оказаться в запросе к настроенной удалённой модели или, при соответствующей конфигурации и согласии, к market provider. Правила отбора моделей в `market-selector.ts` существуют, однако отсутствующая классификация не позволяет их надёжно применить.
4. [builtin.ts:31](../../argus/src/tools/builtin.ts#L31) `web_fetch` принимает произвольный HTTP(S) URL. GET может передать данные в query/path. SSRF и DNS-rebinding защиты, проверки редиректов и лимиты ответа действуют, но они защищают внутренние сетевые адреса и ресурсы, а не конфиденциальность параметров URL.
5. [config.ts:379](../../argus/src/config.ts#L379) даёт production без allowlist закрытый egress, ноутбуку без allowlist — открытый; `*` явно разрешает все хосты. Встроенный `web_fetch` и `recall_memory` по стандартной политике не требуют отдельного согласия. WARDEN проверяет внешние MCP tools; `web_fetch` — собственный встроенный инструмент.

`argus-fixture.mts` подставляет синтетическую lesson и скриптовый router на месте модели, запускает настоящий `Agent.run`, `recall_memory`, `needsApproval`, `egressPosture`, `web_fetch` с пустым запрещающим EgressGuard. Результат `argus-result.json`: canary появляется и в начальном system prompt, и в следующем tool message; sensitivity отсутствует в обоих запросах; 0 approvals, laptop unrestricted, prod default gated; пробный сетевой вызов заблокирован локально. Никакая информация наружу не отправлялась. Не проверяли, следовала бы реальная модель конкретной инъекции или каким является egress текущей production-инсталляции.

**Приоритет P1:** более строгая политика для MCP-stdio и недоверенных задач: изолировать память и историю по доверенному контексту/сессии; исключать приватную память из чужой задачи, задавать `sensitivity` при каждом запросе и повышать её при получении чувствительных результатов; проверять допустимость удалённого провайдера и fallback; покрыть направления передачи данных (URL, provider inputs, внешние tools), в том числе с учётом уже полученных секретов. Одна лишь блокировка private IP или добавление шаблона approval не устраняет все пути. Сохранить явно настроенные сценарии личного агента и раздельное состояние.

## AIMarket Hub

В отличие от ARGUS это сервис маршрутизации, а не model/tool loop. `market_search` читает предложения, `market_invoke` передаёт выбранный клиентом capability и input на внутренний [mcp_gateway.py:1444](../../aimarket-hub/aimarket_hub/mcp_gateway.py#L1444) invoke. Приватный [account_status:1409](../../aimarket-hub/aimarket_hub/mcp_gateway.py#L1409) читает аккаунт ключа данного запроса и отдаёт ограниченный набор полей. Его данные автоматически не становятся аргументами другого tool. `pipeline_status` использует run_id + token, [studio_paid.py:259](../../aimarket-hub/aimarket_hub/studio_paid.py#L259) сверяет хэш токена. Пайплайны передают результаты по заданным и проверяемым зависимостям графа. Внешний агент может сам прочитать результат и передать его следующему инструменту, поэтому клиенту нужна понятная политика передачи данных.

Защиты транспорта: [outbound_http.py:82](../../aimarket-hub/aimarket_hub/outbound_http.py#L82) pin разрешённого IP, SNI и Host, [safe_post:254](../../aimarket-hub/aimarket_hub/outbound_http.py#L254) запрос без автоматических редиректов. [local_delivery.py:240](../../aimarket-hub/aimarket_hub/hub_routes/invoke_parts/local_delivery.py#L240) отправляет internal token и buyer ref только на уполномоченные оператором gateway hosts; клиентский ключ не копируется туда. В федерации формируются отдельные заголовки upstream, в том числе peer-specific key или настроенный платёжный канал, с ограничениями маршрута. Это обычная авторизованная передача, которую статическая эвристика может отмечать при чтении env и сетевом вызове.

### Подтверждённый дефект input guard

[SupplySecurity.sanitize_input:458](../../aimarket-hub/aimarket_hub/supply_security.py#L458) отклоняет имена чувствительных полей только верхнего уровня. В модуле [local_delivery.py:183](../../aimarket-hub/aimarket_hub/hub_routes/invoke_parts/local_delivery.py#L183) исходный объект после проверки передаётся провайдеру. `hub-fixture.py` проверил реальный sanitize_input с синтетическими маркерами. `hub-result.jsonl`: верхнеуровневый api_key блокируется, но api_key во вложенном объекте и password внутри массива проходят неизменёнными. Произвольный text тоже проходит. Это подтверждает пробел заявленной проверки полей, а не чтение серверных секретов. Для федеративной доставки [federated_delivery.py:232](../../aimarket-hub/aimarket_hub/hub_routes/invoke_parts/federated_delivery.py#L232) и :283 передают `body.input` напрямую; единого вызова этого guard не обнаружено. При доверительном намерении клиента передача input провайдеру является нормальной операцией; ключи оплаты, токены pipeline и другие протокольные реквизиты требуют специально определённых схем, а не общего запрета на все слова token/credit/seed.

**Приоритет P2:** общее валидирование внешнего provider input до выбора локальной или федеративной доставки и до платёжных побочных эффектов, включая вложенные объекты и списки; по схеме сохранить легитимные реквизиты специализированных протоколов; указать, какие входы и результаты отправляются третьему провайдеру. Добавить отрицательные тесты с canary на обоих маршрутах. Отдельно проверить конфиденциальность данных в pipeline refs и модели клиентов; фильтр имён полей не заменяет политику конфиденциальности. Подтверждения утечки ключа Hub, чужого банковского баланса или чужого pipeline не получено.

## Проверки

Из корня `aicom`:

```sh
node --import ./argus/node_modules/tsx/dist/loader.mjs artifacts/mcp-observatory-toxic-flow-2026-12-21/argus-fixture.mts
aimarket-hub/.venv/bin/python artifacts/mcp-observatory-toxic-flow-2026-12-21/hub-fixture.py
```

Существующие тесты:
- ARGUS `vitest run test/production-hardening.test.ts test/sensitive-patterns-union.test.ts test/mcp-warden.test.ts test/telegram-mail.test.ts` — 36 passed.
- Hub `pytest -q tests/test_mcp_api_key.py tests/test_outbound_pinning.py tests/test_provider_request_auth.py tests/test_invoke_host_gateway.py` — 74 passed (один существующий deprecation warning Starlette о httpx).

Всего 110 существующих тестов прошли; два синтетических сценария подтверждают описанные пробелы. Изменения рабочего кода и deployment в рамках разбора не выполнялись.
