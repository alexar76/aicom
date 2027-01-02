#!/usr/bin/env bash
# Build the release evidence in this repository. Only the two supported,
# installed builds are run. Never invoke arbitrary commands from a manifest.
set -euo pipefail
cd "$(dirname "$0")/.."
dest="${1:?usage: build_mcp_release_menus.sh NEW_OUTPUT_DIR [ARGUS_DIR WARDEN_DIR]}"
argus="${2:-argus}"
warden="${3:-warden}"
if [[ "$#" == 1 ]]; then
  npm --prefix "$argus" run build
  npm --prefix "$warden" run build
elif [[ "$#" != 3 ]]; then
  echo "Pass both installed package paths or neither" >&2
  exit 1
fi
mkdir "$dest"
for id in argus warden; do
  dir="$argus"
  if [[ "$id" == warden ]]; then dir="$warden"; fi
  version=$(node -p 'JSON.parse(require("fs").readFileSync(process.argv[1])).version' "$dir/package.json")
  [[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]]
  filename="$id-$version.json"
  reference="okx-a2mcp/src/mcp/menus/$filename"
  if [[ ! -f "$reference" ]]; then reference="deploy/mcp-menus/candidates/$filename"; fi
  test -s "$reference" || { echo "Missing reviewed $filename" >&2; exit 1; }
  node scripts/mcp-release-menu.mjs "$dir" --check "$reference"
  cp "$reference" "$dest/$filename"
done
(cd "$dest" && shasum -a 256 ./*.json > SHA256SUMS)
