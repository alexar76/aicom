#!/usr/bin/env bash
# HISTOR 0.14.17 image for log v2: the main log's 0.14.16 image with the files of this release (and nothing else; main
# had no other HISTOR change since 0.14.16). Builds only; ./switch.sh takeover puts v2 on it.
#   ./image-01417.sh        (on histor-new, from the kit directory)
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
base=histor-histor:01416-20261219; base_id=sha256:4b3afaeb3d0217f679263ed55865d4cf35b12afd4614d7eab521cab50f195277
tag=histor-histor:01417-20261220
[ "$(docker image inspect -f '{{.Id}}' $base)" = "$base_id" ] || { echo "$base is not $base_id"; exit 1; }
(cd "$D/histor-01417" && sha256sum -c --quiet ../histor-01417.sha256)
docker build --pull=false --network=none -q -t "$tag" -f - "$D/histor-01417" <<DOCKERFILE >/dev/null
FROM $base
COPY histor/__init__.py histor/config.py histor/service.py histor/app.py /app/histor/
COPY pyproject.toml /app/pyproject.toml
COPY landing/desk.js landing/i18n.js /app/docs/landing/assets/
COPY landing/i18n/ /app/docs/landing/assets/i18n/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.17"; from histor.app import create_app; from histor.config import Settings; assert hasattr(Settings, "log_path") and hasattr(Settings, "log_url"); import histor.lineage'
DOCKERFILE
docker run --rm --network none --entrypoint sh "$tag" -c 'cd /app && sha256sum histor/__init__.py histor/config.py histor/service.py histor/app.py pyproject.toml docs/landing/assets/desk.js docs/landing/assets/i18n.js docs/landing/assets/i18n/es.js docs/landing/assets/i18n/fr.js docs/landing/assets/i18n/ru.js docs/landing/assets/i18n/zh.js; grep -m1 "\"version\"" scanner/node_modules/@aimarket/warden/package.json'
docker image inspect -f '{{.Id}}' "$tag" | tee "$D/image-id.01417"
