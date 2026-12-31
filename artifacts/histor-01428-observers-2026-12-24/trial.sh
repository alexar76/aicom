#!/usr/bin/env bash
# A baseline from the new image on the production database (read-only), into the kit's own folder; nothing is published.
# The settings go to docker through a pipe, so no copy of them is left on the disk.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; c=histor-log-v2-log-1
install -d -o 65532 -g 65532 "$D/trial"
SECONDS=0
docker run --rm --name histor-baseline-trial-01428 --user 65532:65532 --read-only --tmpfs /tmp --cap-drop ALL \
  --security-opt no-new-privileges:true --memory 1g --pids-limit 64 --network histor-log-v2_default \
  --env-file <(docker inspect "$c" --format '{{range .Config.Env}}{{println .}}{{end}}' \
    | grep -E '^(HISTOR_PROFILE|HISTOR_DATABASE_URL|HISTOR_OPERATOR_TOKEN|HISTOR_PUBLIC_BASE|HISTOR_DATA_DIR|HISTOR_OPT_OUT|HISTOR_PQC)=') \
  -v /srv/histor-log-v2/data:/data:ro -v "$D/trial:/out" -v /var/lib/histor-datasets/peers:/peers:ro \
  -e HISTOR_PEERS_DIR=/peers --entrypoint python histor-log-v2:01428-20261224 -m histor.baseline /out/b.jsonl.gz
echo "seconds $SECONDS"
