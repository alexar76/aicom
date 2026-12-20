#!/usr/bin/env bash
# HISTOR 0.14.18 (vet402 lookups within its free allowance) onto both instances. Run on histor-new from the kit dir.
#   ./roll-01418.sh build | v2 | original | rollback-v2 | rollback-original
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
base=histor-histor:01417-20261220; base_id=sha256:b37ebfd64fdf2e4f822dbd73a4b42cf44c25d94d57505a3cb210cb07b40fd26e
tag=histor-histor:01418-20261220
healthy() { for i in $(seq 1 90); do [ "$(docker inspect -f '{{.State.Health.Status}}' "$1")" = healthy ] && return 0; sleep 2; done; return 1; }
case "${1:-}" in
build)
  [ "$(docker image inspect -f '{{.Id}}' $base)" = "$base_id" ] || { echo "$base is not $base_id"; exit 1; }
  (cd "$D/histor-01418" && sha256sum -c --quiet ../histor-01418.sha256)
  docker build --pull=false --network=none -q -t "$tag" -f - "$D/histor-01418" <<DOCKERFILE >/dev/null
FROM $base
COPY histor/__init__.py histor/config.py histor/service.py histor/delivery_links.py /app/histor/
COPY pyproject.toml /app/pyproject.toml
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.18"; from histor.app import create_app; from histor.delivery_links import DeliveryLinks, REFRESH_OK_S; assert REFRESH_OK_S == 21600'
DOCKERFILE
  docker image inspect -f '{{.Id}}' "$tag" | tee "$D/image-id.01418" ;;
v2|rollback-v2)
  want=$tag; [ "$1" = rollback-v2 ] && want=$base
  cd /opt/histor-log-v2; cp -p .env "$D/v2-env.before-$1"
  before=$(curl -sf localhost:9491/log/v2/checkpoint | sed -n 2p)
  sed -i "s|^HISTOR_IMAGE=.*|HISTOR_IMAGE=$want|" .env
  docker compose -p histor-log-v2 -f compose.yml up -d --no-deps --no-build --pull never log
  healthy histor-log-v2-log-1 || { echo "v2 not healthy; restoring"; cp -p "$D/v2-env.before-$1" .env; docker compose -p histor-log-v2 -f compose.yml up -d --no-deps --no-build --pull never log; exit 1; }
  after=$(curl -sf localhost:9491/log/v2/checkpoint | sed -n 2p)
  [ "$after" -ge "$before" ] || { echo "v2 checkpoint went back $before -> $after"; exit 1; }
  echo "OK $1: $(curl -s localhost:9491/health) checkpoint $before -> $after" ;;
original|rollback-original)
  want=$tag; [ "$1" = rollback-original ] && want=sha256:4b3afaeb3d0217f679263ed55865d4cf35b12afd4614d7eab521cab50f195277
  cd /opt/histor
  cp -p .env "$D/old-env.before-$1"; cp -p docker-compose.yml "$D/old-compose.before-$1"
  before=$(curl -sf localhost:9490/checkpoint | sed -n 2p)
  if [ "$1" = original ]; then
    install -m 644 "$D/histor-01418/docker-compose.yml" docker-compose.yml
    grep -q '^HISTOR_DELIVERY_LINKS=' .env || printf '\n# 2026-12-20: frozen original instance, pages no longer served: no vet402 lookups\nHISTOR_DELIVERY_LINKS=0\n' >> .env
  fi
  docker tag "$want" histor-histor:latest
  docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml up -d --no-deps --no-build --pull never histor
  healthy histor-histor-1 || { echo "original not healthy"; exit 1; }
  after=$(curl -sf localhost:9490/checkpoint | sed -n 2p)
  [ "$after" = "$before" ] || { echo "the frozen log moved: $before -> $after"; exit 1; }
  docker exec histor-histor-postgres-1 psql -U histor -d histor -At -c "select count(*) from meta where key='lineage_successor'" | grep -qx 1 || { echo "successor meta missing"; exit 1; }
  echo "OK $1: $(curl -s localhost:9490/health) frozen at $after; delivery links: $(docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' histor-histor-1 | grep '^HISTOR_DELIVERY_LINKS=')" ;;
*) sed -n 2,4p "$0"; exit 2 ;;
esac
