#!/usr/bin/env bash
# roll.sh build|rehearse|switch|rollback — DYNAMIS relay and store from relay0216-e24e565fe to main fb23cb4f3 (same Dockerfile and
# requirements, 44 files before and after), as one COPY layer on the running image.
# build:    the running files must be e24e565fe's (before.sha), the new image must hold main's (next.sha).
# rehearse: the new image on a copy of the operator's folder, no network: it starts, answers, and keeps the placements.
# switch:   both image lines in docker-compose.yml, `up` for server and store only; goes back by itself if a check fails.
set -euo pipefail
R="$(cd "$(dirname "$0")" && pwd)"; NEW=dynamis-server:relay-fb23cb4f3; OLD=dynamis-server:relay0216-e24e565fe; O=/opt/dynamis
running() { [ "$(docker inspect -f '{{.Config.Image}}' "$1")" = "$2" ] || { echo "$1 does not run $2"; exit 3; }; }
sums() { docker exec -i "$1" sh -c 'cd /app/dynamis_server && sha256sum --quiet -c -' < "$2"; }
up() { (cd $O && docker compose up -d --force-recreate --no-deps --no-build server store); }
asks() { docker exec -i "$1" python - <<'P'
import json, os, urllib.request
def get(p, auth=False):
    h = {"Authorization": "Bearer " + os.environ["DYNAMIS_ADMIN_PASSWORD"]} if auth else {}
    return json.loads(urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:8740" + p, headers=h), timeout=20).read())
pl = get("/v1/placements", True)["placements"]; pr = get("/v1/providers"); pr = pr.get("providers", pr)
print("placements", sorted((x["status"], x.get("model") or x.get("modelId")) for x in pl))
print("providers", sorted((str(x["id"])[:8], x["status"]) for x in pr), "| terms", sorted(get("/v1/terms"))[:6])
P
}
case "${1:-}" in
build)
  running dynamis-server-1 $OLD; running dynamis-store-1 $OLD; sums dynamis-server-1 "$R/before.sha"; sums dynamis-store-1 "$R/before.sha"
  ! docker image inspect $NEW >/dev/null 2>&1 || { echo "$NEW exists"; exit 1; }
  docker build --pull=false --network=none -q --build-arg BASE=$OLD -t $NEW "$R" >/dev/null
  docker run --rm -i --network none --entrypoint sh $NEW -c 'cd /app/dynamis_server && sha256sum --quiet -c - && find . -type f ! -path "*/__pycache__/*" | wc -l' < "$R/next.sha"
  echo "built $NEW user=$(docker image inspect -f '{{.Config.User}}' $NEW)" ;;
rehearse)
  T="$(mktemp -d)"; C=dynamis-rehearsal; trap 'docker rm -f $C >/dev/null 2>&1 || true; rm -rf "$T"' EXIT; chmod 755 "$T"
  cp -a $O/operator "$T/operator"; docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' dynamis-server-1 > "$T/env"; chmod 600 "$T/env"
  docker run -d --name $C --network none --env-file "$T/env" -v "$T/operator:/app/operator" -v $O/config:/app/config:ro -v $O/downloads:/app/downloads:ro \
    --read-only --tmpfs /tmp --cap-drop ALL --security-opt no-new-privileges:true -m 512m $NEW >/dev/null
  for i in $(seq 1 25); do docker exec $C python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8740/healthz',timeout=3)" 2>/dev/null && break; sleep 1; done
  asks $C
  docker exec -i $C python - <<'P'
import json, urllib.error, urllib.request
def call(p, body=None):
    r = urllib.request.Request("http://127.0.0.1:8740" + p, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try: return urllib.request.urlopen(r, timeout=20).status
    except urllib.error.HTTPError as e: return e.code
print("codes", {p: call(p) for p in ("/", "/healthz", "/v1/privacy", "/v1/market/status", "/v1/owner/revocations", "/install.sh", "/install.ps1", "/v1/placements")})
from dynamis_server import attest, fit
none = fit.fit(fit.ModelSpec("x", 0, 1, 1, 1, file_gb=0), 8, 0)
assert "none" in repr(none), none
print("a model without a size is not estimated")
P
  echo "tracebacks $(docker logs $C 2>&1 | grep -c Traceback || true)" ;;
switch)
  running dynamis-server-1 $OLD; running dynamis-store-1 $OLD
  B=$O/releases/relay-fb23cb4f3; mkdir -p "$B"; cp -p $O/docker-compose.yml "$B/docker-compose.before.yml"; cp -p $O/operator/placements.json "$B/placements.before.json"
  echo "before:"; asks dynamis-server-1
  [ "$(grep -c "^    image: $OLD\$" $O/docker-compose.yml)" = 2 ] || { echo "expected two image lines"; exit 3; }
  sed "s#^    image: $OLD\$#    image: $NEW#" $O/docker-compose.yml > $O/docker-compose.next; chmod --reference=$O/docker-compose.yml $O/docker-compose.next
  mv $O/docker-compose.next $O/docker-compose.yml
  if (cd $O && docker compose config --quiet) && up; then
    for d in 1 2 3 5 5 5 5; do sleep $d
      if curl -fsS --max-time 4 http://127.0.0.1:8740/healthz >/dev/null && curl -fsS --max-time 4 http://127.0.0.1:8740/v1/privacy >/dev/null \
         && curl -fsS --max-time 4 http://127.0.0.1:8740/v1/owner/revocations >/dev/null && curl -fsS --max-time 4 http://127.0.0.1:8742/store/healthz >/dev/null \
         && sums dynamis-server-1 "$R/next.sha" && sums dynamis-store-1 "$R/next.sha"; then echo "SWITCH-OK $(date -u +%FT%TZ)"; exit 0; fi
    done
  fi
  echo "check failed: going back"; cp -p "$B/docker-compose.before.yml" $O/docker-compose.yml; up; exit 1 ;;
rollback) cp -p $O/releases/relay-fb23cb4f3/docker-compose.before.yml $O/docker-compose.yml; up; echo "back on $OLD" ;;
state) asks dynamis-server-1 ;;
*) echo "roll.sh build|rehearse|switch|rollback|state"; exit 2 ;;
esac
