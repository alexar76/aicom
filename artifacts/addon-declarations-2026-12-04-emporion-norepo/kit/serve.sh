#!/usr/bin/env bash
# Serve the signed declarations at https://modelmarket.dev/.well-known/addon-declaration/ (apex host).
#   bash serve.sh install    copy files, add one nginx location (backup first), nginx -t, reload, check
#   bash serve.sh rollback   restore the nginx backup, reload; the files stay (nothing points at them)
# Run from the repository root on the laptop.
set -euo pipefail
HOST=${HOST:-factory-vps}
OUT="$(cd "$(dirname "$0")/.." && pwd)/out/www/addon-declaration"
CONF=/etc/nginx/sites-available/modelmarket.dev
BACKUP=/root/addon-declarations-20261204-emporion-norepo/modelmarket.dev.before-20261204
DOCROOT=/var/www/addon-declaration

case "${1:-}" in
install)
  ssh -o BatchMode=yes "$HOST" "mkdir -p /root/addon-declarations-20261204-emporion-norepo $DOCROOT && [ -f $BACKUP ] || cp -p $CONF $BACKUP"
  COPYFILE_DISABLE=1 tar --no-xattrs -C "$OUT" -cf - . | ssh -o BatchMode=yes "$HOST" "tar -C $DOCROOT -xf - && chown -R root:root $DOCROOT && find $DOCROOT -type d -exec chmod 755 {} + && find $DOCROOT -type f -exec chmod 644 {} +"
  ssh -o BatchMode=yes "$HOST" "set -e
    if ! grep -q 'location \^~ /.well-known/addon-declaration/' $CONF; then
      python3 - $CONF <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
anchor = '    location /.well-known/ {\n'
assert s.count(anchor) == 1, 'anchor not found exactly once'
block = (
    '    # Signed addon-declaration statements for the dev.modelmarket/* registry entries\n'
    '    # (format: https://github.com/bcrypto0/addon-declaration). Static, from $DOCROOT.\n'
    '    location ^~ /.well-known/addon-declaration/ {\n'
    '        alias $DOCROOT/;\n'
    '        default_type application/json;\n'
    '        add_header Access-Control-Allow-Origin \"*\" always;\n'
    '        add_header Cache-Control \"public, max-age=300\" always;\n'
    '    }\n\n'
)
open(p, 'w').write(s.replace(anchor, block + anchor))
PY
    fi
    nginx -t && systemctl reload nginx"
  ;;
rollback)
  ssh -o BatchMode=yes "$HOST" "cp -p $BACKUP $CONF && nginx -t && systemctl reload nginx"
  ;;
*) echo "usage: serve.sh install|rollback"; exit 2 ;;
esac
