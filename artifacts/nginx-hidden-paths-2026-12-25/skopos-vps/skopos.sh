#!/usr/bin/env bash
# The hidden-paths rule on skopos-vps, whose nginx is the container metis-nginx.   ./skopos.sh snap | apply | rollback
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; F=/opt/metis/deploy/nginx.conf; C=metis-nginx
OLD=$(cat "$D/live.sha"); sum() { sha256sum "$1" | cut -d' ' -f1; }
restore() { cat "$D/nginx.conf.before" > "$F"; }   # in place: the mount follows the inode
case "${1:-}" in
snap)
  ask() { printf '%s %s %s\n' "$1" "$2" "$(curl -sk -o /dev/null -m 8 -w '%{http_code}' --resolve "$1:443:127.0.0.1" "https://$1$2")"; }; export -f ask
  for s in metis.modelmarket.dev skopos.modelmarket.dev desk.modelmarket.dev www.desk.modelmarket.dev tideline.modelmarket.dev solrecord.modelmarket.dev \
           seamark.modelmarket.dev plinth.modelmarket.dev smokeproof.modelmarket.dev emberlinedesk.com www.emberlinedesk.com demo.openazimuth.com openazimuth.com; do
    for p in / /no-such-page-xyz /robots.txt /sitemap.xml /health /healthz /app/ /sample /status /.well-known/ai-market.json /.well-known/no-such-file \
             /.aicom/backup-status.json /.env.local /.git/HEAD /app/.env /.pypirc; do echo "$s $p"; done
  done | xargs -P 6 -L 1 bash -c 'ask "$0" "$1"' | sort ;;
apply)
  test "$(sum "$F")" = "$OLD" || { echo "the live file is not the expected one"; exit 1; }
  docker exec $C nginx -t >/dev/null 2>&1 || { echo "does not pass before the change; nothing done"; exit 1; }
  cp -p "$F" "$D/nginx.conf.before"; inode=$(stat -c %i "$F")
  python3 -B "$D/inline_rule.py" "$F"
  test "$(stat -c %i "$F")" = "$inode" && test "$(docker exec $C sha256sum /etc/nginx/conf.d/default.conf | cut -d' ' -f1)" = "$(sum "$F")" || { restore; echo "FAILED: the container does not see the file"; exit 1; }
  if docker exec $C nginx -t > "$D/test.out" 2>&1; then docker exec $C nginx -s reload 2>/dev/null; echo "OK apply: reloaded at $(date -u +%H:%M:%S) UTC"
  else cat "$D/test.out"; restore; echo "FAILED: test did not pass; restored, not reloaded"; exit 1; fi ;;
rollback) restore; docker exec $C nginx -t >/dev/null 2>&1; docker exec $C nginx -s reload 2>/dev/null; echo "OK rollback at $(date -u +%H:%M:%S) UTC" ;;
*) echo "snap, apply or rollback"; exit 2 ;;
esac
