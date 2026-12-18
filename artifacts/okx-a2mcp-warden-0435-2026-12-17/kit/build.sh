#!/usr/bin/env bash
# Check the running gateway against expect.txt, build the overlay FROM its image, check the result.
set -euo pipefail
C=okx-a2mcp; NEW="$1"; D="$(cd "$(dirname "$0")" && pwd)"
IMG="$(docker inspect -f '{{.Image}}' "$C")"
while read -r path pre; do
  got="$(docker exec "$C" sha256sum "$path" | cut -c1-64)"
  [ "$got" = "$pre" ] || { echo "$path is $got, not $pre"; exit 3; }
done < "$D/expect.txt"
[ "$(docker exec "$C" node -p "require('/app/node_modules/@aimarket/warden/package.json').version")" = 0.35.0 ] || { echo "running WARDEN is not 0.35.0"; exit 3; }
echo "c891fea921a13ca71880d6b8fc62ae8c2073e614969c603f17c477e0773acd2f  $D/aimarket-warden-0.43.5.tgz" | sha256sum -c - >/dev/null
rm -rf "$D/package" && tar -xzf "$D/aimarket-warden-0.43.5.tgz" -C "$D"
if docker image inspect "$NEW" >/dev/null 2>&1; then echo "tag $NEW exists" >&2; exit 1; fi
BASE="okx-a2mcp-base-warden-0435-20261217:live"; docker tag "$IMG" "$BASE"
docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" -f "$D/Dockerfile" "$D" >/dev/null
run() { docker run --rm --network none --entrypoint sh "$NEW" -c "$1"; }
[ "$(run 'node -p "require(\"/app/node_modules/@aimarket/warden/package.json\").version"')" = 0.43.5 ]
[ "$(run 'sha256sum /app/package.json /app/package-lock.json' | cut -c1-64 | tr '\n' ' ')" = "$(sha256sum "$D/package.json" "$D/package-lock.json" | cut -c1-64 | tr '\n' ' ')" ]
# everything outside the WARDEN folder, the two package files and npm's hidden lock must be byte-identical to the base
a="$(docker run --rm --network none --entrypoint sh "$BASE" -c 'cd /app && find src vendor node_modules -type f -not -path "node_modules/@aimarket/warden/*" -not -name .package-lock.json | sort | xargs sha256sum | sha256sum')"
b="$(run 'cd /app && find src vendor node_modules -type f -not -path "node_modules/@aimarket/warden/*" -not -name .package-lock.json | sort | xargs sha256sum | sha256sum')"
[ "$a" = "$b" ] || { echo "files outside WARDEN differ from the base"; exit 5; }
echo "base=$IMG new=$NEW $(docker image inspect -f '{{.Id}}' "$NEW") rest-of-app=${b%% *}"
