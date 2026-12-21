#!/usr/bin/env bash
# build_apex_flat.sh NEW_TAG — the apex image is 428 layers deep and no build on top of it mounts any more
# ("mount options is too long"). Flatten it: export the running image's filesystem into one layer, restore its
# whole Config (env, user, workdir, entrypoint, cmd, ports, healthcheck, labels) with a generated Dockerfile kept
# root-only and deleted after the build (values are never printed), prove the flat image equals the old one
# (same Config JSON; same path, owner, mode and SHA-256 of every file under /app and /usr/local), then build the
# 3.25.0 overlay (r4/) on it, check the expected files and run the smoke on new (pass) and old (fail).
set -euo pipefail
NEW="$1"; C=modelmarket-hub; D="$(cd "$(dirname "$0")" && pwd)"; EXP="$D/expect-r4-a.txt"
IMG="$(docker inspect -f '{{.Image}}' "$C")"
while read -r path pre new; do
  got="$(docker exec "$C" sha256sum "$path" | cut -c1-64)"
  [ "$got" = "$pre" ] || { echo "$C: $path is $got, not $pre"; exit 3; }
done < "$EXP"
FLAT_RAW=modelmarket-hub-flat-raw:20261221; FLAT=modelmarket-hub-flat:20261221
for t in "$FLAT_RAW" "$FLAT" "$NEW"; do ! docker image inspect "$t" >/dev/null 2>&1 || { echo "tag $t exists"; exit 1; }; done
cid="$(docker create "$IMG")"; trap 'docker rm -f "$cid" >/dev/null 2>&1 || true' EXIT
docker export "$cid" | docker import - "$FLAT_RAW" >/dev/null
W="$(mktemp -d /root/hub-flat-XXXXXX)"; chmod 700 "$W"; trap 'docker rm -f "$cid" >/dev/null 2>&1 || true; rm -rf "$W"' EXIT
docker image inspect "$IMG" --format '{{json .Config}}' > "$W/config.json"; chmod 600 "$W/config.json"
python3 - "$W/Dockerfile" "$FLAT_RAW" "$W/config.json" <<'PY'
import json, sys
out, base = sys.argv[1], sys.argv[2]
c = json.load(open(sys.argv[3]))
def q(v):
    # A Dockerfile double-quoted word: escape backslash, quote and $ (no variable expansion); keep non-ASCII.
    assert "\n" not in v, "a value with a newline"
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$") + '"'
jq = lambda v: json.dumps(v, ensure_ascii=False)
lines = [f"FROM {base}"]
for e in c.get("Env") or []:
    k, _, v = e.partition("=")
    lines.append(f"ENV {k}={q(v)}")
for k, v in sorted((c.get("Labels") or {}).items()):
    lines.append(f"LABEL {q(k)}={q(v)}")
for p in sorted(c.get("ExposedPorts") or {}):
    lines.append(f"EXPOSE {p}")
if c.get("WorkingDir"):
    lines.append(f"WORKDIR {c['WorkingDir']}")
h = c.get("Healthcheck")
if h:
    assert h["Test"][0] == "CMD-SHELL", h["Test"][0]
    ns = lambda n: f"{int(n) // 1_000_000_000}s"
    lines.append(f"HEALTHCHECK --interval={ns(h['Interval'])} --timeout={ns(h['Timeout'])} "
                 f"--start-period={ns(h['StartPeriod'])} --retries={h['Retries']} CMD {h['Test'][1]}")
if c.get("User"):
    lines.append(f"USER {c['User']}")
if c.get("Entrypoint") is not None:
    lines.append("ENTRYPOINT " + jq(c["Entrypoint"]))
if c.get("Cmd") is not None:
    lines.append("CMD " + jq(c["Cmd"]))
for key in ("Volumes", "StopSignal", "OnBuild", "Shell"):
    assert not c.get(key), key
open(out, "w").write("\n".join(lines) + "\n")
PY
chmod 600 "$W/Dockerfile"
docker build --pull=false --network=none -q -t "$FLAT" "$W" >/dev/null; rm -rf "$W"
python3 - "$IMG" "$FLAT" <<'PY'
import json, subprocess, sys
def cfg(i):
    c = json.loads(subprocess.check_output(["docker", "image", "inspect", i, "--format", "{{json .Config}}"]))
    keep = ("Env", "User", "WorkingDir", "Entrypoint", "Cmd", "ExposedPorts", "Healthcheck", "Labels")
    return {k: c.get(k) for k in keep}
a, b = cfg(sys.argv[1]), cfg(sys.argv[2])
diff = [k for k in a if a[k] != b[k]]
assert not diff, "config differs in " + ", ".join(diff)
print("config equal:", ", ".join(a))
PY
tree() { docker run --rm --network none --user 0 --entrypoint sh "$1" -c \
  'find /app /usr/local -xdev \( -type f -o -type l \) -printf "%p %U %G %m\n" | sort | sha256sum; find /app /usr/local -xdev -type f -print0 | sort -z | xargs -0 sha256sum | sha256sum'; }
[ "$(tree "$IMG")" = "$(tree "$FLAT")" ] || { echo "flat image files differ from the running image"; exit 4; }
echo "files equal (paths, owners, modes, contents under /app and /usr/local)"
BASE="$FLAT"; docker build --pull=false --network=none -q --build-arg BASE="$BASE" -t "$NEW" "$D/r4" >/dev/null
while read -r path pre new; do
  got="$(docker run --rm --network none --entrypoint sha256sum "$NEW" "$path" | cut -c1-64)"
  [ "$got" = "$new" ] || { echo "$NEW: $path is $got, expected $new"; exit 5; }
done < "$EXP"
smoke() { docker run --rm --network none -v "$D/smoke.py:/tmp/smoke.py:ro" -w /tmp -e PYTHONPATH=/app --entrypoint python3 "$1" /tmp/smoke.py 2>&1 | grep -v WARNING | tail -1; }
out="$(smoke "$NEW" || true)"; [[ "$out" == SMOKE-OK* ]] || { echo "smoke failed on $NEW: $out"; exit 6; }
old="$(smoke "$IMG" || true)"; [[ "$old" != SMOKE-OK* ]] || { echo "smoke passes on the old image too"; exit 7; }
echo "base=$IMG flat=$(docker image inspect -f '{{.Id}}' "$FLAT") layers=$(docker image inspect -f '{{len .RootFS.Layers}}' "$NEW") new=$NEW $(docker image inspect -f '{{.Id}}' "$NEW") smoke=[$out] old=[${old:0:60}]"
