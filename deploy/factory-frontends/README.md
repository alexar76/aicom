# Factory frontend Compose

Проект `aicom-factory-frontends` установлен на Factory в `/opt/aicom/factory-frontends/compose.yaml`. Он управляет тремя фронтендами в существующей сети `aicom_aicom_net`.

| Фронтенд | Сервис Compose | Порт на Factory |
| --- | --- | --- |
| Landing | `aicom-frontend-landing-20261011` | `127.0.0.1:9086` |
| ModelDev | `aicom-frontend-modeldev-20261011` | `127.0.0.1:9088` |
| Visitor Marketing | `aicom-frontend-visitor-marketing-20261011` | `127.0.0.1:9091` |

В закрытом каталоге `runtime/` на Factory лежат файлы окружения с режимом `0600`, отдельная сборка `.next` и npm-манифесты каждого фронтенда, а также общий каталог пакетов `next-16.4.6-ws-8.23.0`. Пакеты и манифесты монтируются только для чтения. Каждому фронтенду доступна запись в свою `.next` для кеша Next.js. Compose завершится ошибкой, если отсутствует источник монтирования. Образы закреплены по локальным идентификаторам.

Команды штатного пересоздания одного сервиса на Factory. Для остальных фронтендов подставьте имя сервиса из таблицы и проверьте его порт перед следующим переключением.

```bash
cd /opt/aicom/factory-frontends
docker compose config --quiet
docker compose up -d --no-deps --no-build --pull never --force-recreate \
  --wait --wait-timeout 80 aicom-frontend-landing-20261011
docker compose exec -T aicom-frontend-landing-20261011 node -p 'require("next/package.json").version'
curl -fsS -o /dev/null http://127.0.0.1:9086/
```

Сверьте Next.js `16.4.6`, Docker health, локальную HTML-страницу и её JS/CSS. Проверьте публичные Factory, ModelDev и Hub. Для восстановления на другом хосте нужны каталог `runtime/` и закреплённые образы.

Имена сохранённых контейнеров для отката и результаты проверок после каждого переключения записаны в [протоколе выката](../../artifacts/factory-compose-next-2026-12-05/rollout.json).
