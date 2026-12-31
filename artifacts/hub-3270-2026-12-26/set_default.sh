#!/usr/bin/env bash
# set_default.sh CONTAINER HEALTH_URLS(comma separated) [--after-payout] [--undo]
# Make receipt binding version 3 the form a hub issues when the buyer names none: AIMARKET_RECEIPT_BINDING_VERSION=3
# on the container, same image, swapped with rollout_container.py (it restores the previous container if a health URL
# does not answer). A buyer still gets the earlier form with X-Receipt-Binding-Version: 2. No code changes, no
# migration, so no database copy is made here (the 3.27.0 roll of the same day made one).
# --after-payout: modelmarket-hub on factory-vps, wait for a payout run to finish and for THEMIS to be the only
# borrower of the hub's network namespace, as roll_apex.sh does.
# --undo: set the variable to 2 (anything but 3 means the earlier form).
set -euo pipefail
C="$1"; HEALTH="$2"; shift 2; D="$(cd "$(dirname "$0")" && pwd)"; VALUE=3; PAYOUT=0
for a in "$@"; do case "$a" in --undo) VALUE=2;; --after-payout) PAYOUT=1;; *) echo "unknown option $a"; exit 2;; esac; done
have() { docker exec "$C" python3 -c "import os, aimarket_hub; from aimarket_hub import receipt_binding as rb; print(aimarket_hub.__version__, rb.default_version(), os.getenv(rb.VERSION_ENV, '-'))"; }
now="$(cd /tmp && have)"; echo "before: $now"
[[ "$now" == 3.27.* ]] || { echo "$C does not run 3.27; not changing"; exit 1; }
want="$([[ $VALUE == 3 ]] && echo 3 || echo 2)"
[[ "$(awk '{print $2}' <<< "$now")" != "$want" ]] || { echo "$C already issues version $want by default"; exit 0; }
if [[ $PAYOUT == 1 ]]; then
  U=modelmarket-publisher-payout.service; last="$(systemctl show "$U" -p ExecMainExitTimestampMonotonic --value)"
  for i in $(seq 1 180); do
    cur="$(systemctl show "$U" -p ExecMainExitTimestampMonotonic --value)"; st="$(systemctl is-active "$U" || true)"
    if [[ "$cur" != "$last" && "$st" == "inactive" ]]; then break; fi
    sleep 1
  done
  [[ "$cur" != "$last" ]] || { echo "no payout run finished in 180 s; not changing"; exit 4; }
  HUB="$(docker inspect -f '{{.Id}}' "$C")"
  B="$(docker ps -q | xargs docker inspect -f '{{.Name}} {{.HostConfig.NetworkMode}}' | awk -v h="container:$HUB" '$2==h{print $1}' | tr '\n' ' ')"
  echo "payout run finished $(date -u +%FT%TZ); namespace borrowers: $B"
  [[ "$B" == "/themis " ]] || { echo "unexpected borrowers; not changing"; exit 5; }
fi
ARGS=(); IFS=',' read -ra URLS <<< "$HEALTH"; for u in "${URLS[@]}"; do ARGS+=(--health "$u"); done
echo "$(date -u +%FT%TZ) image $(docker inspect -f '{{.Config.Image}}' "$C")"
# Name the same image by its tag, so the new container shows the tag and not a bare image id.
TAG="$(docker inspect -f '{{.Config.Image}}' "$C")"; [[ "$TAG" == sha256:* ]] || ARGS+=(--image "$TAG")
cd "$D" && ROLLOUT_HEALTH_TIMEOUT="${ROLLOUT_HEALTH_TIMEOUT:-180}" python3 rollout_container.py "$C" "${ARGS[@]}" --set "AIMARKET_RECEIPT_BINDING_VERSION=$VALUE" | cut -c1-220
after="$(cd /tmp && have)"; echo "after: $after"
[[ "$(awk '{print $2}' <<< "$after")" == "$want" ]] || { echo "the default is not $want after the swap"; exit 6; }
docker ps --format '{{.Names}}\t{{.Image}}\t{{.Status}}' | grep -E "^$C\b|themis" || true
