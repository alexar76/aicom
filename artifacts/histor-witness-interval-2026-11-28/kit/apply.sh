#!/usr/bin/env bash
# The witness push runs throw-away containers from the tag `latest`; the application keeps its image by id and is
# not touched. This puts `latest` on the running image plus one file, and installs the witness list that asks
# witness.gdbsecurity.com every second run. Rollback: ./apply.sh rollback.
set -euo pipefail
D=/root/histor-witness-interval-20261128
LIVE=sha256:ff8a4522e025f7a33a5b9b9bbde6e76222018e2bc73cbb0df9663bdeffa51262
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/apply.log"; }
if [ "${1:-}" = rollback ]; then
  docker tag "$LIVE" histor-histor:latest
  [ -f "$D/witnesses.prev.json" ] && install -m 0644 "$D/witnesses.prev.json" /etc/histor/witnesses.json
  [ -f "$D/cosign_cli.prev.py" ] && cp -p "$D/cosign_cli.prev.py" /opt/histor/histor/cosign_cli.py
  [ -f "$D/witnesses.staging.prev.json" ] && cp -p "$D/witnesses.staging.prev.json" /opt/histor/deploy/witnesses.staging.json
  log "ROLLED-BACK"; exit
fi
[ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$LIVE" ] || { log "production does not run $LIVE"; exit 1; }
[ "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$LIVE" ] || { log "latest is not $LIVE"; exit 1; }
[ "$(docker exec histor-histor-1 sha256sum /app/histor/cosign_cli.py | cut -c1-12)" = "8e08571da0f4" ] || { log "cosign_cli.py in production is not main's before the change"; exit 1; }
[ "$(sha256sum /etc/histor/witnesses.json | cut -c1-12)" = "3f3c224f0f16" ] || { log "the witness list is not main's before the change"; exit 1; }
! systemctl is-active -q histor-witness-push.service || { log "a witness push is running"; exit 1; }
docker build -q --build-arg BASE=histor-histor:mldsa44-own-20261128 -t histor-histor:witness-interval-20261128 "$D" > "$D/build.log" 2>&1
NEW=$(docker image inspect -f '{{.Id}}' histor-histor:witness-interval-20261128); echo "$NEW" > "$D/new-image-id"
out=$(docker run --rm --network none -e PYTHONPATH=/app -w /app -v "$D/witnesses.json:/w.json:ro" --entrypoint python "$NEW" -c "
from pathlib import Path
import histor
assert histor.__file__ == '/app/histor/__init__.py'
from histor.cosign_cli import load_witnesses
t = load_witnesses(Path('/w.json'))
print(len(t), 'witnesses;', ', '.join(f'{x.name} every {x.min_interval}s' for x in t if x.min_interval))")
log "candidate $NEW: $out"
case "$out" in "7 witnesses; witness.gdbsecurity.com every 1500s") ;; *) log "unexpected; nothing changed"; exit 1 ;; esac
cp -p /etc/histor/witnesses.json "$D/witnesses.prev.json"
cp -p /opt/histor/histor/cosign_cli.py "$D/cosign_cli.prev.py"
cp -p /opt/histor/deploy/witnesses.staging.json "$D/witnesses.staging.prev.json"
docker tag "$NEW" histor-histor:latest
install -m 0644 "$D/witnesses.json" /etc/histor/witnesses.json
cp "$D/cosign_cli.py" /opt/histor/histor/cosign_cli.py
cp "$D/witnesses.json" /opt/histor/deploy/witnesses.staging.json
log "latest -> $NEW; witness list installed; application untouched ($(docker inspect -f '{{.Image}}' histor-histor-1 | cut -c1-19), $(docker inspect -f '{{.State.Health.Status}}' histor-histor-1))"
log "APPLIED"
