#!/usr/bin/env bash
# sync_tree.sh — copy every package file that differs between hub 3.26.7 (BASE) and this checkout into tree/ and write
# expect.txt: "path  sha256 allowed before (comma list)  sha256 after". Five hubs run an older mcp_gateway.py and server
# card than 3.26.7's sources (OLD_GATEWAY); both are allowed before, main's files come after.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; R="$(cd "$D/../.." && pwd)"; BASE="${BASE:-9d492b363}"
OLD_GATEWAY=29a9c8b8; OLD_CARD=b5fd641f   # first eight characters, read from the five hubs on 25 December
rm -rf "$D/tree"; : > "$D/expect.txt"
[ -z "$(git -C "$R" diff --diff-filter=DR --name-only "$BASE" HEAD -- aimarket-hub/aimarket_hub)" ] || { echo "a file was removed or renamed"; exit 1; }
git -C "$R" diff --name-only "$BASE" HEAD -- aimarket-hub/aimarket_hub | while read -r f; do
  p="app/${f#aimarket-hub/}"; mkdir -p "$D/tree/$(dirname "$p")"
  git -C "$R" show "HEAD:$f" > "$D/tree/$p"; chmod 644 "$D/tree/$p"
  old=absent; ! git -C "$R" cat-file -e "$BASE:$f" 2>/dev/null || old="$(git -C "$R" show "$BASE:$f" | shasum -a 256 | cut -c1-64)"
  case "$p" in */mcp_gateway.py) old="$old,$OLD_GATEWAY";; */server-card.json) old="$old,$OLD_CARD";; esac
  echo "$p $old $(shasum -a 256 "$D/tree/$p" | cut -c1-64)" >> "$D/expect.txt"
done
wc -l < "$D/expect.txt"
