#!/usr/bin/env bash
# sync_tree.sh — copy the five hub files (and the apex home page) from this checkout into the kit and write expect.txt:
# "path  sha256 before (3.26.6)  sha256 after". Run in the monorepo, before copying the kit to a host.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; R="$D/../.."; BASE="${BASE:-c20e76254}"
: > "$D/expect.txt"
one() { # repo path, path inside the image, tree
  mkdir -p "$(dirname "$D/$3/$2")"; cp "$R/$1" "$D/$3/$2"; chmod 644 "$D/$3/$2"
  old=absent
  if git -C "$R" cat-file -e "$BASE:$1" 2>/dev/null; then old="$(git -C "$R" show "$BASE:$1" | shasum -a 256 | cut -c1-64)"; fi
  echo "$3 $2 $old $(shasum -a 256 "$R/$1" | cut -c1-64)" >> "$D/expect.txt"
}
for f in hub_routes/pages.py pipeline_distribution.py theme.py pricing_page.py __init__.py; do
  one "aimarket-hub/aimarket_hub/$f" "app/aimarket_hub/$f" tree
done
one aimarket-hub/terminal-home.html app/terminal-home.html tree-apex
cat "$D/expect.txt"
