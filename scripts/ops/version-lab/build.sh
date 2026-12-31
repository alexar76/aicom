#!/usr/bin/env bash
# One file to carry to the laptop: version-lab-setup.sh with the kit and HISTOR's sandbox folder inside.
#   ./build.sh OUT.sh
set -euo pipefail
cd "$(dirname "$0")"
OUT="$1"; T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/kit/sandbox/images"
cp setup.sh lab.py "$T/kit/"
cp studies/observer.py "$T/kit/"
cp ../../../histor/sandbox/{install.sh,histor_observe.py,histor_sink.py,histor-firewall.sh,histor_fetch_firewall.py,histor-fetch-firewall.service,histor-fetch-firewall.timer,histor-sandbox.service,sandbox_images.sh,sandbox_reap.sh} "$T/kit/sandbox/"
cp ../../../histor/sandbox/images/*.Dockerfile "$T/kit/sandbox/images/"
# Docker 29.1 (Ubuntu's package) lists an empty IPRange in the network's description, Docker 29.9 on HISTOR's hosts does
# not; the kit's copy compares the filled-in fields only. The hosts' own file stays as it is.
python3 - "$T/kit/sandbox/histor-firewall.sh" <<'PY'
import sys
p = sys.argv[1]
s = open(p).read()
old = "assert network['IPAM']['Config'] == ["
assert s.count(old) == 1
open(p, "w").write(s.replace(old, "assert [{k: v for k, v in c.items() if v} for c in network['IPAM']['Config']] == ["))
PY
# The studies need two things HISTOR's images do not have: a clock that can be set for one program (libfaketime, loaded
# only by the clock study), and a pip that can look at PyPI as it was on a day.
python3 - "$T/kit/sandbox/images" <<'PY'
import pathlib, sys
clock = "RUN apt-get update && apt-get install -y --no-install-recommends libfaketime && rm -rf /var/lib/apt/lists/* \\\n && ln -s /usr/lib/*/faketime/libfaketimeMT.so.1 /usr/local/lib/libfaketime.so\n"
for name, more in (("node", ""), ("python", "RUN pip install --no-cache-dir --disable-pip-version-check pip==26.3.1\n")):
    p = pathlib.Path(sys.argv[1]) / f"{name}.Dockerfile"
    s = p.read_text()
    assert s.count("\nLABEL ") == 1
    p.write_text(s.replace("\nLABEL ", "\n" + clock + more + "LABEL "))
PY
COPYFILE_DISABLE=1 tar -C "$T" --no-xattrs -czf "$T/kit.tgz" kit
SUM="$(shasum -a 256 "$T/kit.tgz" | cut -d' ' -f1)"
{
  cat <<HEAD
#!/usr/bin/env bash
# Version lab: package sandboxes for one study, in a throw-away Ubuntu 24.04 virtual machine.
#   sudo bash version-lab-setup.sh
# The kit is packed below; it is unpacked to /opt/version-lab, checked and started. Built from the monorepo,
# scripts/ops/version-lab, commit $(git rev-parse --short HEAD).
set -euo pipefail
[ "\$(id -u)" -eq 0 ] || { echo "run it with sudo" >&2; exit 1; }
rm -rf /opt/version-lab; mkdir -p /opt/version-lab
sed '1,/^__KIT__\$/d' "\$0" | base64 -d > /opt/version-lab/kit.tgz
echo "$SUM  /opt/version-lab/kit.tgz" | sha256sum -c --quiet || { echo "the file was damaged on the way; copy it again" >&2; exit 1; }
tar -C /opt/version-lab --strip-components=1 -xzf /opt/version-lab/kit.tgz
exec bash /opt/version-lab/setup.sh
__KIT__
HEAD
  base64 < "$T/kit.tgz"
} > "$OUT"
chmod +x "$OUT"
echo "$OUT: $(($(wc -c < "$OUT") / 1024)) KB"
