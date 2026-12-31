#!/bin/bash
# Sandbox observer of main ec0a3de85: every run also reports the SDK and schema libraries the install resolved.
#   try | install | rollback        (run as root on a sandbox host, from the kit folder)
# Only /usr/local/bin/histor-observe changes. MOMUS pins it by its SHA-256: the pin moves in the same rollout.
set -Eeuo pipefail
kit=$(cd "$(dirname "$0")" && pwd)
live=/usr/local/bin/histor-observe
old=78402ebfb648e262e41e692d9a606684117d113b3e9626c1c1e1c0a0d199340b
new=7c635879f63f7b2492b1a649280632ffa5a471ab18d2b3b50e7ca9a5198e8645
keep=/usr/local/bin/histor-observe.before-libraries-20261230
cand=/usr/local/bin/histor-observe.candidate-libraries-20261230
sum() { sha256sum "$1" | cut -d' ' -f1; }
idle() {  # a run's containers are named histor-<run id>…; the image holders are histor-sandbox-hold-…
  local n; n=$(docker ps --format '{{.Names}}' | grep '^histor-' | grep -vc '^histor-sandbox-hold-' || true)
  [[ $n = 0 ]] || { echo "busy: $n observation containers" >&2; return 75; }; }
case "${1:-}" in
try)
  [[ $(sum "$kit/histor_observe.py") = "$new" && $(sum $live) = "$old" ]]
  python3 -B -c 'import ast, sys; ast.parse(open(sys.argv[1], encoding="utf-8").read())' "$kit/histor_observe.py"
  install -o root -g root -m 0755 "$kit/histor_observe.py" "$cand"
  trap 'rm -f "$cand"' EXIT
  n=0
  for spec in "pypi mcp-server-time" "npm @upstash/context7-mcp"; do
    n=$((n + 1))
    # shellcheck disable=SC2086
    runuser -u histor-sandbox -- "$cand" observe $spec > "$kit/try-$n.json" 2> "$kit/try-$n.err" || true
    python3 -I -c '
import json, sys
d = json.load(open(sys.argv[1], encoding="utf-8"))
tools = d.get("tools")
print(sys.argv[2], "|", d.get("status"), "|", d.get("version"), "|", len(tools) if isinstance(tools, list) else tools, "tools | libraries", d.get("libraries"))
assert d.get("status") == "ok" and isinstance(d.get("libraries"), dict) and d["libraries"], "no libraries reported"' "$kit/try-$n.json" "$spec"
  done
  echo TRY-OK ;;
install)
  idle
  [[ $(sum "$kit/histor_observe.py") = "$new" && $(sum $live) = "$old" ]]
  [[ -e $keep ]] || cp -p $live $keep
  [[ $(sum $keep) = "$old" ]]
  install -o root -g root -m 0755 "$kit/histor_observe.py" $live
  systemctl restart histor-sandbox; sleep 3
  [[ $(systemctl is-active histor-sandbox) = active && $(sum $live) = "$new" ]]
  echo "INSTALLED $old -> $new at $(date -u +%H:%M:%SZ)" ;;
rollback)
  idle
  [[ $(sum $keep) = "$old" ]]
  install -o root -g root -m 0755 $keep $live
  systemctl restart histor-sandbox; sleep 3
  [[ $(systemctl is-active histor-sandbox) = active && $(sum $live) = "$old" ]]
  echo "ROLLED-BACK to $old" ;;
*) exit 2 ;;
esac
