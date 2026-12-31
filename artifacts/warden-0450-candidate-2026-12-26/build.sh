#!/usr/bin/env bash
# Build the evaluation image for a WARDEN release candidate on the evaluator host (admin-vps) and print its image id.
#
#   artifacts/warden-0450-candidate-2026-12-26/build.sh
#
# Packs warden/ from a clean export of HEAD (never the working folder), checks that the packed dist/ has the digest that
# check-quality-gate.mjs will compute at publish time, and puts it over the scanner of the existing evaluation base.
# Starts no evaluation and touches no running container.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; HOST="${HOST:-admin-vps}"
BASE="histor:warden-0440-453409f8ff66"; BASE_ID="sha256:5bfec9b386cdae2217be2372d2f7b6818be0e186d752b61f7f9704517a2afeee"
[ -z "$(git -C "$ROOT" status --porcelain -- warden)" ] || { echo "uncommitted changes in warden/" >&2; exit 1; }
COMMIT="$(git -C "$ROOT" rev-parse HEAD)"; W="$(mktemp -d)"; trap 'rm -rf "${W:?}"' EXIT
git -C "$ROOT" archive HEAD warden | tar -x -C "$W"
cd "$W/warden"; npm ci --ignore-scripts --silent; npm run build >/dev/null
VERSION="$(node -p 'require("./package.json").version')"
mkdir "$W/ctx"; npm pack --ignore-scripts --silent --pack-destination "$W/ctx" >/dev/null
TGZ="$(ls "$W"/ctx/*.tgz)"; SHA="$(shasum -a 256 "$TGZ" | cut -d' ' -f1)"
tar -xzf "$TGZ" -C "$W/ctx"; cp -R src "$W/ctx/src"
digest() { node --input-type=module -e "import {buildDigest} from '$W/warden/scripts/check-quality-gate.mjs'; console.log(buildDigest(process.argv[1]))" "$1"; }
DIGEST="$(digest "$W/ctx/package")"; [ "$DIGEST" = "$(digest "$W/warden")" ] || { echo "packed dist differs from the build" >&2; exit 1; }
rm "$TGZ"
cat > "$W/ctx/Dockerfile" <<D
FROM $BASE
USER 0:0
RUN rm -rf -- /app/scanner/node_modules/@aimarket/warden /opt/warden-source/src
COPY package/ /app/scanner/node_modules/@aimarket/warden/
COPY src/ /opt/warden-source/src/
LABEL skopos.source.commit="$COMMIT" org.aimarket.release.candidate="warden-$VERSION" org.aimarket.release.tarball-sha256="$SHA" org.aimarket.release.warden-build="$DIGEST"
USER 65532:65532
RUN node --input-type=module -e "import {readFileSync} from 'node:fs'; const p=JSON.parse(readFileSync('/app/scanner/node_modules/@aimarket/warden/package.json','utf8')); if(p.name!=='@aimarket/warden'||p.version!=='$VERSION') process.exit(1)"
D
[ "$(ssh "$HOST" docker image inspect "$BASE" --format '{{.Id}}')" = "$BASE_ID" ] || { echo "the base image changed" >&2; exit 1; }
TAG="histor:warden-${VERSION//./}-${COMMIT:0:12}"
COPYFILE_DISABLE=1 tar --no-xattrs -C "$W/ctx" -cf - . | ssh "$HOST" "docker build -q -t '$TAG' -" >/dev/null
IMAGE="$(ssh "$HOST" docker image inspect "$TAG" --format '{{.Id}}')"
printf '{\n  "commit": "%s",\n  "version": "%s",\n  "buildDigest": "%s",\n  "tarballSha256": "%s",\n  "baseImage": "%s",\n  "image": "%s",\n  "tag": "%s"\n}\n' "$COMMIT" "$VERSION" "$DIGEST" "$SHA" "$BASE_ID" "$IMAGE" "$TAG" | tee "$ROOT/artifacts/warden-0450-candidate-2026-12-26/candidate.json"
