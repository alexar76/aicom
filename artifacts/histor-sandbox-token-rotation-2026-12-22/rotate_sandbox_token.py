"""rotate_sandbox_token.py FILE... — read a new HISTOR_SANDBOX_TOKEN (64 hex) from stdin and put it on the one
HISTOR_SANDBOX_TOKEN= line of each FILE in place (mode and owner kept), after a copy FILE.pre-rotate-20261222.
--snapshot PATH: instead, read `docker inspect` env lines of histor-histor-1 from FILE and write them to PATH (0600)
with the token replaced. Prints only the first 8 hex of the new token's sha256."""
import hashlib, os, re, shutil, sys
new = sys.stdin.read().strip()
assert re.fullmatch(r"[0-9a-f]{64}", new), "token shape"
fp = hashlib.sha256(new.encode()).hexdigest()[:8]
args = sys.argv[1:]
def swap(lines):
    idx = [i for i, l in enumerate(lines) if l.startswith("HISTOR_SANDBOX_TOKEN=")]
    assert len(idx) == 1, "not exactly one token line"
    lines[idx[0]] = "HISTOR_SANDBOX_TOKEN=" + new
    return lines
if args and args[0] == "--snapshot":
    src, dst = args[1], args[2]
    lines = [l for l in open(src).read().split("\n") if l]
    fd = os.open(dst, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as h:
        h.write("\n".join(swap(lines)) + "\n")
    print(dst, "fp", fp)
    sys.exit()
for f in args:
    lines = open(f).read().split("\n")
    swap(list(lines))
    shutil.copy2(f, f + ".pre-rotate-20261222")
    with open(f, "r+") as h:
        h.seek(0); h.write("\n".join(swap(lines))); h.truncate()
    st = os.stat(f)
    print(f, "fp", fp, oct(st.st_mode & 0o777), st.st_uid, st.st_gid)
