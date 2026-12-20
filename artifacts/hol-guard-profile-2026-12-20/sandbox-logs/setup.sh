set -u
cd /work
python3 -m venv /work/venv && /work/venv/bin/pip install --no-input --disable-pip-version-check 'hol-guard==3.63.0a170' pytest jsonschema > /work/pip.log 2>&1; echo "pip exit=$?"; tail -2 /work/pip.log | cut -c1-200
/work/venv/bin/hol-guard --version 2>&1 | head -1
mkdir -p /work/repo && cd /work/repo && python3 - <<'PY'
import urllib.request, tarfile, io
sha = "2b16de4c10d7172fc5e70ac5be786fb76432a88a"
b = urllib.request.urlopen("https://codeload.github.com/hashgraph-online/hol-guard/tar.gz/" + sha, timeout=300).read()
print("tarball bytes", len(b))
tarfile.open(fileobj=io.BytesIO(b)).extractall("/work/repo", filter="data")
PY
ls /work/repo | head -3; du -sh /work/repo /work/venv | cut -c1-60
ls /work/repo/hol-guard-2b16de4c10d7172fc5e70ac5be786fb76432a88a/contributions/mcp-servers | wc -l; ls -d /work/repo/hol-guard-2b16de4c10d7172fc5e70ac5be786fb76432a88a/contributions/authoring/mcp.* | wc -l
