#!/usr/bin/env bash
# MOMUS Treasury on admin-vps: no cross-origin access by default (aicom main 92b86d755). Built FROM the image that runs
# now (audit-20261202:momus-treasury, ef3c552c — NOT the compose file's hc-live-20261031 tag, which a plain
# `compose up` would roll back to) with main's treasury/service.py and treasury/__init__.py overlaid; every other file
# of the running image stays. The compose file gets the new image tag and TREASURY_CORS_ORIGINS defaulting to empty.
#
#   ./treasury.sh build | switch | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
cd /root/momus-deploy

old=sha256:ef3c552ce439aefe239d7f8054e673524d9b63b58c79242860558fbb1a55d3a3
base=aicom-security:momus-treasury-pre-cors-20261212
candidate=aicom-security:momus-treasury-cors-20261212
container=momus-treasury
compose=(docker compose -f docker-compose.prod.yml)
url=http://127.0.0.1:9411

up() {
    "${compose[@]}" up -d --no-deps --no-build --pull never momus-treasury || return 1
    for _ in $(seq 1 30); do
        if curl -fsS --max-time 5 "$url/health" >/dev/null 2>&1; then
            test "$(docker inspect -f '{{.Image}}' "$container")" = "$1"
            return $?
        fi
        sleep 2
    done
    return 1
}

check() {
    curl -fsS --max-time 10 "$url/health" >/dev/null &&
    curl -fsS --max-time 10 "$url/ledger" >/dev/null &&
    # no CORS header for a foreign origin
    ! curl -fsS -D - -o /dev/null --max-time 10 -H 'Origin: https://evil.example' "$url/health" | grep -qi '^access-control-allow-origin' &&
    # the payout path answers a call without the client token exactly as before the switch (recorded by build)
    test "$(curl -s -o /dev/null -w '%{http_code}' --max-time 10 -X POST -H 'Content-Type: application/json' -d '{}' "$url/authorize")" = "$(cat "$D/authorize-no-token.code")" &&
    docker exec "$container" python -c 'import treasury; assert treasury.__version__ == "0.1.5"'
}

# The saved compose file names hc-live-20261031 (531ed241), not the image that ran (ef3c552c); a rollback points the
# service at $base, which is that image, and keeps CORS as it was.
restore() {
    cp -p "$D/docker-compose.prod.yml.pre-cors-20261212" docker-compose.prod.yml
    python3 - "$base" <<'PYEOF'
import re, sys
p = "docker-compose.prod.yml"; s = open(p).read()
block = s[s.index("  momus-treasury:\n"):s.index("  momus-canary:\n")]
new = re.sub(r"(?m)^    image: .*$", f"    image: {sys.argv[1]}  # the image that ran until 2026-12-12 (rollback)", block, count=1)
open(p, "w").write(s.replace(block, new))
PYEOF
}

if [ "${1:-}" = rollback ]; then
    restore
    up "$old"
    echo "Treasury restored $old"
    exit 0
fi

test "$(docker inspect -f '{{.Image}}' "$container")" = "$old"
if [ "${1:-}" = build ]; then
    docker exec "$container" sha256sum /app/treasury/treasury/service.py | grep -q '^'"$(cat "$D/service.py.prev.sha256")"
    docker tag "$old" "$base"
    docker build --pull=false --network=none --build-arg "BASE=$base" -t "$candidate" -f - "$D/files" <<'EOF'
ARG BASE
FROM ${BASE}
COPY service.py __init__.py /app/treasury/treasury/
# importing treasury.service creates keys (it runs at start-up), so the build only compiles it
RUN python -B -c 'import treasury; assert treasury.__version__ == "0.1.5"' && python -B -c 'import ast; ast.parse(open("/app/treasury/treasury/service.py").read())'
EOF
    curl -s -o /dev/null -w '%{http_code}' --max-time 10 -X POST -H 'Content-Type: application/json' -d '{}' "$url/authorize" > "$D/authorize-no-token.code"
    echo "authorize without token answers $(cat "$D/authorize-no-token.code") now"
    docker image inspect -f '{{.Id}}' "$candidate" | tee "$D/image-id"
    exit 0
fi

test "${1:-}" = switch
image="$(cat "$D/image-id")"
test "$(docker image inspect -f '{{.Id}}' "$candidate")" = "$image"
cp -p docker-compose.prod.yml "$D/docker-compose.prod.yml.pre-cors-20261212"
python3 - "$candidate" <<'EOF'
import re, sys
p = "docker-compose.prod.yml"; s = open(p).read()
block = s[s.index("  momus-treasury:\n"):s.index("  momus-canary:\n")]
new = re.sub(r"(?m)^    image: .*$", f"    image: {sys.argv[1]}  # no CORS by default, 2026-12-12 (main 92b86d755)", block, count=1)
new = new.replace("TREASURY_CORS_ORIGINS: ${TREASURY_CORS_ORIGINS:-*}", "TREASURY_CORS_ORIGINS: ${TREASURY_CORS_ORIGINS:-}")
assert new != block and "TREASURY_CORS_ORIGINS:-}" in new
open(p, "w").write(s.replace(block, new))
EOF
if up "$image" && check; then
    docker inspect -f 'Treasury LIVE {{.Image}} started {{.State.StartedAt}} restarts={{.RestartCount}}' "$container"
    exit 0
fi
echo "Treasury check failed; restoring the previous image and compose file" >&2
restore
up "$old" && echo "Treasury restored $old" || echo "Treasury rollback did not pass health" >&2
exit 1
