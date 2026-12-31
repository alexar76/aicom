#!/usr/bin/env bash
# install.sh: run as root on the host of the UNI bubble chain (factory-vps), from a folder holding
# aicom-uni-chain-guard and its two units. Safe to run again.
#
# Undo: systemctl disable --now aicom-uni-chain-guard.timer
#       rm /etc/systemd/system/aicom-uni-chain-guard.{service,timer} /usr/local/sbin/aicom-uni-chain-guard
#       systemctl daemon-reload
#       (the copies in /var/lib/aicom/anvil/anvil-uni-keep stay; remove them by hand if they are not wanted)
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
python3 -c 'import sys; assert sys.version_info >= (3, 10), "python 3.10 or newer is needed"'
install -m 0755 "$D/aicom-uni-chain-guard" /usr/local/sbin/aicom-uni-chain-guard
install -m 0644 "$D/aicom-uni-chain-guard.service" "$D/aicom-uni-chain-guard.timer" /etc/systemd/system/
systemctl daemon-reload
/usr/local/sbin/aicom-uni-chain-guard run --dry-run
systemctl enable --now aicom-uni-chain-guard.timer
systemctl list-timers aicom-uni-chain-guard.timer --no-pager | head -3
