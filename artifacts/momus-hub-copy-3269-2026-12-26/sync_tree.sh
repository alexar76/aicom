#!/usr/bin/env bash
# sync_tree.sh OUT — every package file that differs between the running copy (BASE, hub 3.22.6) and NEW into OUT/tree, and
# OUT/expect.txt: "path  sha256 before  sha256 after" (absent = new file). The tree is not kept in git: both commits are.
set -euo pipefail
OUT="$1"; R="$(git rev-parse --show-toplevel)"; BASE=f80d7ee4a7b23448b4016ae50ea8b6b6db17abf8; NEW="${NEW:-b236baa229c49aec1b62b1aa31473bb9e1e5a1ff}"
[ -z "$(git -C "$R" diff --no-renames --diff-filter=D --name-only $BASE "$NEW" -- aimarket-hub/aimarket_hub)" ] || { echo "a file was removed"; exit 1; }
mkdir "$OUT/tree"; : > "$OUT/expect.txt"
git -C "$R" diff --no-renames --name-only $BASE "$NEW" -- aimarket-hub/aimarket_hub | while read -r f; do
  p="app/${f#aimarket-hub/}"; mkdir -p "$OUT/tree/$(dirname "$p")"
  git -C "$R" show "$NEW:$f" > "$OUT/tree/$p"; chmod 644 "$OUT/tree/$p"
  old=absent; ! git -C "$R" cat-file -e "$BASE:$f" 2>/dev/null || old="$(git -C "$R" show "$BASE:$f" | shasum -a 256 | cut -c1-64)"
  echo "$p $old $(shasum -a 256 "$OUT/tree/$p" | cut -c1-64)" >> "$OUT/expect.txt"
done
wc -l < "$OUT/expect.txt"
