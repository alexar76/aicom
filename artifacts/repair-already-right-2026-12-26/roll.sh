#!/usr/bin/env bash
# roll.sh build|conductor|autopilot|fixer|rollback-<part> : "the source is already right" in the repair loop on admin-vps.
# Order: the conductor and the autopilot have to know the answer before the fixer gives it.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; cd "$D"; TAG=repair-already-right-20261226
H=/root/aicom/skopos; CC=/root/momus-deploy/docker-compose.prod.yml; FC=/root/aicom/docker-compose.remediation-fix.yml
name() { case $1 in conductor) echo skopos-remediation;; fixer) echo remediation-fixer;; *) exit 2;; esac; }
health() { case $1 in conductor) echo http://127.0.0.1:9402/health;; fixer) echo http://127.0.0.1:9086/health;; esac; }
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
# the autopilot runs from the host's tree, so its two files are tried on a copy of that tree first
smoke_host() { local t; t="$(mktemp -d)"; cp -R "$H/skopos" "$t/skopos"; [ "$1" = old ] || cp -R new/autopilot/skopos/. "$t/skopos/"
  (cd "$t" && python3 -B - < "$D/smoke_autopilot.py" 2>&1 | tail -1) || true; rm -rf "$t"; }
same_host() { local f; while read -r f; do [ "$(sha256sum "$1/autopilot/$f" | cut -d' ' -f1)" = "$(sha256sum "$H/$f" | cut -d' ' -f1)" ] || { echo "host: $f is not the $1 version"; return 1; }; done < <(cd new/autopilot && find . -type f); }
put_host() { local f; while read -r f; do install -m "$(stat -c %a "$H/$f")" "$1/autopilot/$f" "$H/$f.tmp-roll"; mv "$H/$f.tmp-roll" "$H/$f"; done < <(cd new/autopilot && find . -type f)
  systemctl restart skopos-autopilot; sleep 5; systemctl is-active skopos-autopilot; }
case "${1:-}" in
build) build conductor; build fixer
  same_host old; out="$(smoke_host new)"; old="$(smoke_host old)"
  [[ "$out" == SMOKE-OK* && "$old" != SMOKE-OK* ]] || { echo "autopilot smoke: new=$out old=$old"; exit 6; }
  echo "autopilot: $out | old files: ${old:0:120}" ;;
autopilot) same_host old; put_host new; same_host new ;;
rollback-autopilot) same_host new; put_host old; same_host old ;;
conductor|fixer)
  c="$(name "$1")"; f=$CC; [ "$1" != fixer ] || f=$FC
  ROLLOUT_HEALTH_TIMEOUT=90 python3 rollout_container.py "$c" --image "$TAG:$c" --health "$(health "$1")"
  while read -r p; do [ "$(sum "$c" "/app/$p")" = "$(sha256sum "new/$1/$p" | cut -d' ' -f1)" ] || { echo "$c: $p differs"; exit 1; }; done < <(cd "new/$1" && find . -type f)
  keep "$f" "$(basename "$f").before"
  # the same image in the compose file, so a later compose-based roll does not bring the old one back
  svc=$c; n="$(awk -v s="  $svc:" '$0==s{on=1;next} on&&/^  [^ ]/{on=0} on&&/^    image:/{print NR}' "$f")"
  [ "$(wc -w <<<"$n")" = 1 ] || { echo "compose: no single image line for $svc"; exit 1; }
  sed -i -E "${n}s|image:.*|image: $TAG:$c  # rollback: $D/roll.sh rollback-$1|" "$f"; sed -n "${n}p" "$f" ;;
rollback-conductor|rollback-fixer)
  p="${1#rollback-}"; c="$(name "$p")"
  python3 rollout_container.py "$c" --image "$TAG:$c-base" --health "$(health "$p")" ;;
*) echo "roll.sh build|conductor|autopilot|fixer|rollback-conductor|rollback-autopilot|rollback-fixer"; exit 2 ;;
esac
