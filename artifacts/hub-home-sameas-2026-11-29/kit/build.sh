#!/usr/bin/env bash
# build.sh CONTAINER — image FROM the running one with the new home page. Refuses unless the running page is main's.
set -euo pipefail
C="$1"; D="$(cd "$(dirname "$0")" && pwd)"
BASE="$(docker inspect -f '{{.Config.Image}}' "$C")"
h="$(docker exec "$C" sha256sum /app/terminal-home.html | cut -c1-12)"
[[ "$h" == e1d7160f99bb ]] || { echo "unexpected /app/terminal-home.html in $C: $h"; exit 3; }
copied="$(docker diff "$C" | grep -E '^[AC] /app/' | grep -vE '__pycache__|\.pyc$' | while read -r kind path; do
  docker exec "$C" test -d "$path" || echo "$kind $path"; done || true)"
[[ -z "$copied" ]] || { echo "files in $C that its image does not have:"; echo "$copied"; exit 4; }
NEW="${BASE%-homesameas-20261129}-homesameas-20261129"
docker build -q --build-arg BASE="$BASE" -t "$NEW" "$D" >/dev/null
docker run --rm --network none --entrypoint python "$NEW" -c '
import json, re
s = open("/app/terminal-home.html").read()
d = json.loads(re.search(r"<script type=\"application/ld\+json\">(.*?)</script>", s, re.S).group(1))
org = d["@graph"][0]; assert "https://bsky.app/profile/alexar76.bsky.social" in org["sameAs"] and org["alternateName"]
print("smoke ok", len(org["sameAs"]), "profiles")' | tail -1
echo "$NEW"
