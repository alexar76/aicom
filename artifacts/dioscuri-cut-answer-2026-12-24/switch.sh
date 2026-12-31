#!/usr/bin/env bash
# DIOSCURI on admin-vps onto aicom-security:dioscuri-cut-answer-20261224 = the running image (c907f0ee,
# dioscuri-ws-20261205) plus two compiled files (see Dockerfile): the model client repeats an answer cut at max_tokens
# once with a larger budget. No setting changes.
#   ./switch.sh build      build the image and run the smoke in the new and in the running image; nothing is switched
#   ./switch.sh            build, then switch (the bot is away for about two minutes)
#   ./switch.sh rollback   back to the image that ran before
# The compose pin was stale before this kit (it named dioscuri-numbers-20261203 while the container ran
# dioscuri-ws-20261205), so rollback writes the pin of the image that really ran, not the file as it was.
set -euo pipefail
D=/root/dioscuri-cut-answer-20261224
OLD=sha256:c907f0ee30102166d5c1cc6ffdce04ee406ba000fbb08f427a28362dd5b71be6
OLD_TAG=aicom-security:dioscuri-ws-20261205
NEW_TAG=aicom-security:dioscuri-cut-answer-20261224
cd /root/dioscuri
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/switch.log"; }
healthy() { for i in $(seq 1 40); do s="$(docker inspect -f '{{.State.Health.Status}}' dioscuri 2>/dev/null || true)"; [ "$s" = healthy ] && return 0; sleep 5; done; return 1; }
pin() {  # pin <tag> <comment>: the one image line of the dioscuri service, written in place
  python3 - "$1" "$2" <<'PY'
import re, sys
tag, note = sys.argv[1:]
p = "docker-compose.yml"; s = open(p).read()
lines = [l for l in s.splitlines() if re.match(r"\s+image:\s+aicom-security:dioscuri-", l)]
assert len(lines) == 1, len(lines)
indent = lines[0][: len(lines[0]) - len(lines[0].lstrip())]
s = s.replace(lines[0], f"{indent}image: {tag}  # {note}")
with open(p, "r+") as f:
    f.seek(0); f.write(s); f.truncate()
PY
}
if [ "${1:-}" = rollback ]; then
  pin "$OLD_TAG" "2026-12-05 patched ws over dioscuri-numbers-20261203; back from dioscuri-cut-answer-20261224"
  docker compose up -d --no-build dioscuri >> "$D/switch.log" 2>&1
  healthy && log "ROLLED-BACK image=$(docker inspect -f '{{.Image}}' dioscuri)" || log "ROLLBACK: not healthy"; exit
fi
[ "$(docker inspect -f '{{.Image}}' dioscuri)" = "$OLD" ] || { log "dioscuri does not run $OLD; not switching"; exit 1; }
[ "$(docker image inspect -f '{{.Id}}' "$OLD_TAG")" = "$OLD" ] || { log "$OLD_TAG is not $OLD; not switching"; exit 1; }
while read -r path pre new; do
  got="$(docker exec dioscuri sha256sum "$path" | cut -c1-64)"
  [ "$got" = "$pre" ] || { log "$path in the container is not the version the change was made from"; exit 1; }
  [ "$(sha256sum "$D/${path#/app/}" | cut -c1-64)" = "$new" ] || { log "kit file for $path is not the expected one"; exit 1; }
done < "$D/expect.txt"
extra="$(docker diff dioscuri | grep -E '^[AC] /app/' | while read -r k p; do docker exec dioscuri test -d "$p" || echo "$k $p"; done || true)"
[ -z "$extra" ] || { log "the container holds files its image does not have: $extra"; exit 1; }
docker build --pull=false --network=none -q --build-arg BASE="$OLD_TAG" -t "$NEW_TAG" "$D" > "$D/build.log" 2>&1
NEW="$(docker image inspect -f '{{.Id}}' "$NEW_TAG")"
docker run --rm --network none -v "$D/smoke.mjs:/tmp/smoke.mjs:ro" --entrypoint node "$NEW_TAG" /tmp/smoke.mjs > "$D/smoke.log" 2>&1 \
  || { log "smoke failed in the new image"; tail -5 "$D/smoke.log"; exit 1; }
log "smoke in the new image: $(tail -1 "$D/smoke.log")"
docker run --rm --network none -v "$D/smoke.mjs:/tmp/smoke.mjs:ro" --entrypoint node "$OLD_TAG" /tmp/smoke.mjs > "$D/smoke-old.log" 2>&1 \
  && { log "the smoke passes on the running image too: it proves nothing"; exit 1; } || log "the running image fails the smoke, as it must"
log "BUILD-OK $NEW_TAG = $NEW"
[ "${1:-}" = build ] && exit 0
cp -p docker-compose.yml "$D/docker-compose.yml.before"
pin "$NEW_TAG" "2026-12-24 a cut model answer is asked for again, over dioscuri-ws-20261205; rollback: $OLD_TAG"
log "start"
docker compose up -d --no-build dioscuri >> "$D/switch.log" 2>&1
ok=1
healthy || ok=0
[ "$(docker inspect -f '{{.Image}}' dioscuri)" = "$NEW" ] || ok=0
log "health=$(docker inspect -f '{{.State.Health.Status}}' dioscuri) image=$(docker inspect -f '{{.Image}}' dioscuri)"
sleep 20
# The log goes to a file first: `docker logs | grep -q` ends the pipe early, and under pipefail that reads as "not found".
docker logs dioscuri > "$D/start.log" 2>&1 || true
curl -s -m 10 http://127.0.0.1:8790/health > "$D/health.json" || true
grep -q '"telegram":true,"discord":true' "$D/health.json" || { log "an adapter is not up: $(cut -c1-160 "$D/health.json")"; ok=0; }
for want in 'telegram adapter started' 'KERYX blog relay armed' 'KERYX numbers relay armed' 'demo screenshot provider armed'; do
  grep -q "$want" "$D/start.log" || { log "missing in the start log: $want"; ok=0; }
done
grep -q 'AI meme provider armed' "$D/start.log" && { log "the image generator is armed again"; ok=0; }
errors="$(grep -c -E '"level":"error"' "$D/start.log" || true)"
log "error lines since start: $errors"
[ "$errors" = 0 ] || ok=0
if [ "$ok" = 1 ]; then log "SWITCH-OK $NEW_TAG = $NEW"; else
  log "CHECKS-FAILED"; "$0" rollback; exit 1
fi
