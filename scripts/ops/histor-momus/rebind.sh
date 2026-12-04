#!/usr/bin/env bash
# After every switch of production HISTOR's image: hand MOMUS the new image and rebind its live evaluation.
#
# MOMUS's daily WARDEN quality run (momus-quality.timer on the MOMUS host) is bound to the digest of the image
# production HISTOR runs. A HISTOR rollout that changes the image leaves that binding behind, and the next run
# refuses to start: "Production image changed outside the guarded SKOPOS path". On 2026-12-02/03 eight such
# switches went out without this step and the run of 2026-12-03 03:31 UTC did not happen.
#
# The rebind is free when the image's vendored WARDEN is byte-identical to the enrolled build (HISTOR's own code
# changed, WARDEN did not): `skopos-warden-quality rebind` checks exactly that and refuses otherwise — then the
# full candidate evaluation is the only way in. The image has to be on the MOMUS host for the check, and that
# host cannot reach the HISTOR host itself, so it is streamed through the machine this runs on.
#
#   HISTOR_SSH="-J <jump> root@<histor host>" MOMUS_SSH="<momus host alias>" scripts/ops/histor-momus/rebind.sh
#
# Addresses are given by the caller: they are not kept in this repository.
set -euo pipefail
: "${HISTOR_SSH:?ssh arguments for the HISTOR host}"
: "${MOMUS_SSH:?ssh arguments for the MOMUS host}"
CONTAINER="${HISTOR_CONTAINER:-histor-histor-1}"

# shellcheck disable=SC2086  # the variables hold several ssh arguments
image="$(ssh $HISTOR_SSH "docker inspect -f '{{.Image}}' $CONTAINER")"
[[ "$image" =~ ^sha256:[0-9a-f]{64}$ ]] || { echo "could not read the live image of $CONTAINER" >&2; exit 1; }
# shellcheck disable=SC2086
bound="$(ssh $MOMUS_SSH 'python3 -c "import json; print(json.load(open(\"/var/lib/momus-quality/live-image.json\"))[\"imageDigest\"])"')"
echo "HISTOR runs  $image"
echo "MOMUS bound  $bound"
if [[ "$image" == "$bound" ]]; then
  echo "already bound: nothing to do"
  exit 0
fi
# shellcheck disable=SC2086
if ! ssh $MOMUS_SSH "docker image inspect $image > /dev/null 2>&1"; then
  echo "copying the image to the MOMUS host…"
  # shellcheck disable=SC2086
  ssh $HISTOR_SSH "docker save $image | gzip -1" | ssh $MOMUS_SSH "gunzip | docker load > /dev/null"
fi
# shellcheck disable=SC2086
ssh $MOMUS_SSH "/usr/local/sbin/skopos-warden-quality rebind $image"
# shellcheck disable=SC2086
now="$(ssh $MOMUS_SSH 'python3 -c "import json; print(json.load(open(\"/var/lib/momus-quality/live-image.json\"))[\"imageDigest\"])"')"
[[ "$now" == "$image" ]] || { echo "MOMUS is still bound to $now" >&2; exit 1; }
echo "MOMUS bound  $now  (rebound)"
