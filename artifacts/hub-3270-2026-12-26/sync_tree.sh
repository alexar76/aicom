#!/usr/bin/env bash
# sync_tree.sh — copy every package file that differs between hub 3.26.9's sources (BASE) and this checkout into tree/
# and write expect.txt: "path  sha256 allowed before (comma list)  sha256 after". The hubs are not alike before this
# roll (modelmarket.dev runs the retention files, MOMUS's copy has no slow-DNS fix), so every version a file had in
# main between BASE and HEAD is allowed before, the final one included (six hubs already run the slow-DNS files);
# a file that is new is "absent".
set -euo pipefail
D="$(cd "$(dirname "$0")" && pwd)"; R="$(cd "$D/../.." && pwd)"; BASE="${BASE:-41a8cde12}"
rm -rf "$D/tree"
[ -z "$(git -C "$R" diff --diff-filter=DR --name-only "$BASE" HEAD -- aimarket-hub/aimarket_hub)" ] || { echo "a file was removed or renamed"; exit 1; }
python3 - "$D" "$R" "$BASE" <<'PY'
import hashlib, os, subprocess, sys
D, R, BASE = sys.argv[1:]
git = lambda *a: subprocess.run(["git", "-C", R, *a], capture_output=True)
rows = []
for f in git("diff", "--name-only", BASE, "HEAD", "--", "aimarket-hub/aimarket_hub").stdout.decode().split():
    p = "app/" + f[len("aimarket-hub/"):]
    data = git("show", "HEAD:" + f).stdout
    os.makedirs(os.path.dirname(os.path.join(D, "tree", p)), exist_ok=True)
    with open(os.path.join(D, "tree", p), "wb") as out:
        out.write(data)
    os.chmod(os.path.join(D, "tree", p), 0o644)
    new = hashlib.sha256(data).hexdigest()
    before = []
    revs = [BASE] + git("rev-list", "--reverse", BASE + "..HEAD", "--", f).stdout.decode().split()
    for rev in revs:
        shown = git("show", rev + ":" + f)
        digest = hashlib.sha256(shown.stdout).hexdigest() if shown.returncode == 0 else "absent"
        if digest not in before:
            before.append(digest)
    rows.append("%s %s %s" % (p, ",".join(before), new))
open(os.path.join(D, "expect.txt"), "w").write("\n".join(rows) + "\n")
print(len(rows), "files")
PY
