#!/usr/bin/env bash
# The price generator on the modelmarket.dev host (mm-guide-prices.timer, 02:15 and 14:15 UTC) rewrites the
# country pages from its own copy of the page code in /opt/mm-guide-prices. A release that changes these
# files and does not copy them there is undone on those pages at the next refresh.
#
#   services/guides/install_prices.sh --check <ssh arguments…>     compare the host's copy with this checkout
#   services/guides/install_prices.sh <ssh arguments…>             install this checkout's copy
#
# Run it from a clean checkout of main. Installing keeps the previous files in
# /root/mm-guide-prices-prev-<UTC time>, checks that the new code loads under the service's account and does
# not start a refresh: the timer does, or `systemctl start mm-guide-prices.service` (one request to Atli and
# one to Tutu for each country). Nothing is deleted.
set -euo pipefail
# mm-guide-usdt.timer runs usdt.py from the same folder ten minutes later, for the pay-with-USDT page.
# Every local module prices.py loads while it writes a page; test_search.py keeps this list complete.
MODULES="carrier.py catalogue.py explore.py messages.py pilots.py portal.py prices.py structured.py usdt.py usdt_data.py"
here="$(cd "$(dirname "$0")" && pwd)"
check=0
if [[ "${1:-}" == "--check" ]]; then check=1; shift; fi
[[ $# -gt 0 ]] || { echo "usage: $0 [--check] <ssh arguments…>" >&2; exit 2; }

local_sums="$(cd "$here" && shasum -a 256 $MODULES)"
remote_sums="$(ssh "$@" "cd /opt/mm-guide-prices && sha256sum $MODULES 2>/dev/null || true")"
drift="$(diff <(echo "$local_sums" | awk '{print $2, $1}' | sort) <(echo "$remote_sums" | awk '{print $2, $1}' | sort) | grep '^<' | awk '{print $2}' || true)"
if [[ -z "$drift" ]]; then echo "the host's generator equals this checkout"; exit 0; fi
echo "differs on the host: $(echo $drift)"
[[ $check == 0 ]] || exit 1

stamp="$(ssh "$@" 'date -u +%Y%m%d-%H%M%S')"
COPYFILE_DISABLE=1 tar --no-xattrs -C "$here" -cf - $MODULES | ssh "$@" "set -e
# Staged beside the live folder: the service's account cannot read anything under /root.
prev=/root/mm-guide-prices-prev-$stamp; next=\$(mktemp -d /opt/mm-guide-prices-next.XXXXXX)
mkdir -p \$prev; tar -C \$next -xf -
for f in $MODULES; do [ -f /opt/mm-guide-prices/\$f ] && cp -p /opt/mm-guide-prices/\$f \$prev/ || true; done
# The service's account must be able to load the page code before it replaces what runs.
chmod 755 \$next && chmod 644 \$next/*.py
runuser -u mm-guide-prices -- env PYTHONPATH=\$next python3 -B -c 'import prices, explore, portal, usdt; assert set(prices.TRIPS)'
for f in $MODULES; do install -o root -g root -m 644 \$next/\$f /opt/mm-guide-prices/\$f.next && mv /opt/mm-guide-prices/\$f.next /opt/mm-guide-prices/\$f; done
rm -r \$next
cd /opt/mm-guide-prices && sha256sum $MODULES | cut -c1-12,65-
echo previous files: \$prev
systemctl list-timers mm-guide-prices.timer --no-pager | sed -n 2p"
