#!/usr/bin/env bash
# Overlay the production v2 app with the approved main snapshot. Run on histor-new.
set -euo pipefail
kit="$(cd "$(dirname "$0")" && pwd)"
cd /opt/histor-log-v2
container=histor-log-v2-log-1
old_tag=histor-log-v2:01431-20261225
old_id=sha256:c437d509df146b9ce4ef3d5aae38dbc09b8ac34a6efcc56f14fd2c7821dce0a1
new_tag=histor-log-v2:01432-evidence-20261226
compose=(docker compose -p histor-log-v2 -f compose.yml)
base=http://127.0.0.1:9491
mapfile -t files < <(awk '{print $2}' "$kit/main.sha")

check_live() {
  docker exec -w /app "$container" sha256sum "${files[@]}" | diff -u "$1" -
}

wait_healthy() {
  local attempt
  for attempt in $(seq 1 60); do
    if [[ $(docker inspect -f '{{.State.Health.Status}}' "$container") == healthy ]]; then return 0; fi
    sleep 2
  done
  return 1
}

idle() {
  local active timer scheduled seconds now
  active="$(docker exec histor-log-v2-db-1 sh -c 'psql -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Atc "SELECT kind FROM runs WHERE finished_at IS NULL AND kind <> '\''remote'\''"')"
  if [[ -n "$active" ]] || systemctl is-active -q histor-log-v2-witness-push.service histor-log-v2-backup.service histor-offhost-backup.service; then
    echo "HISTOR busy (unfinished runs: ${active:-none}); retry when idle" >&2
    return 75
  fi
  now="$(date +%s)"
  for timer in histor-log-v2-witness-push.timer histor-log-v2-backup.timer; do
    scheduled="$(systemctl show "$timer" -p NextElapseUSecRealtime --value)"
    seconds="$(date -d "$scheduled" +%s)"
    if (( seconds - now < 180 )); then echo "$timer due within three minutes; retry later" >&2; return 75; fi
  done
}

case "${1:-}" in
  build)
    [[ $(docker inspect -f '{{.Image}}' "$container") == "$old_id" ]]
    [[ $(docker image inspect -f '{{.Id}}' "$old_tag") == "$old_id" ]]
    check_live "$kit/previous.sha"
    (cd "$kit/payload" && sha256sum -c --quiet "$kit/main.sha")
    docker build --pull=false --network=none -q -t "$new_tag" -f - "$kit/payload" <<DOCKERFILE
FROM $old_tag
COPY histor/ /app/histor/
COPY pyproject.toml /app/pyproject.toml
RUN python -B -c 'import histor.app, histor.check, histor.store; assert histor.__version__ == "0.14.32"'
DOCKERFILE
    docker run --rm --network none --workdir /app --entrypoint sha256sum "$new_tag" "${files[@]}" | diff -u "$kit/main.sha" -
    docker image inspect -f '{{.Id}}' "$new_tag" | tee "$kit/image-id"
    ;;
  switch)
    [[ $(docker inspect -f '{{.Image}}' "$container") == "$old_id" ]]
    [[ $(docker image inspect -f '{{.Id}}' "$new_tag") == "$(cat "$kit/image-id")" ]]
    check_live "$kit/previous.sha"
    idle
    curl -fsS --max-time 10 "$base/log/v2/checkpoint" > "$kit/before.checkpoint"
    grep -qx "HISTOR_IMAGE=$old_tag" .env
    cp -p .env "$kit/env.before"
    restore() {
      echo "Rollout check failed; restoring $old_tag" >&2
      cp -p "$kit/env.before" .env
      "${compose[@]}" up -d --no-deps --no-build --pull never log
      wait_healthy
    }
    trap restore ERR
    sed -i "s|^HISTOR_IMAGE=.*|HISTOR_IMAGE=$new_tag|" .env
    "${compose[@]}" up -d --no-deps --no-build --pull never log
    wait_healthy
    check_live "$kit/main.sha"
    curl -fsS --max-time 12 "$base/health" | tee "$kit/health.json"
    curl -fsS --max-time 12 "$base/log/v2/checkpoint" > "$kit/after.checkpoint"
    curl -fsS --max-time 12 "$base/api/v1/changes/1049608/evidence" > "$kit/formguide.json"
    python3 - "$kit" <<'PY'
import json
import sys
from pathlib import Path

kit = Path(sys.argv[1])
before = (kit / "before.checkpoint").read_text().splitlines()
after = (kit / "after.checkpoint").read_text().splitlines()
health = json.loads((kit / "health.json").read_bytes())
change = json.loads((kit / "formguide.json").read_bytes())
assert after[0] == before[0] == "logs.modelmarket.dev/log/v2"
assert int(after[1]) >= int(before[1])
assert after[1] != before[1] or after[2] == before[2]
assert health["ok"] and health["version"] == "0.14.32" and health["store"] == "postgresql"
assert change["type"] == "histor.change-evidence/v1" and change["changeId"] == 1049608
print(f"\nCheckpoint {before[1]} -> {after[1]}, Formguide evidence HTTP 200")
PY
    trap - ERR
    ;;
  rollback)
    [[ $(docker inspect -f '{{.Image}}' "$container") == "$(cat "$kit/image-id")" ]]
    idle
    cp -p "$kit/env.before" .env
    "${compose[@]}" up -d --no-deps --no-build --pull never log
    wait_healthy
    check_live "$kit/previous.sha"
    ;;
  *) echo "usage: $0 build|switch|rollback" >&2; exit 2 ;;
esac
