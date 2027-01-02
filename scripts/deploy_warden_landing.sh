#!/usr/bin/env bash
# Deploy the WARDEN landing to its nginx web root.
#
#   ./scripts/deploy_warden_landing.sh --remote root@warden-host [--install-nginx] [--issue-cert]
#
# Two self-contained documents: the landing and /pin/, the page that checks a pasted MCP
# config (built from warden/web by scripts/build-pin-page.mjs). Five languages inlined, no
# external assets, so there is nothing to stage in order: each file is replaced atomically. The package's own suite is what validates it — landing.test.ts
# checks the quoted ruleset, survey figures and test count against the code and the
# docs they describe — so this script runs that first and refuses to publish numbers
# nobody verified.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE="$ROOT/warden/docs/landing/index.html"
NGINX_SOURCE="$ROOT/deploy/nginx/warden.modelmarket.dev.conf"
REMOTE=""
IDENTITY=""
INSTALL_NGINX=0
ISSUE_CERT=0
HOST="warden.modelmarket.dev"
REMOTE_ROOT="/var/www/$HOST"

usage() { sed -n '2,12p' "$0"; }

while [[ $# -gt 0 ]]; do
  case "$1" in
    --remote) REMOTE="${2:-}"; shift 2 ;;
    --identity) IDENTITY="${2:-}"; shift 2 ;;
    --install-nginx) INSTALL_NGINX=1; shift ;;
    --issue-cert) ISSUE_CERT=1; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; usage; exit 2 ;;
  esac
done

[[ "$REMOTE" =~ ^[A-Za-z0-9._-]+@[A-Za-z0-9._-]+$ ]] \
  || { echo "--remote must be an explicit USER@HOST" >&2; exit 2; }
[[ -f "$SOURCE" ]] || { echo "missing landing: $SOURCE" >&2; exit 1; }
[[ -f "$NGINX_SOURCE" ]] || { echo "missing nginx config: $NGINX_SOURCE" >&2; exit 1; }

# The front page tells people to run `npx @aimarket/warden@VERSION`. Until npm serves that version the command fails for
# everybody who copies it, so only /pin/ goes out (it hides its own command until npm has the version).
VERSION="$(node -p "require('$ROOT/warden/package.json').version")"
FRONT=1
if ! curl -fsS -o /dev/null "https://registry.npmjs.org/@aimarket/warden/$VERSION"; then
  FRONT=0
  echo "npm does not serve @aimarket/warden@$VERSION yet: uploading /pin/ only, the front page stays as it is"
# The page also names the rule set. Rules changed after a release, before the next version number, are not what npm installs.
elif ! (cd "$ROOT/warden" && npm run -s build >/dev/null && npm run -s check:ruleset); then
  FRONT=0
  echo "the rule set in this tree is not the one npm serves as $VERSION: uploading /pin/ only, the front page stays as it is"
fi

echo "== verify the page against the code it describes =="
(cd "$ROOT/warden" && npx vitest run test/landing.test.ts test/pin-page.test.ts)

ssh_args=(-o BatchMode=yes -o ConnectTimeout=10)
rsync_rsh="ssh -o BatchMode=yes -o ConnectTimeout=10"
if [[ -n "$IDENTITY" ]]; then
  ssh_args+=(-i "$IDENTITY" -o IdentitiesOnly=yes)
  rsync_rsh+=" -i $IDENTITY -o IdentitiesOnly=yes"
fi
remote_exec() { ssh "${ssh_args[@]}" "$REMOTE" "$@"; }

remote_exec "set -eu
mkdir -p '$REMOTE_ROOT'
test ! -L '$REMOTE_ROOT'"

if [[ "$ISSUE_CERT" -eq 1 ]]; then
  # The 80-only server block has to exist before certbot can answer the challenge,
  # so a first-time issue installs an HTTP-only site, gets the cert, then installs
  # the real config. Without that order nginx -t fails on a missing certificate and
  # the deploy looks broken when it is only unsequenced.
  remote_exec "set -eu
  mkdir -p /var/www/certbot
  if [ ! -d /etc/letsencrypt/live/$HOST ]; then
    cat > /etc/nginx/sites-available/$HOST <<'BOOTSTRAP'
server {
    listen 80;
    listen [::]:80;
    server_name $HOST;
    root $REMOTE_ROOT;
    location /.well-known/acme-challenge/ { root /var/www/certbot; }
    location / { try_files \\\$uri \\\$uri/ /index.html; }
}
BOOTSTRAP
    ln -sf /etc/nginx/sites-available/$HOST /etc/nginx/sites-enabled/$HOST
    nginx -t && systemctl reload nginx
    certbot certonly --webroot -w /var/www/certbot -d $HOST --non-interactive --agree-tos --register-unsafely-without-email
  else
    echo 'certificate already present'
  fi"
fi

FRONT_FILE="$SOURCE"
if [[ "$FRONT" -eq 1 ]]; then
  MENU="$ROOT/okx-a2mcp/src/mcp/menus/warden-$VERSION.json"
  node "$ROOT/scripts/mcp-release-menu.mjs" "$ROOT/warden" --check "$MENU"
  curl -fsS "https://modelmarket.dev/tools/mcp/menus/warden-$VERSION.json" |
    python3 -c 'import json,sys; sys.exit(json.load(sys.stdin) != json.load(open(sys.argv[1])))' "$MENU"
  FRONT_FILE="$(mktemp)"
  trap 'rm -f "$FRONT_FILE"' EXIT
  python3 "$ROOT/scripts/render_warden_menu.py" "$SOURCE" "$MENU" "$FRONT_FILE"
  chmod 644 "$FRONT_FILE"
  rsync -az -e "$rsync_rsh" "$FRONT_FILE" "$REMOTE:$REMOTE_ROOT/index.html"
fi
# The social card and the crawler files sit beside the page; without them nginx answered
# /robots.txt and /sitemap.xml with the page itself (200 text/html).
for extra in og.png robots.txt sitemap.xml; do
  rsync -az -e "$rsync_rsh" "$(dirname "$SOURCE")/$extra" "$REMOTE:$REMOTE_ROOT/$extra"
done
remote_exec "mkdir -p '$REMOTE_ROOT/pin'"
rsync -az -e "$rsync_rsh" "$(dirname "$SOURCE")/pin/index.html" "$REMOTE:$REMOTE_ROOT/pin/index.html"

if [[ "$INSTALL_NGINX" -eq 1 ]]; then
  scp "${ssh_args[@]}" "$NGINX_SOURCE" "$REMOTE:/tmp/$HOST.conf.next"
  scp "${ssh_args[@]}" "$ROOT/deploy/nginx/warden-security-headers.conf" "$REMOTE:/tmp/warden-security-headers.conf.next"
  scp "${ssh_args[@]}" "$ROOT/deploy/nginx/warden-pin-headers.conf" "$REMOTE:/tmp/warden-pin-headers.conf.next"
  remote_exec "set -eu
  mkdir -p /etc/nginx/snippets
  install -m 0644 /tmp/warden-security-headers.conf.next /etc/nginx/snippets/warden-security-headers.conf
  install -m 0644 /tmp/warden-pin-headers.conf.next /etc/nginx/snippets/warden-pin-headers.conf"
  remote_exec "set -eu
  target=/etc/nginx/sites-available/$HOST
  if [ -f \"\$target\" ] && [ ! -L \"\$target\" ]; then
    cp -p \"\$target\" \"\${target}.bak.\$(date +%Y%m%d%H%M%S)\"
  fi
  install -m 0644 /tmp/$HOST.conf.next \"\$target\"
  ln -sf \"\$target\" /etc/nginx/sites-enabled/$HOST
  if nginx -t; then
    systemctl reload nginx
    echo 'nginx reloaded'
  else
    nginx -t
    echo 'nginx config rejected' >&2
    exit 1
  fi"
fi

local_sum="$(shasum -a 256 "$FRONT_FILE" | awk '{print $1}')"
remote_sum="$(remote_exec "sha256sum '$REMOTE_ROOT/index.html'" | awk '{print $1}')"
[[ "$FRONT" -eq 0 || "$local_sum" == "$remote_sum" ]] || { echo "checksum mismatch after upload" >&2; exit 1; }

curl -fsS "https://$HOST/" >/dev/null
# A header written in a config is not a header a browser received.
headers="$(curl -fsSI "https://$HOST/")"
for required in "content-security-policy" "x-content-type-options"; do
  printf '%s' "$headers" | grep -iq "$required" \
    || { echo "missing response header: $required" >&2; exit 1; }
done
# /pin/ is useless under the site-wide policy: its requests to npm and PyPI would be blocked.
curl -fsS "https://$HOST/pin/" | cmp -s - "$(dirname "$SOURCE")/pin/index.html" || { echo "/pin/ is not the page that was uploaded" >&2; exit 1; }
curl -fsSI "https://$HOST/pin/" | grep -i "^content-security-policy" | grep -q "registry.npmjs.org" \
  || { echo "/pin/ is served without its own policy: run with --install-nginx" >&2; exit 1; }
echo "WARDEN landing deployed: https://$HOST/$([[ "$FRONT" -eq 1 ]] || echo "pin/ only")  (CSP + nosniff verified on the wire)"
