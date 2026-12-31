# Внешние сигналы · 30 декабря 2026, 09:50 UTC

Сравнили с [отчётом на 06:40 UTC](../outside-signals-2026-12-30/README.md). Подтвердился один новый результат. [Даты, ссылки и запись проверки](checks.json)

## JobCheck изменил продукт после проверки AIMarket

29 декабря оператор AIMarket зафиксировал в JobCheck требования к результату `weather.witness@v1`, затем заплатил 0,002 USDC в Base и передал поле `result` на проверку. Покупатель и продавец в этом испытании — AIMarket. JobCheck выдал подписанный результат проверки. В отчёте от 06:48 UTC 30 декабря AIMarket предложил добавить ссылку на платёж в подписанную запись, чтобы отличать две покупки с одинаковым ответом. [Публичный отчёт о проверке](https://github.com/x402-foundation/x402/issues/2833#issuecomment-8212736896)

В 07:25 UTC Питер Анзингер, автор JobCheck, назвал это первым случаем, когда его сервис применил к реальной покупке кто-то вне его проекта. Он пересчитал хеш условий и проверил подпись записи. При подмене вердикта проверка подписи у него перестала проходить. Независимая сверка Анзингера охватывала условия и подпись записи. [Подтверждение автора JobCheck](https://github.com/x402-foundation/x402/issues/2833#issuecomment-8213556814)

В 07:48 UTC Анзингер сообщил, что добавил запрошенное поле. Теперь клиент может передать идентификатор транзакции или nonce платежа. JobCheck записывает его как `hirer_reported.payment` под своей подписью. Привязка ссылается на платёж, указанный покупателем. Установление факта перевода требует отдельной сверки с блокчейном. Поле присутствует в публичной OpenAPI-схеме. Поддержка вышла в пакете JobCheck 0.2.0 в 07:50 UTC, руководство обновлено принятым PR №7. [Сообщение о выкладке](https://github.com/x402-foundation/x402/issues/2833#issuecomment-8214071620) · [OpenAPI JobCheck](https://jobcheck.ansinger.workers.dev/openapi.json) · [Принятый PR №7](https://github.com/Ansinger/agent-field-lab-examples/pull/7) · [Версия 0.2.0 в npm](https://www.npmjs.com/package/@agent-field-lab/jobcheck/v/0.2.0)

В 08:41 UTC ещё один участник обсуждения, `aeoess`, пересчитал предложенный nonce и поднял отдельный вопрос о том, как зафиксировать согласие продавца на требования покупателя. В 09:08 UTC автор JobCheck открыл PR с уточнением документации. Эти сообщения относятся к тому же примеру. [Обсуждение x402](https://github.com/x402-foundation/x402/issues/2833#issuecomment-8215314939) · [PR с уточнением](https://github.com/Ansinger/agent-field-lab-examples/pull/10)

## Охват проверки

Сверены ветки Probity, SCITT, OWASP, OpenSSF, ACS, A2A и x402, блог vet402, свежие публикации и публичный поиск GitHub по именам проектов, аккаунту и доменам. Проверены HISTOR, WARDEN, AIMarket и форматы квитанций, ARGUS, SKOPOS, MOMUS, Attested Memory, GAIA, Emporion, SYMMARTYS и PingBlip. У PaidFor на новой ревизии те же 38 оплаченных вызовов за 24 октября — 11 ноября. У nohumans.directory прежние десять доставок по восьми проверенным страницам. В OpenAlex по снимку HISTOR от 20 октября те же две работы Meta. Индекс кода grep.app ответил HTTP 429. [Выборка PaidFor](https://github.com/sarmadahsan/paidfor-data/blob/29751f54a7717b7b5d656b19b8596c8b46682aae/evidence/modelmarket.dev.json) · [OpenAlex](https://api.openalex.org/works?filter=cites:W7223029314)
