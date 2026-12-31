#!/usr/bin/env bash
# sync_tree.sh — copy the hub package files that differ between 3.29.0 as rolled on 30 December (BASE, its code commit: all
# seven hubs equal it or a later commit) and this checkout into tree/ and write expect.txt: "path  sha256 allowed before (comma
# list)  sha256 after". No plugin file changes in 3.29.1.
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; R="$(cd "$D/../.." && pwd)"; BASE="${BASE:-65bb3294e}"
rm -rf "$D/tree"
[ -z "$(git -C "$R" diff --diff-filter=DR --name-only "$BASE" HEAD -- aimarket-hub/aimarket_hub)" ] || { echo "a file was removed or renamed"; exit 1; }
python3 - "$D" "$R" "$BASE" <<'PY'
import hashlib, os, subprocess, sys
D, R, BASE = sys.argv[1:]
EXTRA = {}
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
print(len(rows), "files")
PY
