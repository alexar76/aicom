#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
container=atlas-atlas-1
old_image=sha256:e36ad7d10c4ec0eb29ee2f4a71f8f78c972aa24298bc504a31306f8e6145926a
new_image=atlas-nexrad-20261206:atlas-atlas-1
prior=/root/atlas-a11y-20261205
[[ $(docker inspect -f '{{.Image}}' "$container") == "$old_image" ]]
test -r "$prior/rollout_container.py"
diff=$(docker diff "$container" | awk '$2 ~ /^\/app\// && $2 !~ /__pycache__|\.pyc$/')
if [[ -n "$diff" ]]; then
  while read -r kind path; do
    if [[ "$kind" == D ]] || ! docker exec "$container" test -d "$path"; then
      echo "Refusing to hide a running application overlay: $kind $path" >&2
      exit 1
    fi
  done <<< "$diff"
fi
if [[ ${1:-} != --validate-only ]]; then
  bash "$prior/build.sh" "$container" "$new_image" "$PWD/overlay"
fi
static_files=(/app/atlas/_static/index.html /app/atlas/_static/assets/atlas.css /app/atlas/_static/assets/i18n.js /app/frontend/public/index.html)
sha_before=$(docker exec "$container" sha256sum "${static_files[@]}")
sha_after=$(docker run --rm --network none --entrypoint sha256sum "$new_image" "${static_files[@]}")
[[ "$sha_before" = "$sha_after" ]]
python3 - "$container" "$new_image" <<'PY'
import json
import re
import subprocess
import sys

container, image = sys.argv[1:]
values = dict(entry.split("=", 1) for entry in json.loads(
    subprocess.check_output(["docker", "inspect", container])
)[0]["Config"]["Env"])
typed = (
    "GAIA_TIMEOUT_S", "GAIA_CONCURRENCY", "GAIA_REQUESTS_PER_MINUTE", "READING_TTL_S",
    "RATE_LIMIT_PER_MIN", "WATCHBOX_OPEN_SIGNUP", "WATCHBOX_SELF_SERVE_MAX",
    "FIRMS_HOTSPOT_LIMIT", "FIRMS_MAP_PIN_LIMIT", "POLL_INTERVAL_S",
)
command = ["docker", "run", "--rm", "--network", "none", "--entrypoint", "python"]
for setting in typed:
    key = "ATLAS_" + setting
    value = values.get(key, "")
    if not re.fullmatch(r"[0-9.]+|true|false|yes|no|on|off", value, re.IGNORECASE):
        raise RuntimeError(f"Missing typed runtime setting {key}")
    command.extend(["-e", f"{key}={value}"])
subprocess.run(command + [image, "-c", "from atlas.main import app; "
                "from atlas.status_archive import DEFAULT_RETENTION_DAYS; "
                "assert DEFAULT_RETENTION_DAYS == 730; "
                'assert "/api/v1/radar/status-history" in app.openapi()["paths"]; '
                'print("Candidate import, retention and OpenAPI verified")'], check=True)
PY
