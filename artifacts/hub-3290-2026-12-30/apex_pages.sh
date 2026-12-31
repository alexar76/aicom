#!/usr/bin/env bash
# apex_pages.sh IMAGE — modelmarket.dev only. On 30 December another session put the Probity block on the home page with
# `docker cp` into the running container (artifacts/hub-probity-home-2026-12-30), so a new container would lose it. This adds
# the two running files to IMAGE as one more layer, after checking that they are main's, and re-tags it.
set -euo pipefail
I="$1"; C=modelmarket-hub; D="$(cd "$(dirname "$0")" && pwd)"
CTX="$(mktemp -d)"; trap 'rm -rf "$CTX"' EXIT; mkdir -p "$CTX/context/app"; cp "$D/Dockerfile" "$CTX/"
for f in terminal-home.html hub-ui-i18n.json; do docker cp -q "$C:/app/$f" "$CTX/context/app/$f"; done
(cd "$CTX/context" && sha256sum -c "$D/apex_pages.sha256")
docker tag "$I" "$I-code"
docker build --pull=false --network=none -q --build-arg BASE="$I-code" -t "$I" "$CTX" >/dev/null
docker run --rm --network none --entrypoint sh "$I" -c 'cd / && sha256sum app/terminal-home.html app/hub-ui-i18n.json' | diff - "$D/apex_pages.sha256" && echo "$I holds both pages"
