#!/usr/bin/env bash
# Install the daily portal funnel summary on the modelmarket.dev host, next to the referrer summary.
#
#   multica/signals-watch/install_funnel.sh <ssh arguments…>      e.g.  … install_funnel.sh factory-vps
#
# Needs install_referrers.sh to have run on that host: the summary goes into the same folder and nginx serves it to
# the same single reader. It copies services/guides/funnel.py and the two aicom-funnel units, adds
# `location = /.aicom/funnel.json` to the host-local snippet with the reader's address already written there (the
# address never enters the repository), checks `nginx -t` (and puts the snippet back if the check fails), reloads
# nginx, starts the timer and runs once. Nothing is deleted.
# Undo: systemctl disable --now aicom-funnel.timer; put back /root/nginx-backups/aicom-referrers.conf.*-before-funnel;
#       nginx -t && systemctl reload nginx.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
stamp="$(ssh "$@" 'date -u +%Y%m%d-%H%M%S')"

COPYFILE_DISABLE=1 tar --no-xattrs -C "$here" -cf - aicom-funnel.service aicom-funnel.timer -C "$here/../../services/guides" funnel.py | ssh "$@" '
  set -e; test -d /opt/aicom-referrers -a -d /var/www/aicom-referrers
  tar -C /opt/aicom-referrers -xf - && chown root:root /opt/aicom-referrers/funnel.py /opt/aicom-referrers/aicom-funnel.*
  install -m 644 /opt/aicom-referrers/aicom-funnel.service /opt/aicom-referrers/aicom-funnel.timer /etc/systemd/system/'

ssh "$@" "set -e
snippet=/etc/nginx/snippets/aicom-referrers.conf
if ! grep -q 'funnel.json' \"\$snippet\"; then
  reader=\$(grep -m1 -E '^[[:space:]]*allow [0-9a-fA-F.:/]+;' \"\$snippet\")
  test -n \"\$reader\"
  mkdir -p /root/nginx-backups
  cp -p \"\$snippet\" /root/nginx-backups/aicom-referrers.conf.$stamp-before-funnel
  cat >> \"\$snippet\" <<SNIPPET
location = /.aicom/funnel.json {
\$reader
    deny all;
    default_type application/json;
    add_header X-Robots-Tag \"noindex\" always;
    add_header Cache-Control \"no-store\" always;
    alias /var/www/aicom-referrers/funnel.json;
}
SNIPPET
  if ! nginx -t 2>/tmp/aicom-funnel-nginx-t; then
    cp -p /root/nginx-backups/aicom-referrers.conf.$stamp-before-funnel \"\$snippet\"; cat /tmp/aicom-funnel-nginx-t >&2
    echo 'nginx -t failed; snippet put back' >&2; exit 1
  fi
fi
nginx -t && systemctl reload nginx
systemctl daemon-reload && systemctl enable --now aicom-funnel.timer >/dev/null
systemctl start aicom-funnel.service
journalctl -u aicom-funnel.service -n 3 --no-pager -o cat
systemctl list-timers aicom-funnel.timer --no-pager | sed -n 2p"
