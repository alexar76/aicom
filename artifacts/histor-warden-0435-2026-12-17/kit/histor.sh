#!/usr/bin/env bash
# HISTOR's scanner to WARDEN 0.43.5 (ruleset 25) on the HISTOR host. HISTOR's own code does not change.
# The image was built and verified beforehand (build.log, verify.log, image-id) and passed by MOMUS as a candidate.
# After the switch: on the MOMUS host `skopos-warden-quality live <image>`; here, sync /opt/histor/scanner.
#
#   ./histor.sh switch | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd /opt/histor

old=sha256:03cbba0c9f46f1a7d8b2996fd796c1dcd2c26f7dd12fab894ca84d091cc2d46f
candidate=histor-histor:warden-0435b-20261217
container=histor-histor-1
url=http://127.0.0.1:9490
compose=(docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml)
meta() { docker exec histor-histor-postgres-1 sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT value FROM meta WHERE key = '"'"''"$1"''"'"'"'; }

up() {
    local image="$1"
    docker tag "$image" histor-histor:latest || return 1
    "${compose[@]}" up -d --no-deps --no-build --pull never histor || return 1
    for _ in $(seq 1 60); do
        if [ "$(docker inspect -f '{{.State.Health.Status}}' "$container" 2>/dev/null)" = healthy ]; then
            test "$(docker inspect -f '{{.Image}}' "$container")" = "$image"
            return $?
        fi
        sleep 2
    done
    return 1
}

if [ "${1:-}" = rollback ]; then
    test "$(docker inspect -f '{{.Image}}' "$container")" = "$(cat "$D/image-id")"
    up "$old"
    echo "HISTOR restored $old"
    exit 0
fi

test "${1:-}" = switch
test "$(docker inspect -f '{{.Image}}' "$container")" = "$old"
test "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$old"
image="$(cat "$D/image-id")"
test "$(docker image inspect -f '{{.Id}}' "$candidate")" = "$image"
# A crawl blocks the switch; a remote run does not (see the 0.14.14 kit: its committed reads stay, reads in flight
# stay due, and the restart marks the run "interrupted").
active="$(docker exec histor-histor-postgres-1 sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT kind FROM runs WHERE finished_at IS NULL AND kind <> '"'"'remote'"'"' ORDER BY id"')"
if [ -n "$active" ] || systemctl is-active -q histor-witness-push.service histor-peers.service histor-backup.service histor-offhost-backup.service; then
    echo "HISTOR busy (unfinished runs: ${active:-none}); retry switch when idle"
    exit 75
fi
next_push="$(date -d "$(systemctl show histor-witness-push.timer -p NextElapseUSecRealtime --value)" +%s 2>/dev/null || echo 0)"
if [ "$next_push" -gt 0 ] && [ $((next_push - $(date +%s))) -lt 120 ]; then
    echo "witness push due within two minutes; retry switch after it"
    exit 75
fi
{ echo "before: warden_package=$(meta warden_package) pattern_set=$(meta pattern_set) record_set=$(meta record_set)"; } > "$D/meta.before"

check() {
    python3 - "$url" <<'PY'
import json, sys, time, urllib.error, urllib.request
url = sys.argv[1]
def get(path, timeout=20):
    try:
        with urllib.request.urlopen(url + path, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
code, health = get("/health")
assert code == 200 and health["ok"] and health["store"] == "postgresql" and health["version"] == "0.14.14", health
first = get("/api/v1/log/sth")[1]["treeSize"]
assert get("/api/v1/log/proof/consistency?first=4419348&second=%d" % first)[0] == 200
# The remote lane must be running again and keep publishing: a newer head within three minutes.
deadline = time.time() + 180
while time.time() < deadline:
    stats = get("/api/v1/stats", timeout=60)[1]
    size = get("/api/v1/log/sth")[1]["treeSize"]
    if stats.get("remotePolling", {}).get("enabled") and size > first:
        print("checks passed: head", first, "->", size)
        break
    time.sleep(10)
else:
    raise SystemExit("no newer signed head within three minutes")
PY
}

# The scanner: the installed build is the accepted one, the crawler registered the new package and pattern set,
# scans under the new pattern set are being stored, and no batch failed in the scanner.
scanner() {
    docker exec "$container" sh -c 'cd /app && node scanner/check-build.mjs' | grep -q '@aimarket/warden@0.43.5: 4f02cb1958f76fce309027ec23fe80a9f16c9123d52e5c04c254d32604a5f35e' || return 1
    local want='sha256-' pkg='' set=''
    for _ in $(seq 1 36); do
        pkg="$(meta warden_package)"; set="$(meta pattern_set)"
        [ "$pkg" = '@aimarket/warden@0.43.5' ] && break
        sleep 5
    done
    [ "$pkg" = '@aimarket/warden@0.43.5' ] || { echo "crawler did not register the new package (meta says $pkg)"; return 1; }
    local n=0
    for _ in $(seq 1 36); do
        n="$(docker exec histor-histor-postgres-1 sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT count(*) FROM (SELECT 1 FROM scans WHERE pattern_set = (SELECT value FROM meta WHERE key = '"'"'pattern_set'"'"') LIMIT 50) s"')"
        [ "$n" -ge 20 ] && break
        sleep 5
    done
    [ "$n" -ge 20 ] || { echo "only $n scans stored under the new pattern set in three minutes"; return 1; }
    docker logs --since 10m "$container" > "$D/after-switch.log" 2>&1 || true
    local failed; failed="$(grep -c -E 'WARDEN scan of a batch|scanner (exited|could not run|wrote a line)|scan of .* failed' "$D/after-switch.log" || true)"
    echo "scanner: $pkg pattern_set=$set scans_under_new_set>=$n scanner_failures_in_log=$failed"
    [ "$failed" = 0 ]
}

if up "$image" && check && scanner; then
    echo "after: warden_package=$(meta warden_package) pattern_set=$(meta pattern_set) record_set=$(meta record_set)" > "$D/meta.after"
    docker inspect -f 'HISTOR LIVE {{.Image}} health={{.State.Health.Status}} restarts={{.RestartCount}}' "$container"
    exit 0
fi

echo "HISTOR validation failed; restoring previous image" >&2
docker logs --since 15m "$container" > "$D/failed-switch.log" 2>&1 || true
if up "$old"; then
    echo "HISTOR restored $old"
else
    echo "HISTOR rollback did not pass health" >&2
fi
exit 1
