#!/usr/bin/env bash
# The page and the Python client beside the daily file, from this kit's payload/page.
#   ./page.sh apply | rollback      (apply keeps the served copies in before/)
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; out=/var/lib/histor-datasets/baseline
case "${1:-}" in
apply) test ! -e "$D/before"; mkdir "$D/before"; cp -p "$out/index.html" "$out/histor_baseline.py" "$D/before/"
  install -m 0644 "$D/payload/page/index.html" "$D/payload/page/histor_baseline.py" "$out/" ;;
rollback) install -m 0644 "$D/before/index.html" "$D/before/histor_baseline.py" "$out/" ;;
*) echo "usage: page.sh apply|rollback"; exit 2 ;;
esac
sha256sum "$out/index.html" "$out/histor_baseline.py"
