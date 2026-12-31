#!/usr/bin/env bash
# no-canary.sh apply|rollback : the autopilot no longer sends the canary for repair (it is still scanned). Run on admin-vps, next to autopilot.py.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; E=/etc/skopos-autopilot.env; A=/root/aicom/skopos/skopos/remediation/autopilot.py
put() { install -m "$(stat -c %a "$2")" "$1" "$2.tmp-roll"; mv "$2.tmp-roll" "$2"; }
case "${1:-}" in
apply)
  [ "$(sha256sum "$A" | cut -c1-16)" = c03b322bb106e165 ] || { echo "autopilot.py is not the expected version"; exit 1; }
  [ ! -e "$D/env.before" ] || { echo "already applied"; exit 1; }
  (umask 077; cp "$E" "$D/env.before"; cp "$A" "$D/autopilot.before.py"
   python3 - "$E" > "$D/env.new" <<'P'
import json, sys
for line in open(sys.argv[1]):
    key, eq, value = line.rstrip("\n").partition("=")
    if key == "AUTOPILOT_POLICY":
        policy = json.loads(value); del policy["canary"]; line = f"{key}={json.dumps(policy)}\n"
    sys.stdout.write(line)
P
  )
  [ "$(diff "$D/env.before" "$D/env.new" | grep -c '^>')" = 1 ] || { echo "more than one line would change"; exit 1; }
  put "$D/env.new" "$E"; put "$D/autopilot.py" "$A" ;;
rollback) put "$D/env.before" "$E"; put "$D/autopilot.before.py" "$A" ;;
*) echo "no-canary.sh apply|rollback"; exit 2 ;;
esac
systemctl restart skopos-autopilot; sleep 5; systemctl is-active skopos-autopilot
