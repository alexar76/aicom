#!/usr/bin/env bash
# build.sh — the candidate image, not the switch. Refuses unless `latest` and production are f721b514 and the two files
# in production are the main versions the change was written on.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"
BASE_ID=sha256:f721b514a58caf10d1c3190c447c37b2e005cd6893830dc84b2f47ed219321ed
RUN_ID=$BASE_ID
FILES="app.py server_page_text.py"
[ "$(docker image inspect -f '{{.Id}}' histor-histor:latest)" = "$BASE_ID" ] || { echo "latest is not $BASE_ID"; exit 3; }
[ "$(docker inspect -f '{{.Image}}' histor-histor-1)" = "$RUN_ID" ] || { echo "production does not run $RUN_ID"; exit 3; }
want="app.py c1c2a2ecc91e
server_page_text.py cb77df5068e3"
have="$(for f in $FILES; do echo "$f $(docker exec histor-histor-1 sha256sum /app/histor/$f | cut -c1-12)"; done)"
[ "$have" = "$want" ] || { echo "unexpected files in production:"; diff <(echo "$want") <(echo "$have"); exit 3; }
(cd "$D/overlay" && sha256sum -c ../overlay.sha256 >/dev/null)
docker tag "$BASE_ID" histor-histor:pre-seo-20261129
docker build -q --build-arg BASE=histor-histor:pre-seo-20261129 -t histor-histor:seo-20261129 "$D" > "$D/build.log" 2>&1
NEW="$(docker image inspect -f '{{.Id}}' histor-histor:seo-20261129)"
echo "$NEW" > "$D/new-image-id"; echo "$BASE_ID" > "$D/old-image-id"; echo "$RUN_ID" > "$D/run-image-id"
for f in $FILES; do
  a="$(docker run --rm --network none --entrypoint sha256sum "$NEW" /app/histor/$f | cut -d' ' -f1)"
  b="$(grep " histor/$f\$" "$D/overlay.sha256" | cut -d' ' -f1)"; [ "$a" = "$b" ] || { echo "$f in the image is not the kit's"; exit 4; }
done
docker exec histor-histor-1 node -e 'console.log(require("/app/scanner/node_modules/@aimarket/warden/package.json").version)' > "$D/warden-before"
docker run --rm --network none -e PYTHONPATH=/app -w /app --entrypoint python "$NEW" -c '
from histor import app, server_page_text as t
for lang, c in t.CARD_TEXT.items():
    assert c["title_remote"].format(name="x") and c["summary"].format(tools="2 tools", tools_n=2, changes="1 change", changes_n=1, last="a", first="b", since="c")
print("smoke ok: app imports, five languages have the new copy")' 2>&1 | tail -1
echo "built $NEW"
