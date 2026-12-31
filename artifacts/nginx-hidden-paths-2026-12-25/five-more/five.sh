#!/usr/bin/env bash
# The hidden-paths rule on the five sites the first roll left out.   ./five.sh <competing-lab|attested|indep> <snap|apply|rollback>
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; SN=/etc/nginx/snippets; AV=/etc/nginx/sites-available
sum() { sha256sum "$1" | cut -d' ' -f1; }
shared=no
case "${1:-}" in
  competing-lab) edits="pantheon.modelmarket.dev:pantheon.modelmarket.dev"; sites="pantheon.modelmarket.dev use.modelmarket.dev hub.modelmarket.dev" ;;
  attested) edits="attestedmemory.net:monitor.attestedmemory.net"; shared=yes
    sites="iot.modelmarket.dev monitor.attestedmemory.net attestedmemory.net hub.attestedmemory.net memory.attestedmemory.net" ;;
  indep) edits="monitor.independentai.network:monitor.independentai.network relay.independentai.network:relay.independentai.network"
    sites="monitor.independentai.network relay.independentai.network hub.independentai.network" ;;
  *) echo "which host?"; exit 2 ;;
esac
if docker ps --format '{{.Names}}' 2>/dev/null | grep -q '^nginx-pq$'; then t() { docker exec nginx-pq nginx -t; }; else t() { /usr/local/sbin/nginx-pq -t; }; fi
B="$D/before"
restore() {
  for e in $edits; do cp -p "$B/${e%%:*}" "$AV/${e%%:*}"; done
  if [ "$shared" = yes ]; then cp -p "$B/seo-crawl-defaults.conf" "$SN/seo-crawl-defaults.conf"; fi
  if [ -e "$B/hidden-was-absent" ]; then rm -f "$SN/hidden-paths.conf"; fi
}
case "${2:-}" in
snap)
  for s in $sites; do for p in / /no-such-page-xyz /robots.txt /sitemap.xml /health /healthz /api/health /.well-known/ai-market.json \
      /.well-known/no-such-file /.aicom/backup-status.json /.env.local /.git/HEAD /app/.env /.pypirc; do
    printf '%s %s %s\n' "$s" "$p" "$(curl -sk -o /dev/null -m 8 -w '%{http_code} %{size_download}' --resolve "$s:443:127.0.0.1" "https://$s$p")"
  done; done ;;
apply)
  test ! -e "$B" || { echo "already applied once: $B exists"; exit 1; }
  test "$(sum "$D/hidden-paths.conf")" = 5791a12a6d4d8789fe12a6716ce1b10db52aba6f5a5fc74c7c1f463a0dddad3e
  t >/dev/null 2>&1 || { echo "the configuration does not pass before the change; nothing done"; exit 1; }
  if [ "$shared" = yes ]; then test "$(sum "$SN/seo-crawl-defaults.conf")" = d0dafbf145dd42c8534df309aa5adb8f94813c7232e4096a0906f65f4d78604f; fi
  mkdir -p "$B" "$SN"
  for e in $edits; do cp -p "$AV/${e%%:*}" "$B/"; done
  if [ "$shared" = yes ]; then cp -p "$SN/seo-crawl-defaults.conf" "$B/"; fi
  if [ ! -e "$SN/hidden-paths.conf" ]; then touch "$B/hidden-was-absent"; install -m 0644 "$D/hidden-paths.conf" "$SN/hidden-paths.conf"; fi
  test "$(sum "$SN/hidden-paths.conf")" = "$(sum "$D/hidden-paths.conf")" || { restore; echo "FAILED: another hidden-paths.conf is on the host"; exit 1; }
  if [ "$shared" = yes ]; then install -m 0644 "$D/seo-crawl-defaults.conf" "$SN/seo-crawl-defaults.conf"; fi
  for e in $edits; do python3 -B "$D/patch_block.py" "$AV/${e%%:*}" "${e##*:}" || { restore; echo "FAILED: not patched; restored"; exit 1; }; done
  if t > "$D/test.out" 2>&1; then systemctl reload nginx; echo "OK apply: reloaded at $(date -u +%H:%M:%S) UTC"
  else cat "$D/test.out"; restore; echo "FAILED: test did not pass; restored, not reloaded"; exit 1; fi ;;
rollback) restore; t >/dev/null 2>&1; systemctl reload nginx; echo "OK rollback at $(date -u +%H:%M:%S) UTC" ;;
*) echo "snap, apply or rollback"; exit 2 ;;
esac
