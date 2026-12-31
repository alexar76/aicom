#!/usr/bin/env bash
# roll.sh build|switch|rollback : the factory's federated search and invoke connect to the address that was checked.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D"; C=aicom-app-1; TAG=factory-fedguard-20261226; export ROLLOUT_HEALTH_TIMEOUT=240
sum() { docker exec "$C" sha256sum "/app/$1" 2>/dev/null | cut -d' ' -f1; }
smoke() { docker run --rm -i --network none --entrypoint python3 -w /app -e PYTHONPATH=/app "$1" - < smoke.py 2>&1 | tail -1; }
roll() { python3 rollout_container.py $C --image "$1" --health http://127.0.0.1:9081/api/health --health http://127.0.0.1:9080/; }
case "${1:-}" in
build)
  ! docker image inspect $TAG:app >/dev/null 2>&1 || { echo "tag exists"; exit 1; }
  while read -r f; do
    if [ -e "old/$f" ]; then [ "$(sum "$f")" = "$(sha256sum "old/$f" | cut -d' ' -f1)" ] || { echo "$f is not the expected version"; exit 1; }
    else ! docker exec $C test -e "/app/$f" || { echo "$f is already there"; exit 1; }; fi
  done < <(cd new && find . -type f | sort)
  docker tag "$(docker inspect -f '{{.Image}}' $C)" $TAG:base; ctx="$(mktemp -d)"; cp -R new "$ctx/app"
  find "$ctx/app" -type d -exec chmod 755 {} +; find "$ctx/app" -type f -exec chmod 644 {} +
  printf 'FROM %s\nCOPY --chown=0:0 app /app\n' $TAG:base > "$ctx/Dockerfile"
  docker build --pull=false --network=none -q -t $TAG:app "$ctx" >/dev/null; rm -rf "$ctx"
  out="$(smoke $TAG:app || true)"; old="$(smoke $TAG:base || true)"; echo "new: $out | old: ${old:0:140}"
  [[ "$out" == SMOKE-OK* && "$old" != SMOKE-OK* ]] || { docker rmi $TAG:app >/dev/null; exit 6; } ;;
switch) roll $TAG:app; while read -r f; do [ "$(sum "$f")" = "$(sha256sum "new/$f" | cut -d' ' -f1)" ] || { echo "$f differs"; exit 1; }; done < <(cd new && find . -type f); echo "all files in place" ;;
rollback) roll $TAG:base ;;
*) echo "roll.sh build|switch|rollback"; exit 2 ;;
esac
