#!/usr/bin/env bash
# sync_tree.sh — copy the hub package files that differ between 3.27.0's sources (BASE) and this checkout into tree/ and write
# expect.txt: "path  sha256 allowed before (comma list)  sha256 after"; the same for aimarket-tee's plugin.py in tree-plugin/ and
# expect-plugin.txt. landing.py is allowed in one more earlier version: five hubs still ran fad06d806's (the later one only
# added the eSIM links, shown on modelmarket.dev alone). A file that is new is "absent".
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; R="$(cd "$D/../.." && pwd)"; BASE="${BASE:-8784b9fd6}"
rm -rf "$D/tree" "$D/tree-plugin"
[ -z "$(git -C "$R" diff --diff-filter=DR --name-only "$BASE" HEAD -- aimarket-hub/aimarket_hub)" ] || { echo "a file was removed or renamed"; exit 1; }
python3 - "$D" "$R" "$BASE" <<'PY'
import hashlib, os, subprocess, sys
D, R, BASE = sys.argv[1:]
EXTRA = {"aimarket-hub/aimarket_hub/landing.py": ["fad06d806"]}
PLUGIN = "plugins/aimarket-tee/aimarket_tee/plugin.py"
git = lambda *a: subprocess.run(["git", "-C", R, *a], capture_output=True)
def row(f, tree, p):
    data = git("show", "HEAD:" + f).stdout
    os.makedirs(os.path.dirname(os.path.join(D, tree, p)), exist_ok=True)
    with open(os.path.join(D, tree, p), "wb") as out:
        out.write(data)
    os.chmod(os.path.join(D, tree, p), 0o644)
    before = []
    revs = [BASE] + EXTRA.get(f, []) + git("rev-list", "--reverse", BASE + "..HEAD", "--", f).stdout.decode().split()
    for rev in revs:
        shown = git("show", rev + ":" + f)
        digest = hashlib.sha256(shown.stdout).hexdigest() if shown.returncode == 0 else "absent"
        if digest not in before:
            before.append(digest)
    return "%s %s %s" % (p, ",".join(before), hashlib.sha256(data).hexdigest())
files = git("diff", "--name-only", BASE, "HEAD", "--", "aimarket-hub/aimarket_hub").stdout.decode().split()
rows = [row(f, "tree", "app/" + f[len("aimarket-hub/"):]) for f in files]
open(os.path.join(D, "expect.txt"), "w").write("\n".join(rows) + "\n")
open(os.path.join(D, "expect-plugin.txt"), "w").write(
    row(PLUGIN, "tree-plugin", "usr/local/lib/python3.12/site-packages/aimarket_tee/plugin.py") + "\n")
print(len(rows), "files and the plugin")
PY
