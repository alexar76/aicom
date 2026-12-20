#!/bin/bash
set -euo pipefail
dir=/root/mm-buyer-social-20261220
case "$1" in
  podcast-episode|histor-watch) name="$1" ;;
  *) exit 2 ;;
esac
shift
exec docker exec -i dioscuri node --input-type=module -e "$(cat "$dir/scheduled.mjs")" -- "$@" < "$dir/$name.json"
