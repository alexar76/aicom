#!/usr/bin/env bash
# The baseline client published beside the daily file: the copy of clients/python/histor_baseline.py of 0.14.30.
#   ./client.sh apply | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; live=/var/lib/histor-datasets/baseline/histor_baseline.py
old=ab67a6781d5a141abdf034020c7cb3052705f50499a6da6bc5435f1bb639d00f
new=fa49120475afa6d19115e6278cfccb6182373b4de8b95cc9230092f309f78a7d
sum() { sha256sum "$1" | cut -d' ' -f1; }
case "${1:-}" in
apply)
  test "$(sum "$live")" = "$old" || { echo "the served client is not the one expected"; exit 1; }
  test "$(sum "$D/payload/client/histor_baseline.py")" = "$new"
  python3 -B -c "import ast,sys; ast.parse(open(sys.argv[1]).read())" "$D/payload/client/histor_baseline.py"
  cp -p "$live" "$D/histor_baseline.py.before"
  install -m 0644 "$D/payload/client/histor_baseline.py" "$live"
  echo "OK apply: $(sum "$live")" ;;
rollback)
  install -m 0644 "$D/histor_baseline.py.before" "$live"; echo "OK rollback: $(sum "$live")" ;;
*) echo "usage: client.sh apply|rollback"; exit 2 ;;
esac
