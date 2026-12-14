#!/usr/bin/env bash
# HISTOR on the HISTOR host: HISTOR_CRAWL_WORKERS 24 -> 48 (same image; container recreated with the new env).
#   ./workers.sh switch | rollback        (exit 75 = busy, retry)
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd /opt/histor
image=sha256:0902cd995967efc840e7067a1ac7faa1c0c4966b7b8fe7cac3060843489a5240
container=histor-histor-1
compose=(docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml)
case "${1:-}" in switch) from=24; to=48 ;; rollback) from=48; to=24 ;; *) echo "usage: workers.sh switch|rollback"; exit 2 ;; esac

test "$(docker inspect -f '{{.Image}}' "$container")" = "$image"
test "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$image"
grep -qx "HISTOR_CRAWL_WORKERS=$from" .env
active="$(docker exec histor-histor-postgres-1 sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT kind FROM runs WHERE finished_at IS NULL ORDER BY id"')"
if [ -n "$active" ] || systemctl is-active -q histor-witness-push.service histor-peers.service histor-backup.service histor-offhost-backup.service; then
    echo "HISTOR busy (unfinished runs: ${active:-none}); retry when idle"; exit 75
fi

up() {
    "${compose[@]}" up -d --no-deps --no-build --pull never histor || return 1
    for _ in $(seq 1 60); do
        [ "$(docker inspect -f '{{.State.Health.Status}}' "$container" 2>/dev/null)" = healthy ] && break
        sleep 2
    done
    [ "$(docker inspect -f '{{.State.Health.Status}}' "$container")" = healthy ] &&
        [ "$(docker inspect -f '{{.Image}}' "$container")" = "$image" ] &&
        [ "$(docker exec "$container" printenv HISTOR_CRAWL_WORKERS)" = "$1" ]
}
check() {
    python3 - <<'PY'
import json, time, urllib.request
url = "http://127.0.0.1:9490"
get = lambda p: json.loads(urllib.request.urlopen(url + p, timeout=60).read())
h = get("/health"); assert h["ok"] and h["version"] == "0.14.11", h
first = get("/api/v1/log/sth")["treeSize"]
deadline = time.time() + 180
while time.time() < deadline:
    if get("/api/v1/stats").get("remotePolling", {}).get("enabled") and get("/api/v1/log/sth")["treeSize"] > first:
        print("checks passed: head", first, "->", get("/api/v1/log/sth")["treeSize"]); break
    time.sleep(10)
else:
    raise SystemExit("no newer signed head within three minutes")
PY
}

cp -p .env "$D/env.before-$1"
sed -i "s/^HISTOR_CRAWL_WORKERS=$from\$/HISTOR_CRAWL_WORKERS=$to/" .env
if up "$to" && check; then
    echo "HISTOR LIVE workers=$to image=$image"; exit 0
fi
echo "failed; restoring HISTOR_CRAWL_WORKERS=$from" >&2
cp -p "$D/env.before-$1" .env
up "$from" && echo "restored workers=$from" || echo "restore did not pass health" >&2
exit 1
