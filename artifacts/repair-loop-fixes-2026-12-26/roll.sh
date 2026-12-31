#!/usr/bin/env bash
# roll.sh build|models|conductor|fixer|momus|rollback-<part> : the repair loop's three services on admin-vps.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D"; TAG=repair-fixes-20261226
CC=/root/momus-deploy/docker-compose.prod.yml; FC=/root/aicom/docker-compose.remediation-fix.yml
name() { case $1 in conductor) echo skopos-remediation;; fixer) echo remediation-fixer;; momus) echo momus-backend;; *) exit 2;; esac; }
health() { case $1 in conductor) echo http://127.0.0.1:9402/health;; fixer) echo http://127.0.0.1:9086/health;; momus) echo http://127.0.0.1:9410/health;; esac; }
keep() { [ -e "$D/$2" ] || cp -p "$1" "$D/$2"; }
sum() { docker exec "$1" sha256sum "$2" 2>/dev/null | cut -d' ' -f1; }
smoke() { docker run --rm -i --network none -v "$D:/kit:ro" --entrypoint python "$1" - < "smoke_$2.py" 2>&1 | tail -1; }
build() {
  local c img ctx out old f; c="$(name "$1")"; img="$(docker inspect -f '{{.Image}}' "$c")"
  ! docker image inspect "$TAG:$c" >/dev/null 2>&1 || { echo "tag $TAG:$c exists"; exit 1; }
  while read -r f; do   # only over the files this change was made from; a file with no old version must not be there
    if [ -e "old/$1/$f" ]; then [ "$(sum "$c" "/app/$f")" = "$(sha256sum "old/$1/$f" | cut -d' ' -f1)" ] || { echo "$c: $f is not the expected version"; exit 1; }
    else ! docker exec "$c" test -e "/app/$f" || { echo "$c: $f is already there"; exit 1; }; fi
  done < <(cd "new/$1" && find . -type f | sort)
  docker tag "$img" "$TAG:$c-base"; ctx="$(mktemp -d)"; cp -R "new/$1" "$ctx/app"
  find "$ctx/app" -type d -exec chmod 755 {} +; find "$ctx/app" -type f -exec chmod 644 {} +
  printf 'FROM %s\nCOPY --chown=0:0 app /app\n' "$TAG:$c-base" > "$ctx/Dockerfile"
  docker build --pull=false --network=none -q -t "$TAG:$c" "$ctx" >/dev/null; rm -rf "$ctx"
  out="$(smoke "$TAG:$c" "$1" || true)"; old="$(smoke "$TAG:$c-base" "$1" || true)"
  [[ "$out" == SMOKE-OK* ]] || { echo "$c smoke failed: $out"; docker rmi "$TAG:$c" >/dev/null; exit 6; }
  [[ "$old" != SMOKE-OK* ]] || { echo "the smoke passes on the old image too"; exit 6; }
  echo "$c: $out | old image: ${old:0:120}"
}
case "${1:-}" in
build) build conductor; build fixer; build momus ;;
models) # read at start, so before the fixer is switched
  docker exec remediation-fixer cat /data/config/model_providers.yaml > model_providers.before.tmp
  [ -e model_providers.yaml.before ] || mv model_providers.before.tmp model_providers.yaml.before; rm -f model_providers.before.tmp
  ! docker exec remediation-fixer test -e /data/config/llm_pricing.yaml || { echo "a price file is already there"; exit 1; }
  for f in model_providers llm_pricing; do docker exec -i remediation-fixer sh -c "cat > /data/config/$f.yaml" < $f.yaml; docker exec remediation-fixer sha256sum /data/config/$f.yaml; sha256sum $f.yaml; done ;;
conductor|fixer|momus)
  c="$(name "$1")"; f=$CC; [ "$1" != fixer ] || f=$FC
  ROLLOUT_HEALTH_TIMEOUT=90 python3 rollout_container.py "$c" --image "$TAG:$c" --health "$(health "$1")"
  while read -r p; do [ "$(sum "$c" "/app/$p")" = "$(sha256sum "new/$1/$p" | cut -d' ' -f1)" ] || { echo "$c: $p differs"; exit 1; }; done < <(cd "new/$1" && find . -type f)
  keep "$f" "$(basename "$f").before"
  # the same image in the compose file, so a later compose-based roll does not bring the old one back
  svc=$c; n="$(awk -v s="  $svc:" '$0==s{on=1;next} on&&/^  [^ ]/{on=0} on&&/^    image:/{print NR}' "$f")"
  [ "$(wc -w <<<"$n")" = 1 ] || { echo "compose: no single image line for $svc"; exit 1; }
  sed -i -E "${n}s|image:.*|image: $TAG:$c  # rollback: $D/roll.sh rollback-$1|" "$f"; sed -n "${n}p" "$f" ;;
rollback-conductor|rollback-fixer|rollback-momus)
  p="${1#rollback-}"; c="$(name "$p")"
  if [ "$p" = fixer ] && [ -e model_providers.yaml.before ]; then docker exec -i "$c" sh -c 'cat > /data/config/model_providers.yaml; rm -f /data/config/llm_pricing.yaml' < model_providers.yaml.before; fi
  python3 rollout_container.py "$c" --image "$TAG:$c-base" --health "$(health "$p")" ;;
*) echo "roll.sh build|models|conductor|fixer|momus|rollback-conductor|rollback-fixer|rollback-momus"; exit 2 ;;
esac
