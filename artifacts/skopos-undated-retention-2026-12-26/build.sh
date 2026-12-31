#!/usr/bin/env bash
# build.sh NEW_TAG: one file over the image metis-skopos runs now; running files checked first; smoke in the new image and in the old
# one, against a throwaway Postgres.
set -euo pipefail
C=metis-skopos; NEW="$1"; D="$(cd "$(dirname "$0")" && pwd)"; cd "$D"; PG=skopos-undated-smoke-pg
docker exec "$C" sha256sum $(awk '{print "/"$1}' expect.txt) | sed 's#  /#  #' > running; python3 check_files.py before expect.txt running
IMG="$(docker inspect -f '{{.Image}}' "$C")"; BASE=skopos-base-undated-20261226:live
if docker image inspect "$NEW" >/dev/null 2>&1; then echo "tag $NEW exists" >&2; exit 1; fi
docker tag "$IMG" "$BASE"; docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" . >/dev/null
docker run --rm --network none --entrypoint sha256sum "$NEW" $(awk '{print "/"$1}' expect.txt) | sed 's#  /#  #' > new; python3 check_files.py after expect.txt new
trap 'docker rm -f $PG >/dev/null 2>&1' EXIT
docker run -d --name $PG --network none -e POSTGRES_HOST_AUTH_METHOD=trust --tmpfs /var/lib/postgresql/data postgres:16-alpine >/dev/null
for i in $(seq 1 30); do docker exec $PG pg_isready -h 127.0.0.1 -U postgres >/dev/null 2>&1 && break; sleep 1; done
smoke() { docker run --rm -i --network container:$PG -e SKOPOS_DATABASE_URL=postgresql://postgres@127.0.0.1:5432/postgres --entrypoint python3 "$1" - < smoke.py 2>&1 | tail -1; }
out="$(smoke "$NEW" || true)"; [[ "$out" == "SMOKE-OK undated retention" ]] || { echo "smoke failed: $out"; exit 6; }
old="$(smoke "$BASE" || true)"; [[ "$old" != SMOKE-OK* ]] || { echo "smoke passes on the old image too"; exit 6; }
echo "base=$IMG new=$(docker image inspect -f '{{.Id}}' "$NEW") | $out | old: $old"
