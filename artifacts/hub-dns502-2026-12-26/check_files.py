"""check_files.py before|after EXPECT SUMS — compare `sha256sum` output with expect.txt ("path  allowed before  after")."""
import sys
mode, expect, sums = sys.argv[1:]
got = {}
for line in open(sums):
    if line.strip():
        digest, path = line.split(None, 1)
        got[path.strip().lstrip("*").split("aimarket_hub/", 1)[-1]] = digest
bad = 0
rows = [line.split() for line in open(expect)]
for path, before, after in rows:
    have = got.get(path.split("aimarket_hub/", 1)[-1], "absent")
    allowed = before.split(",") if mode == "before" else [after]
    if not any(have.startswith(a) for a in allowed):
        print(f"{path} is {have[:16]}, not {' or '.join(a[:16] for a in allowed)}")
        bad += 1
print(f"{mode}: {len(rows)} files, {bad} wrong")
sys.exit(3 if bad else 0)
