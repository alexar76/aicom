#!/usr/bin/env bash
# registry.modelmarket.dev: our own minimal hub (aimarket-protocol/minimal-hub) on factory-vps.
#
#   deploy/registry-modelmarket/deploy.sh [rev]        # from the monorepo root; rev defaults to HEAD
#
# The builder comes from a COMMIT (git archive), never the working tree. Config, units and nginx
# come from this folder. Idempotent: re-running deploys a new release, keeps the key, and keeps the
# certificate. The signing key is created on the host and never leaves it. Rollback: README.md.
set -euo pipefail
HOST=${HOST:-factory-vps}
ROOT=$(git rev-parse --show-toplevel)
SHA=$(git -C "$ROOT" rev-parse --short=9 "${1:-HEAD}")
HERE="$ROOT/deploy/registry-modelmarket"
UNITS="$ROOT/aimarket-protocol/minimal-hub/deploy"
REL=/opt/minimal-hub/releases/$SHA
SITE=/etc/nginx/sites-available/registry.modelmarket.dev
CERT=/etc/letsencrypt/live/registry.modelmarket.dev/fullchain.pem

echo "== release $SHA -> $HOST:$REL"
git -C "$ROOT" archive "$SHA" aimarket-protocol/minimal-hub aimarket-protocol/conformance \
  | ssh "$HOST" "set -e; mkdir -p '$REL'; tar -x -C '$REL'"

echo "== user, folders, config, units"
ssh "$HOST" 'set -e
id minimal-hub >/dev/null 2>&1 || useradd --system --home-dir /nonexistent --shell /usr/sbin/nologin minimal-hub
install -d -o minimal-hub -g minimal-hub -m 0750 /etc/minimal-hub
install -d -o minimal-hub -g minimal-hub -m 0755 /var/www/registry
install -d -m 0755 /opt/minimal-hub'
scp -q "$HERE/hub.json" "$HOST:/etc/minimal-hub/hub.json.new"
scp -q "$UNITS/minimal-hub-build.service" "$UNITS/minimal-hub-build.timer" "$HOST:/etc/systemd/system/"
ssh "$HOST" "set -e
chown root:minimal-hub /etc/minimal-hub/hub.json.new && chmod 0640 /etc/minimal-hub/hub.json.new
mv /etc/minimal-hub/hub.json.new /etc/minimal-hub/hub.json
[ -e /etc/minimal-hub/hub.key ] || runuser -u minimal-hub -- python3 '$REL/aimarket-protocol/minimal-hub/minimal_hub.py' keygen --key /etc/minimal-hub/hub.key
echo \"previous release: \$(readlink /opt/minimal-hub/current || echo none)\"
ln -sfn '$REL' /opt/minimal-hub/current.new && mv -T /opt/minimal-hub/current.new /opt/minimal-hub/current
systemctl daemon-reload
systemctl start minimal-hub-build.service
journalctl -u minimal-hub-build.service -n 40 --no-pager -o cat | grep -v '^wrote /var/www' || true"

echo "== nginx + certificate"
if ! ssh "$HOST" "test -e $CERT"; then
  # Bootstrap: the port-80 block alone, so certbot's webroot challenge can be answered.
  awk '/^server \{/{n++} n==1' "$HERE/nginx.conf" | ssh "$HOST" "set -e
    [ -e $SITE ] && cp -a $SITE $SITE.bak-\$(date -u +%Y%m%d%H%M%S) || true
    cat > $SITE; ln -sfn $SITE /etc/nginx/sites-enabled/registry.modelmarket.dev
    nginx -t && systemctl reload nginx
    certbot certonly --webroot -w /var/www/letsencrypt -d registry.modelmarket.dev -n --keep-until-expiring"
fi
ssh "$HOST" "set -e; [ -e $SITE ] && cp -a $SITE $SITE.bak-\$(date -u +%Y%m%d%H%M%S) || true; cat > $SITE.new" < "$HERE/nginx.conf"
ssh "$HOST" "set -e; mv $SITE.new $SITE; ln -sfn $SITE /etc/nginx/sites-enabled/registry.modelmarket.dev
nginx -t && systemctl reload nginx"

echo "== timer"
ssh "$HOST" "systemctl enable --now minimal-hub-build.timer && systemctl list-timers minimal-hub-build.timer --no-pager | head -3"
echo "== done: https://registry.modelmarket.dev/  (check: python3 aimarket-protocol/conformance/run.py --hub https://registry.modelmarket.dev)"
