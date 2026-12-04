#!/usr/bin/env bash
# DIOSCURI on admin-vps onto aicom-security:dioscuri-numbers-20261203 = the running image (cb6af09c) plus four compiled
# files (see Dockerfile), and KERYX_NUMBERS_FEED_URL in /root/dioscuri/.env: HISTOR's weekly numbers go out once each
# through the armed sinks (Bluesky). The first poll is a baseline: nothing older than 48 hours is posted.
# Rollback: ./switch.sh rollback — the previous image pin and .env, compose up.
set -euo pipefail
D=/root/dioscuri-numbers-20261203
OLD=sha256:cb6af09c05a658de27361d293137180d27d3a678ea672a5d975b025ca8b681ce
OLD_TAG=aicom-security:dioscuri-bsky-20261113
NEW_TAG=aicom-security:dioscuri-numbers-20261203
FEED=https://histor.modelmarket.dev/weekly/feed.xml
cd /root/dioscuri
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/switch.log"; }
healthy() { for i in $(seq 1 40); do s="$(docker inspect -f '{{.State.Health.Status}}' dioscuri 2>/dev/null || true)"; [ "$s" = healthy ] && return 0; sleep 5; done; return 1; }
if [ "${1:-}" = rollback ]; then
  cp -p "$D/docker-compose.yml.before" docker-compose.yml; cp -p "$D/env.before" .env
  docker compose up -d --no-build dioscuri >> "$D/switch.log" 2>&1; healthy && log "ROLLED-BACK image=$(docker inspect -f '{{.Image}}' dioscuri)" || log "ROLLBACK: not healthy"; exit
fi
[ "$(docker inspect -f '{{.Image}}' dioscuri)" = "$OLD" ] || { log "dioscuri does not run $OLD; not switching"; exit 1; }
[ "$(docker image inspect -f '{{.Id}}' "$OLD_TAG")" = "$OLD" ] || { log "$OLD_TAG is not $OLD; not switching"; exit 1; }
grep -q "image: $OLD_TAG" docker-compose.yml || { log "the compose pin is not $OLD_TAG; not switching"; exit 1; }
while read -r path pre new; do
  got="$(docker exec dioscuri sha256sum "$path" | cut -c1-64)"
  [ "$got" = "$pre" ] || { log "$path in the container is not the version the change was made from"; exit 1; }
  [ "$(sha256sum "$D/${path#/app/}" | cut -c1-64)" = "$new" ] || { log "kit file for $path is not the expected one"; exit 1; }
done < "$D/expect.txt"
extra="$(docker diff dioscuri | grep -E '^[AC] /app/dist/' | while read -r k p; do docker exec dioscuri test -d "$p" || echo "$k $p"; done || true)"
[ -z "$extra" ] || { log "the container holds files its image does not have: $extra"; exit 1; }
docker build --pull=false --network=none -q --build-arg BASE="$OLD_TAG" -t "$NEW_TAG" "$D" > "$D/build.log" 2>&1
NEW="$(docker image inspect -f '{{.Id}}' "$NEW_TAG")"
docker run --rm --network none -v "$D/smoke.mjs:/tmp/smoke.mjs:ro" --entrypoint node "$NEW_TAG" /tmp/smoke.mjs > "$D/smoke.log" 2>&1 \
  || { log "smoke failed in the new image"; tail -5 "$D/smoke.log"; exit 1; }
log "smoke in the new image: $(tail -1 "$D/smoke.log")"
docker run --rm --network none -v "$D/smoke.mjs:/tmp/smoke.mjs:ro" --entrypoint node "$OLD_TAG" /tmp/smoke.mjs > "$D/smoke-old.log" 2>&1 \
  && { log "the smoke passes on the running image too: it proves nothing"; exit 1; } || log "the running image fails the smoke, as it must"
[ "${1:-}" = build ] && exit 0
[ "$(curl -s -o /dev/null -m 20 -w '%{http_code}' "$FEED")" = 200 ] || { log "$FEED does not answer 200; not switching"; exit 1; }
cp -p docker-compose.yml "$D/docker-compose.yml.before"; cp -p .env "$D/env.before"; chmod 600 "$D/env.before"
python3 - "$OLD_TAG" "$NEW_TAG" <<'PY'
import sys
old, new = sys.argv[1:]
p = "docker-compose.yml"; s = open(p).read()
line = [l for l in s.splitlines() if f"image: {old}" in l]
assert len(line) == 1, len(line)
indent = line[0][: len(line[0]) - len(line[0].lstrip())]
s = s.replace(line[0], f"{indent}image: {new}  # 2026-12-03 numbers feed relay + chunker hardening over {old.split(':')[1]}; rollback: {old}")
with open(p, "r+") as f:
    f.seek(0); f.write(s); f.truncate()
PY
grep -q '^KERYX_NUMBERS_FEED_URL=' .env || printf '\n# KERYX numbers relay (2026-12-03): HISTOR weekly counts, one post a week\nKERYX_NUMBERS_FEED_URL=%s\n' "$FEED" >> .env
log "start"
docker compose up -d --no-build dioscuri >> "$D/switch.log" 2>&1
ok=1
healthy || ok=0
[ "$(docker inspect -f '{{.Image}}' dioscuri)" = "$NEW" ] || ok=0
log "health=$(docker inspect -f '{{.State.Health.Status}}' dioscuri) image=$(docker inspect -f '{{.Image}}' dioscuri)"
sleep 20
# The log goes to a file first: `docker logs | grep -q` ends the pipe early, and under pipefail that reads as
# "not found" (it rolled a good switch back on 2026-12-03 13:46 UTC).
docker logs dioscuri > "$D/start.log" 2>&1 || true
grep -E 'KERYX (armed|blog relay armed|numbers relay armed)|baseline recorded' "$D/start.log" | cut -c1-220 | tee -a "$D/switch.log" || true
grep -q 'KERYX numbers relay armed' "$D/start.log" || { log "the numbers relay did not arm"; ok=0; }
grep -q 'KERYX blog relay armed' "$D/start.log" || { log "the blog relay did not arm"; ok=0; }
docker exec dioscuri sh -c 'ls -la /data/keryx-numbers.json /data/keryx-blog.json' 2>&1 | awk '{print $1, $5, $9}' | tee -a "$D/switch.log" || true
errors="$(grep -c -E '"level":"error"' "$D/start.log" || true)"
log "error lines since start: $errors"
if [ "$ok" = 1 ]; then log "SWITCH-OK $NEW_TAG = $NEW"; else
  log "CHECKS-FAILED"; cp -p "$D/docker-compose.yml.before" docker-compose.yml; cp -p "$D/env.before" .env
  docker compose up -d --no-build dioscuri >> "$D/switch.log" 2>&1; healthy && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1
fi
