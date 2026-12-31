#!/usr/bin/env bash
# set_default_indep.sh [--undo] — independentai-hub.service: receipt binding version 3 as the default, by a drop-in
# of its own that only adds the variable (the ExecStart drop-in of the 3.27.0 roll stays as it is). --undo removes it.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; U=independentai-hub.service
DROP=/etc/systemd/system/$U.d/binding-v3-default-20261226.conf
H=http://127.0.0.1:9083/ai-market/v2/health
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/indep-default.log"; }
wait_health() { for i in $(seq 1 60); do [ "$(curl -s -o /dev/null -m 5 -w '%{http_code}' $H)" = 200 ] && return 0; sleep 2; done; return 1; }
seen() { pid="$(systemctl show $U -p MainPID --value)"; tr '\0' '\n' < /proc/$pid/environ | grep -c '^AIMARKET_RECEIPT_BINDING_VERSION=3$' || true; }
curl -s -m 5 $H | grep -q '"version":"3.27' || { log "the hub does not answer as 3.27; not changing"; exit 1; }
if [ "${1:-}" = --undo ]; then rm -f "$DROP"; else
  [ "$(seen)" = 0 ] || { log "already set"; exit 0; }
  printf '[Service]\nEnvironment="AIMARKET_RECEIPT_BINDING_VERSION=3"\n' > "$DROP"
fi
systemctl daemon-reload; log "restart"; systemctl restart $U
if wait_health; then log "OK set=$(seen) health=$(curl -s -m 5 $H | cut -c1-90)"; else
  log "health did not answer; removing the drop-in"; rm -f "$DROP"; systemctl daemon-reload; systemctl restart $U; wait_health && log "ROLLED-BACK" || log "ROLLBACK-FAILED"; exit 1
fi
