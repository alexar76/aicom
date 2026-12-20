#!/usr/bin/env bash
# HISTOR 0.14.16 on the HISTOR host (2026-12-19): remote gap figures over readable endpoints only, a login or a
# robots.txt refusal asked weekly after three in a row, `dns` for a host name that does not resolve; with them the
# two lint-only files of 0.14.15, so the running package equals main. After the switch:
# scripts/ops/histor-momus/rebind.sh.
#
#   ./histor.sh build | switch | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd /opt/histor

old=sha256:2f76be258a327fd925569c65389df6f544c39b3880d438cc99dccb5b588ba093
base=histor-histor:pre-01416-20261219
candidate=histor-histor:01416-20261219
container=histor-histor-1
url=http://127.0.0.1:9490
compose=(docker compose -p histor -f docker-compose.yml -f docker-compose.postgres.yml)
files="histor/__init__.py histor/config.py histor/lineage.py histor/mcpclient.py histor/netguard.py histor/remote_schedule.py histor/signed_revisions.py"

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

test "$(docker inspect -f '{{.Image}}' "$container")" = "$old"
test "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$old"
if [ "${1:-}" = build ]; then
    docker exec "$container" sh -c "cd /app && sha256sum $files" | sort -k2 | diff -u - "$D/live.sha"
    (cd "$D" && sha256sum -c --quiet new.sha)
    docker tag "$old" "$base"
    docker build --pull=false --network=none -q --build-arg "BASE=$base" -t "$candidate" -f - "$D/histor" <<'DOCKERFILE' >/dev/null
ARG BASE
FROM ${BASE}
COPY __init__.py config.py lineage.py mcpclient.py netguard.py remote_schedule.py signed_revisions.py /app/histor/
RUN python -B -c 'import histor; assert histor.__version__ == "0.14.16"; from histor.app import create_app; from histor.crawler import Crawler; from histor.remote_schedule import RemoteSchedule; from histor.config import Settings; from histor.netguard import UnresolvedHost, BlockedAddress; assert issubclass(UnresolvedHost, BlockedAddress) and RemoteSchedule.REFUSED == {"http-401", "robots-disallowed"} and Settings.__dataclass_fields__["remote_refused_interval_s"].default == 604800; from histor.mcpclient import McpReader; from histor.tls import client_context; from histor.lineage import record; import histor.signed_revisions'
DOCKERFILE
    docker run --rm --network none --entrypoint sh "$candidate" -c "cd /app && sha256sum $files" | sort -k2 | diff -u - <(cd "$D" && cat new.sha | sed 's#  histor/#  histor/#')
    docker image inspect -f '{{.Id}}' "$candidate" | tee "$D/image-id"
    exit 0
fi

test "${1:-}" = switch
image="$(cat "$D/image-id")"
test "$(docker image inspect -f '{{.Id}}' "$candidate")" = "$image"
# A crawl blocks the switch; a remote run does not (see the 0.14.14 kit for why).
active="$(docker exec histor-histor-postgres-1 sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT kind FROM runs WHERE finished_at IS NULL AND kind <> '"'"'remote'"'"' ORDER BY id"')"
if [ -n "$active" ] || systemctl is-active -q histor-witness-push.service histor-peers.service histor-backup.service histor-offhost-backup.service histor-log-v2-witness-push.service; then
    echo "HISTOR busy (unfinished runs: ${active:-none}); retry switch when idle"
    exit 75
fi
for t in histor-witness-push.timer histor-log-v2-witness-push.timer; do
    next="$(date -d "$(systemctl show "$t" -p NextElapseUSecRealtime --value)" +%s 2>/dev/null || echo 0)"
    if [ "$next" -gt 0 ] && [ $((next - $(date +%s))) -lt 120 ]; then
        echo "$t due within two minutes; retry switch after it"
        exit 75
    fi
done
first="$(curl -s "$url/api/v1/log/sth" | python3 -c 'import json,sys; print(json.load(sys.stdin)["treeSize"])')"

check() {
    python3 - "$url" "$first" <<'PY'
import json, sys, time, urllib.error, urllib.request
url, first = sys.argv[1], int(sys.argv[2])
def get(path, timeout=20):
    try:
        with urllib.request.urlopen(url + path, timeout=timeout) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")
code, health = get("/health")
assert code == 200 and health["ok"] and health["store"] == "postgresql" and health["version"] == "0.14.16", health
deadline = time.time() + 240
while time.time() < deadline:
    stats = get("/api/v1/stats", timeout=60)[1]
    size = get("/api/v1/log/sth")[1]["treeSize"]
    rp = stats.get("remotePolling", {})
    if rp.get("enabled") and "failing" in rp and "readable" in rp and size > first:
        assert get("/api/v1/log/proof/consistency?first=%d&second=%d" % (first, size))[0] == 200
        print("checks passed: head", first, "->", size, "| readable", rp["readable"], "mean gap h",
              round((rp["lastGapMeanSeconds"] or 0) / 3600, 1), "| failing", rp["failing"]["total"])
        break
    time.sleep(10)
else:
    raise SystemExit("no newer signed head, or no new remotePolling fields, within four minutes")
PY
}

if up "$image" && check; then
    docker inspect -f 'HISTOR LIVE {{.Image}} health={{.State.Health.Status}} restarts={{.RestartCount}}' "$container"
    exit 0
fi

echo "HISTOR validation failed; restoring previous image" >&2
if up "$old"; then
    echo "HISTOR restored $old"
else
    echo "HISTOR rollback did not pass health" >&2
fi
exit 1
