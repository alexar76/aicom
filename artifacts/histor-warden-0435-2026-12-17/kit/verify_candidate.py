"""Candidate vs the live base image: only the scanner's WARDEN paths may differ. Streams both filesystems."""
import hashlib, json, subprocess, sys, tarfile
BASE, CAND, WANT = sys.argv[1], sys.argv[2], sys.argv[3]
def export(image):
    cid = subprocess.check_output(["docker", "create", "--network", "none", image], text=True).strip()
    files, keep = {}, {}
    try:
        p = subprocess.Popen(["docker", "export", cid], stdout=subprocess.PIPE)
        with tarfile.open(fileobj=p.stdout, mode="r|") as t:
            for m in t:
                if m.isfile():
                    data = t.extractfile(m).read()
                    files[m.name] = hashlib.sha256(data).hexdigest()
                    if m.name.startswith("app/scanner/node_modules/@aimarket/warden/dist/") or m.name.endswith("warden/package.json"):
                        keep[m.name] = data
                elif m.issym() or m.islnk():
                    files[m.name] = "link:" + m.linkname
        p.wait()
    finally:
        subprocess.run(["docker", "rm", "-v", cid], capture_output=True)
    return files, keep
b, _ = export(BASE)
c, keep = export(CAND)
ALLOWED = ("app/scanner/node_modules/", "app/scanner/vendor/", "opt/warden-source/src/")
ALLOWED_FILES = {"app/scanner/package.json", "app/scanner/package-lock.json"}
def outside(names): return sorted(n for n in names if not n.startswith(ALLOWED) and n not in ALLOWED_FILES)
only_b, only_c = outside(set(b) - set(c)), outside(set(c) - set(b))
differ = outside(k for k in set(b) & set(c) if b[k] != c[k])
print("files base", len(b), "candidate", len(c))
print("outside the scanner paths: only base", only_b[:10], "only candidate", only_c[:10], "differ", differ[:10])
inside = sorted(k for k in set(b) | set(c) if b.get(k) != c.get(k) and (k.startswith(ALLOWED) or k in ALLOWED_FILES))
print("changed inside the allowed paths:", len(inside), "of which outside node_modules/@aimarket/warden and /opt/warden-source:",
      [k for k in inside if not k.startswith(("app/scanner/node_modules/@aimarket/warden/", "opt/warden-source/src/"))])
if only_b or only_c or differ:
    raise SystemExit("unexpected filesystem delta outside the scanner paths")
W = "app/scanner/node_modules/@aimarket/warden/"
h = hashlib.sha256()
dist = sorted(n for n in keep if n.startswith(W + "dist/") and n.count("/") == 6 and n.endswith(".js"))
for n in dist:
    h.update(n.rsplit("/", 1)[1].encode() + b"\0" + keep[n] + b"\0")
pkg = json.loads(keep[W + "package.json"])
print("candidate warden", pkg["version"], "dist js", len(dist), "buildDigest", h.hexdigest())
print("source files", sum(1 for n in c if n.startswith("opt/warden-source/src/")))
if h.hexdigest() != WANT or pkg["version"] != "0.43.5":
    raise SystemExit("buildDigest mismatch, want " + WANT)
print("VERIFY-OK")
