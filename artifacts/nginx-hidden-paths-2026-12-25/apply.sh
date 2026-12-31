#!/usr/bin/env bash
# Hidden paths answer 404 on the single-page sites of this host (deploy/nginx/snippets/hidden-paths.conf).
#   ./apply.sh apply [--factory-site] | rollback
# --factory-site also adds the include to the HTTPS server block of magic-ai-factory.com, whose file on the host
# differs from the template in the repository and is patched in place.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; SN=/etc/nginx/snippets; SITE=/etc/nginx/sites-available/magic-ai-factory.com
OLD=d0dafbf145dd42c8534df309aa5adb8f94813c7232e4096a0906f65f4d78604f
NEW=f070cd151e678b1d9895b699a2d6dc85b275e8191f0c1340882493d75bdb51c2
HID=5791a12a6d4d8789fe12a6716ce1b10db52aba6f5a5fc74c7c1f463a0dddad3e
sum() { sha256sum "$1" | cut -d' ' -f1; }
restore() {
  [ -f "$D/seo-crawl-defaults.conf.before" ] && install -m 0644 "$D/seo-crawl-defaults.conf.before" "$SN/seo-crawl-defaults.conf"
  [ -f "$D/magic-ai-factory.com.before" ] && cp -p "$D/magic-ai-factory.com.before" "$SITE"
  rm -f "$SN/hidden-paths.conf"
}
case "${1:-}" in
apply)
  test "$(sum "$SN/seo-crawl-defaults.conf")" = "$OLD" || { echo "the live shared snippet is not the expected one"; exit 1; }
  test ! -e "$SN/hidden-paths.conf" || { echo "hidden-paths.conf is already there"; exit 1; }
  test "$(sum "$D/hidden-paths.conf")" = "$HID" && test "$(sum "$D/seo-crawl-defaults.conf")" = "$NEW"
  docker exec nginx-pq nginx -t >/dev/null 2>&1 || { echo "the configuration does not pass its test before the change; nothing done"; exit 1; }
  cp -p "$SN/seo-crawl-defaults.conf" "$D/seo-crawl-defaults.conf.before"
  install -m 0644 "$D/hidden-paths.conf" "$SN/hidden-paths.conf"
  install -m 0644 "$D/seo-crawl-defaults.conf" "$SN/seo-crawl-defaults.conf"
  if [ "${2:-}" = "--factory-site" ]; then
    cp -p "$SITE" "$D/magic-ai-factory.com.before"
    python3 -I "$D/patch_site.py" "$SITE" || { restore; echo "FAILED: the site file was not patched; restored"; exit 1; }
  fi
  if docker exec nginx-pq nginx -t > "$D/test.out" 2>&1; then
    systemctl reload nginx; echo "OK apply: test passed, reloaded at $(date -u +%H:%M:%S) UTC"
  else
    cat "$D/test.out"; restore; echo "FAILED: test did not pass; files restored, nginx not reloaded"; exit 1
  fi ;;
rollback)
  restore
  docker exec nginx-pq nginx -t > "$D/test.rollback.out" 2>&1 || { cat "$D/test.rollback.out"; echo "FAILED: test does not pass after restoring"; exit 1; }
  systemctl reload nginx; echo "OK rollback: reloaded at $(date -u +%H:%M:%S) UTC" ;;
*) echo "usage: apply.sh apply [--factory-site] | rollback"; exit 2 ;;
esac
