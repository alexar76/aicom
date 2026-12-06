#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
container=atlas-atlas-1
base=atlas-nexrad-20261206:atlas-atlas-1
base_id=sha256:b124d263d6a3b74ac956cbba0e15f17a114db27287c3ab3c46f8e20c376437b7
image=atlas-nexrad-history-20261206:atlas-atlas-1
[[ $(docker inspect -f '{{.Image}}' "$container") == "$base_id" ]]
[[ $(docker image inspect -f '{{.Id}}' "$base") == "$base_id" ]]
diff=$(docker diff "$container" | awk '$2 ~ /^\/app\// && $2 !~ /__pycache__|\.pyc$/')
if [[ -n "$diff" ]]; then
  while read -r kind path; do
    if [[ "$kind" == D ]] || ! docker exec "$container" test -d "$path"; then
      echo "Refusing to hide a running application overlay: $kind $path" >&2
      exit 1
    fi
  done <<< "$diff"
fi
while read -r path old new; do
  if [[ "$old" == absent ]]; then
    docker exec "$container" test ! -e "$path"
  else
    test "$(docker exec "$container" sha256sum "$path" | cut -c1-64)" = "$old" || { echo "Baseline changed: $path" >&2; exit 1; }
  fi
done < overlay/expect.txt
docker build --pull=false --network=none --build-arg BASE="$base" -q -t "$image" overlay
mapfile -t all_paths < <(cut -d' ' -f1 overlay/expect.txt)
docker run --rm --network none --entrypoint sha256sum "$image" "${all_paths[@]}" | awk '{print $2,$1}' > image-files.sha256
awk '{print $1,$3}' overlay/expect.txt | diff -u - image-files.sha256
python3 - "$container" "$image" <<'PY'
import json, re, subprocess, sys
container, image = sys.argv[1:]
values = dict(entry.split('=', 1) for entry in json.loads(
    subprocess.check_output(['docker','inspect',container])
)[0]['Config']['Env'])
command = ['docker','run','--rm','--network','none','--entrypoint','python']
for setting in ('GAIA_TIMEOUT_S','GAIA_CONCURRENCY','GAIA_REQUESTS_PER_MINUTE','READING_TTL_S','RATE_LIMIT_PER_MIN',
                'WATCHBOX_OPEN_SIGNUP','WATCHBOX_SELF_SERVE_MAX','FIRMS_HOTSPOT_LIMIT','FIRMS_MAP_PIN_LIMIT','POLL_INTERVAL_S'):
    key = 'ATLAS_' + setting
    value = values.get(key, '')
    if not re.fullmatch(r'[0-9.]+|true|false|yes|no|on|off', value, re.IGNORECASE):
        raise RuntimeError(f'Missing typed runtime setting {key}')
    command.extend(['-e', f'{key}={value}'])
subprocess.run(command+[image,'-c','from atlas.main import app; from atlas.radar_timeline import build_timeline; '
               'paths = app.openapi()["paths"]; assert "/api/v1/radar/status-timeline" in paths and '
               '"/api/v1/radar/status-history" in paths; print("Candidate timeline API and manifest verified")'],check=True)
PY
