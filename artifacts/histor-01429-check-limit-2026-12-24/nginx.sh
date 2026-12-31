#!/usr/bin/env bash
# The live site file carries the log switch and other sessions' pages that main's copy lacks, so only our lines change.
#   ./nginx.sh check | apply | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; f=/etc/nginx/sites-available/histor.modelmarket.dev
test_conf() { docker exec nginx-pq nginx -t 2>&1 | tail -2; docker exec nginx-pq nginx -t -q; }
case "${1:-}" in
check|apply)
  python3 -I - "$f" "$D/nginx.new" <<'E'
import sys
s = open(sys.argv[1], encoding="utf-8").read()
def sub(a, b, n):
    global s
    assert s.count(a) == n, (a, s.count(a))
    s = s.replace(a, b)
sub(" (limit_req_status is set once elsewhere on this host.)", "", 1)
sub("limit_req zone=histor_check burst=10 nodelay;", "limit_req zone=histor_check burst=30 nodelay;\n        error_page 429 = @histor_check_busy;", 2)
assert "limit_req_status" not in s
sub("    location = /api/v1/check {\n", open(sys.argv[2].replace("nginx.new", "busy.conf"), encoding="utf-8").read() + "\n    location = /api/v1/check {\n", 1)
open(sys.argv[2], "w", encoding="utf-8").write(s)
E
  diff "$f" "$D/nginx.new" || true
  [ "$1" = check ] && exit 0
  cp -p "$f" "$D/nginx.before"
  cat "$D/nginx.new" > "$f"
  if ! test_conf; then cat "$D/nginx.before" > "$f"; echo "nginx -t failed, file restored"; exit 1; fi
  systemctl reload nginx; echo "applied" ;;
rollback) cat "$D/nginx.before" > "$f"; test_conf; systemctl reload nginx; echo "rolled back" ;;
*) echo "usage: nginx.sh check|apply|rollback"; exit 2 ;;
esac
