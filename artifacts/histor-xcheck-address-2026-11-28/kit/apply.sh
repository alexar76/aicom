#!/usr/bin/env bash
# The tag `latest` onto histor-histor:xcheck-address-20261128 = the image it names now plus histor/digest_xcheck.py of
# aicom main bc4d0565b. The app container is NOT restarted (it keeps running the image under it); the daily peer
# checks and the witness push start throw-away containers from the tag. Rollback: ./apply.sh rollback.
set -euo pipefail
D=/root/histor-xcheck-address-20261128
BASE_ID=sha256:09a99a57
WANT_OLD=6036195ce233    # digest_xcheck.py in the base image (aicom 7f496a986)
WANT_NEW=0b27429fde56
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$D/apply.log"; }
if [ "${1:-}" = rollback ]; then docker tag "$(cat $D/old-image-id)" histor-histor:latest; cp -p "$D/opt-prev/digest_xcheck.py" /opt/histor/histor/digest_xcheck.py; log "ROLLED-BACK latest=$(docker image inspect -f '{{.Id}}' histor-histor:latest)"; exit; fi
OLD="$(docker image inspect -f '{{.Id}}' histor-histor:latest)"
case "$OLD" in $BASE_ID*) ;; *) log "latest is $OLD, not $BASE_ID…; not applying"; exit 1 ;; esac
[ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$OLD" ] || { log "production does not run the image latest names; not applying"; exit 1; }
[ "$(docker run --rm --network none --entrypoint sha256sum "$OLD" /app/histor/digest_xcheck.py | cut -c1-12)" = "$WANT_OLD" ] || { log "digest_xcheck.py in latest is not the expected one"; exit 1; }
[ "$(sha256sum $D/overlay/histor/digest_xcheck.py | cut -c1-12)" = "$WANT_NEW" ] || { log "the kit's file is not the expected one"; exit 1; }
! systemctl is-active -q histor-peers.service || { log "the peer checks are running; not applying"; exit 1; }
[ -z "$(docker ps -q --filter name=histor-peers-)" ] || { log "a peer check container is running; not applying"; exit 1; }
echo "$OLD" > "$D/old-image-id"
docker tag "$OLD" histor-histor:pre-xcheck-address-20261128
docker build -q --build-arg BASE=histor-histor:pre-xcheck-address-20261128 -t histor-histor:xcheck-address-20261128 "$D" > "$D/build.log" 2>&1
NEW="$(docker image inspect -f '{{.Id}}' histor-histor:xcheck-address-20261128)"; echo "$NEW" > "$D/new-image-id"
out="$(docker run --rm --network host --user 65532:65532 --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges:true --memory 256m -e PYTHONPATH=/app -w /app -v "$D/check.py:/tmp/check.py:ro" --entrypoint python "$NEW" /tmp/check.py 2>&1 | tail -2 || true)"
log "check: $out"
case "$out" in *"check ok"*) ;; *) log "CHECK-FAILED; latest left on $OLD"; exit 1 ;; esac
docker tag "$NEW" histor-histor:latest
mkdir -p "$D/opt-prev"; cp -p /opt/histor/histor/digest_xcheck.py "$D/opt-prev/"; cp "$D/overlay/histor/digest_xcheck.py" /opt/histor/histor/digest_xcheck.py
log "APPLIED latest=$NEW app=$(docker inspect -f '{{.Image}}' histor-histor-1) health=$(docker inspect -f '{{.State.Health.Status}}' histor-histor-1)"
