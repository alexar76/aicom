#!/usr/bin/env bash
# Install the daily referrer summary on a web host and let the collector's host read it.
#
#   REFERRERS_OWN_CLIENTS="<address prefixes of our servers, space separated>" \
#   REFERRERS_READER="<address of the collector's host>" \
#   multica/signals-watch/install_referrers.sh <site name> <nginx site file on the host> <ssh arguments…>
#
#   … install_referrers.sh histor.modelmarket.dev /etc/nginx/sites-enabled/histor.modelmarket.dev -J factory-vps <host>
#
# It copies referrers.py and the units, writes /etc/aicom-referrers.env (addresses stay on the host), writes the nginx
# snippet, adds the optional include to the site's TLS server block if it is not there (nginx_include.py),
# checks `nginx -t` (and puts the site file back if the check fails), reloads nginx, starts the timer and runs once.
# Nothing is deleted. Undo: systemctl disable --now aicom-referrers.timer; rm the snippet; nginx -t && systemctl reload nginx.
set -euo pipefail
site="$1"; site_file="$2"; shift 2
here="$(cd "$(dirname "$0")" && pwd)"
: "${REFERRERS_OWN_CLIENTS:?address prefixes of our servers}" "${REFERRERS_READER:?address of the collector host}"
stamp="$(ssh "$@" 'date -u +%Y%m%d-%H%M%S')"

COPYFILE_DISABLE=1 tar --no-xattrs -C "$here" -cf - referrers.py nginx_include.py aicom-referrers.service aicom-referrers.timer | ssh "$@" '
  set -e; install -d -m 755 /opt/aicom-referrers /var/www/aicom-referrers
  tar -C /opt/aicom-referrers -xf - && chown -R root:root /opt/aicom-referrers
  install -m 644 /opt/aicom-referrers/aicom-referrers.service /opt/aicom-referrers/aicom-referrers.timer /etc/systemd/system/'

ssh "$@" "set -e
umask 077
printf 'REFERRERS_SITE=%s\nREFERRERS_OWN_CLIENTS=\"%s\"\n' '$site' '$REFERRERS_OWN_CLIENTS' > /etc/aicom-referrers.env
umask 022
cat > /etc/nginx/snippets/aicom-referrers.conf <<SNIPPET
# Host-local; see multica/signals-watch/aicom-referrers.nginx.example in the aicom repository.
location = /.aicom/referrers.json {
    allow $REFERRERS_READER;
    deny all;
    default_type application/json;
    add_header X-Robots-Tag \"noindex\" always;
    add_header Cache-Control \"no-store\" always;
    alias /var/www/aicom-referrers/referrers.json;
}
SNIPPET
file=\$(readlink -f '$site_file')
if ! grep -q 'snippets/aicom-referrers' \"\$file\"; then
  mkdir -p /root/nginx-backups
  cp -p \"\$file\" /root/nginx-backups/\$(basename \"\$file\").$stamp-before-referrers
  python3 -I /opt/aicom-referrers/nginx_include.py \"\$file\" '$site'
  if ! nginx -t 2>/tmp/aicom-referrers-nginx-t; then
    cp -p /root/nginx-backups/\$(basename \"\$file\").$stamp-before-referrers \"\$file\"; cat /tmp/aicom-referrers-nginx-t >&2
    echo 'nginx -t failed; site file put back' >&2; exit 1
  fi
fi
nginx -t && systemctl reload nginx
systemctl daemon-reload && systemctl enable --now aicom-referrers.timer >/dev/null
systemctl start aicom-referrers.service
journalctl -u aicom-referrers.service -n 3 --no-pager -o cat
systemctl list-timers aicom-referrers.timer --no-pager | sed -n 2p"
