#!/usr/bin/env bash
# Sign the prepared signing inputs on the apex host with the dev.modelmarket registry key.
# The private key stays in /opt/mcp-registry/key.pem; only inputs go up and 64-byte signatures come back.
# Run from the repository root on the laptop: bash artifacts/addon-declarations-2026-12-04-sym061/kit/sign.sh
set -euo pipefail
HOST=${HOST:-factory-vps}
WORK="$(cd "$(dirname "$0")/.." && pwd)/work"
# 2026-12-04: run with /root/addon-declarations-20261204c, a name another session's kit used minutes later as well.
REMOTE=/root/addon-declarations-20261204-sym061

ssh -o BatchMode=yes "$HOST" "mkdir -p $REMOTE/in $REMOTE/sig && rm -f $REMOTE/in/* $REMOTE/sig/*"
scp -q "$WORK"/*.input "$HOST:$REMOTE/in/"
ssh -o BatchMode=yes "$HOST" "set -e
  pub=\$(openssl pkey -in /opt/mcp-registry/key.pem -pubout -outform DER | tail -c 32 | base64)
  published=\$(sed -n 's/.*p=\([A-Za-z0-9+\/=]*\).*/\1/p' /var/www/mcp-registry-auth/mcp-registry-auth)
  [ \"\$pub\" = \"\$published\" ] || { echo 'key.pem does not match the published record'; exit 1; }
  for f in $REMOTE/in/*.input; do
    b=\$(basename \"\$f\" .input)
    openssl pkeyutl -sign -rawin -inkey /opt/mcp-registry/key.pem -in \"\$f\" -out $REMOTE/sig/\$b.sig
  done
  ls -l $REMOTE/sig"
scp -q "$HOST:$REMOTE/sig/*.sig" "$WORK/"
ssh -o BatchMode=yes "$HOST" "rm -rf $REMOTE/in $REMOTE/sig"
echo "signatures in $WORK"
