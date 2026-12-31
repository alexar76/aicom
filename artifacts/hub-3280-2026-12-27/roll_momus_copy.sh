#!/usr/bin/env bash
# roll_momus_copy.sh build|rehearse|switch — the hub copy MOMUS checks (ecosystem-aimarket-hub-1, admin-vps), 3.27.0 -> 3.28.0.
# build: one COPY layer on the running image, files checked before and after, smoke offline (passes new, fails old).
# rehearse: a copy of the live data, no network: 3.28.0 answers (no migration in this release), then 3.27.0 answers on the same copy.
# switch: back the databases up, swap with rollout_container.py (it restores the old container if health does not answer).
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; C=ecosystem-aimarket-hub-1; NEW=momus-hub-copy:3.28.0-20261227
IMG="$(docker inspect -f '{{.Image}}' $C)"
backup() { # DIR — consistent copies of the three databases plus the key files, out of the container
  install -d -m 700 "$1"
  docker exec -i $C python3 - <<'P'
import os, shutil, sqlite3
os.makedirs("/tmp/hb", mode=0o700, exist_ok=True)
for f in os.listdir("/app/data"):
    if f.endswith(".db"):
        s = sqlite3.connect(f"file:/app/data/{f}?mode=ro", uri=True); d = sqlite3.connect(f"/tmp/hb/{f}"); s.backup(d); d.close()
    elif not f.endswith(("-wal", "-shm")):
        shutil.copy2(f"/app/data/{f}", f"/tmp/hb/{f}")
P
  docker cp -q $C:/tmp/hb/. "$1/"; docker exec $C rm -rf /tmp/hb; chmod 600 "$1"/*
}
case "${1:-}" in
build)
  CTX="$(mktemp -d)"; trap 'rm -rf "$CTX"' EXIT; cp "$D/Dockerfile" "$CTX/"; cp -a "$D/tree" "$CTX/context"; cp -a "$D/tree-plugin/." "$CTX/context/"
  cat "$D/expect.txt" "$D/expect-plugin.txt" > "$CTX/expect"; F="$(awk '{print $1}' "$CTX/expect")"
  docker exec $C sh -c 'cd / && sha256sum "$@"' _ $F </dev/null 2>/dev/null > "$CTX/running" || true
  python3 "$D/check_files.py" before "$CTX/expect" "$CTX/running"
  ! docker image inspect $NEW >/dev/null 2>&1 || { echo "tag $NEW exists"; exit 1; }
  docker tag "$IMG" momus-hub-copy:base-3.27.0
  docker build --pull=false --network=none -q --build-arg BASE=momus-hub-copy:base-3.27.0 -t $NEW "$CTX" >/dev/null
  docker run --rm --network none --entrypoint sh $NEW -c 'cd / && sha256sum "$@"' _ $F </dev/null > "$CTX/new"
  python3 "$D/check_files.py" after "$CTX/expect" "$CTX/new"
  smoke() { docker run --rm -i --network none --tmpfs /tmp -e PYTHONPATH=/app -e PYTHONDONTWRITEBYTECODE=1 --entrypoint python3 "$1" - < "$D/smoke.py" 2>&1 | tail -1; }
  out="$(smoke $NEW || true)"; [[ "$out" == "SMOKE-OK 3.28.0 "* ]] || { echo "smoke failed: $out"; exit 6; }
  old="$(smoke "$IMG" || true)"; [[ "$old" != SMOKE-OK* ]] || { echo "smoke passes on the old image too"; exit 6; }
  echo "built $NEW | $out | old: $old" ;;
rehearse)
  T="$(mktemp -d)"; N=momus-hub-rehearsal; trap 'docker rm -f $N >/dev/null 2>&1 || true; rm -rf "$T"' EXIT
  backup "$T/data"; chown -R "$(docker exec $C id -u):$(docker exec $C id -g)" "$T/data"; chmod 755 "$T"
  docker inspect -f '{{range .Config.Env}}{{println .}}{{end}}' $C | grep -E '^(AIMARKET|ACEX)_' > "$T/env"; chmod 600 "$T/env"
  for image in $NEW "$IMG"; do
    docker run -d --name $N --network none --env-file "$T/env" -v "$T/data:/app/data" "$image" >/dev/null
    for i in $(seq 1 40); do h="$(docker exec $N curl -s -m 5 http://127.0.0.1:9083/ai-market/v2/health || true)"; [[ "$h" == *'"ok"'* ]] && break; sleep 1; done
    docker exec -i $N python3 - <<'P'
import json, os, sqlite3, urllib.request, urllib.error
B = "http://127.0.0.1:9083"
def get(p, body=None):
    r = urllib.request.Request(B + p, data=None if body is None else json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=20) as x: return x.status, json.loads(x.read())
    except urllib.error.HTTPError as e: return e.code, {}
c = sqlite3.connect("file:" + os.environ["AIMARKET_DB_PATH"] + "?mode=ro", uri=True)
n = lambda t: c.execute(f"select count(*) from {t}").fetchone()[0]
print("REHEARSAL", get("/ai-market/v2/health")[1].get("version"), "manifest", len(get("/ai-market/v2/manifest")[1].get("tools", [])),
      "invoke{}", get("/ai-market/v2/invoke", {})[0], "schema", c.execute("select max(version) from _migrations").fetchone()[0],
      {t: n(t) for t in ("capabilities", "channels", "credit_accounts", "credit_ledger", "peers", "debited_receipts")}, c.execute("pragma integrity_check").fetchone()[0])
P
    echo "tracebacks: $(docker logs $N 2>&1 | grep -c Traceback || true)"; docker rm -f $N >/dev/null
  done ;;
switch)
  B="/root/hub-backups/$C-pre-3280-$(date -u +%Y%m%dT%H%M%SZ)"; install -d -m 700 /root/hub-backups; backup "$B"; echo "backup $B"
  cd "$D" && ROLLOUT_HEALTH_TIMEOUT=180 python3 rollout_container.py $C --image $NEW --health http://127.0.0.1:9083/ai-market/v2/health
  docker ps --format '{{.Names}}\t{{.Image}}\t{{.Status}}' | grep "^$C" ;;
*) echo "roll_momus_copy.sh build|rehearse|switch"; exit 2 ;;
esac
