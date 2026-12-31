#!/usr/bin/env python3
"""Before a release tag: is the GitHub mirror of a package byte-for-byte what the monorepo's sync would publish?

    .venv/bin/python scripts/check_release_mirror.py histor|warden|argus|esim-kit|dioscuri|domain-kit|mcp-token-cost|create-aimarket-agent [REF] [--allow-version-mismatch]

Run it in a checkout of the monorepo whose HEAD is main and whose package folder has no uncommitted change. REF is
the mirror's branch or tag to compare (default main). Nothing is written to GitHub: the mirror is cloned read-only
over https, without a token.

The tree the sync would publish is built offline by scripts/audit_satellite_exports.py, which runs
mirror_satellites.sh's own layout functions (LICENSE, README badges, community files, rsync exclusions). Every file
of that tree that git tracks must be in the mirror with the same bytes, and the mirror may hold nothing else, except
the files the sync deliberately keeps from the mirror's own tip (KEPT_FROM_MIRROR). Files of the built tree that git
does not track (coverage reports, test output left in the working folder) are listed but not counted.

It also checks that the release-gate copies in <package>/.github/release-gate/ equal scripts/check_release_names.py,
verify_distribution_secrets.py and verify_structured_secrets.py, and that the package version equals REF when REF is
a tag vX.Y.Z.

Exit 0 when the tag may be pushed (or, for a tag already pushed, when its tree is what main holds), 1 otherwise, with
every difference listed. Why: GitHub Actions builds the published package from the mirror, and npm's provenance and
PyPI's attestations then vouch for the mirror's commit. That is worth something only while the mirror is the code we
reviewed, so a release whose mirror drifted from main is stopped before the tag, not after.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PACKAGES = {
    "histor": {"repo": "alexar76/histor", "version": ("pyproject", "histor/pyproject.toml")},
    "warden": {"repo": "alexar76/warden", "version": ("npm", "warden/package.json")},
    "argus": {"repo": "alexar76/argus", "version": ("npm", "argus/package.json")},
    "esim-kit": {"repo": "alexar76/esim-operator-kit", "version": ("npm", "esim-kit/rails/package.json")},
    "dioscuri": {"repo": "alexar76/dioscuri", "version": ("npm", "dioscuri/package.json")},
    "domain-kit": {"repo": "alexar76/domain-operator-kit", "version": ("npm", "domain-kit/package.json")},
    "mcp-token-cost": {"repo": "alexar76/mcp-token-cost", "version": ("npm", "mcp-token-cost/package.json")},
    "create-aimarket-agent": {
        "repo": "alexar76/create-aimarket-agent",
        "version": ("npm", "create-aimarket-agent/npm/package.json"),
    },
}
GATE_FILES = ("check_release_names.py", "verify_distribution_secrets.py", "verify_structured_secrets.py")
# Files the sync keeps from the mirror's own tip instead of the monorepo (mirror_satellites.sh): GH_PAT cannot
# edit Actions YAML, so WARDEN's registry workflow is restored from the live tip on every sync.
KEPT_FROM_MIRROR = {"warden": {".github/workflows/publish-mcp-registry.yml"}}


def git(*args: str, cwd: Path = ROOT) -> str:
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout


def sha256(path: Path) -> str:
    # Not hashlib.file_digest: the Mac's own python3 is 3.9.
    return hashlib.sha256(path.read_bytes()).hexdigest()


def venv_python(root: Path = ROOT) -> Path:
    """The export needs the repository's environment. A clean copy (git worktree) has none: use the main checkout's."""
    common = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=root).strip())
    for base in (root, common.parent):
        python = base / ".venv" / "bin" / "python"
        if python.is_file():
            return python
    raise SystemExit(f"no .venv in {root} or {common.parent}: the export needs the repository's Python environment")


def version(package: str) -> str:
    kind, path = PACKAGES[package]["version"]
    text = (ROOT / path).read_text()
    if kind == "npm":
        return json.loads(text)["version"]
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    if not match:
        raise SystemExit(f"no version in {path}")
    return match.group(1)


def built_tree(package: str, work: Path) -> dict[str, str]:
    out = work / "audit"
    python = venv_python()
    env = {**os.environ, "PATH": f"{python.parent}{os.pathsep}{os.environ.get('PATH', '')}"}
    run = subprocess.run([str(python), str(ROOT / "scripts/audit_satellite_exports.py"), "--satellite", package,
                          "--output", str(out), "--jobs", "1"], env=env, capture_output=True, text=True)
    report = json.loads((out / "report.json").read_text()) if (out / "report.json").is_file() else {}
    row = (report.get("results") or [{}])[0]
    if run.returncode or row.get("status") != "passed":
        raise SystemExit(f"the offline export of {package} did not pass ({row.get('status')}); see {out}/{package}")
    return {m["path"]: m.get("sha256") or "symlink:" + m.get("symlink", "")
            for m in json.loads((out / package / "manifest.json").read_text())}


def mirror_tree(package: str, ref: str, work: Path) -> tuple[str, dict[str, str]]:
    clone = work / "mirror"
    url = f"https://github.com/{PACKAGES[package]['repo']}.git"
    subprocess.run(["git", "clone", "--quiet", "--depth", "1", "--branch", ref, url, str(clone)], check=True,
                   env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    files = {}
    for parent, dirs, names in os.walk(clone, followlinks=False):
        dirs[:] = [d for d in dirs if d != ".git"]
        for name in names:
            path = Path(parent) / name
            rel = path.relative_to(clone).as_posix()
            files[rel] = "symlink:" + os.readlink(path) if path.is_symlink() else sha256(path)
    return git("rev-parse", "HEAD", cwd=clone).strip(), files


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("package", choices=sorted(PACKAGES))
    ap.add_argument("ref", nargs="?", default="main", help="mirror branch or tag (default main)")
    ap.add_argument("--allow-version-mismatch", action="store_true")
    args = ap.parse_args(argv)
    pkg = args.package

    if git("rev-parse", "HEAD").strip() != git("rev-parse", "main").strip():
        raise SystemExit("run this in a checkout whose HEAD is main: the export reads the working folder")
    if git("status", "--porcelain", "--untracked-files=no", "--", pkg, "scripts").strip():
        raise SystemExit(f"{pkg}/ or scripts/ has uncommitted changes: the export would not be main's code")

    problems: list[str] = []
    for name in GATE_FILES:
        mine, copy = ROOT / "scripts" / name, ROOT / pkg / ".github" / "release-gate" / name
        if not copy.is_file() or mine.read_bytes() != copy.read_bytes():
            problems.append(f"{pkg}/.github/release-gate/{name} is not scripts/{name}: copy it again")
    have = version(pkg)
    if args.ref.startswith("v") and args.ref != f"v{have}" and not args.allow_version_mismatch:
        problems.append(f"tag {args.ref} but {pkg} is version {have} on main")

    tracked = {p[len(pkg) + 1:] for p in git("ls-files", "--", pkg).splitlines()}
    with tempfile.TemporaryDirectory(prefix="release-mirror-") as tmp:
        built = built_tree(pkg, Path(tmp))
        commit, mirror = mirror_tree(pkg, args.ref, Path(tmp))

    kept = KEPT_FROM_MIRROR.get(pkg, set())
    # A file the exporter writes itself (LICENSE, community files) is not in git under the package but is published;
    # only files that are neither tracked nor in the mirror are working-folder leftovers.
    leftovers = sorted(p for p in built.keys() - mirror.keys() if p not in tracked)
    differ = sorted(p for p in built.keys() & mirror.keys() if built[p] != mirror[p] and p not in kept)
    missing = sorted(p for p in built.keys() - mirror.keys() if p in tracked)
    extra = sorted(mirror.keys() - built.keys() - kept)
    for label, paths in (("differs", differ), ("missing in the mirror", missing), ("only in the mirror", extra)):
        problems += [f"{label}: {p}" for p in paths]

    digest = hashlib.sha256("".join(f"{p}\0{built[p]}\n" for p in sorted(built)).encode()).hexdigest()
    print(f"{pkg} {have}: mirror {PACKAGES[pkg]['repo']}@{args.ref} = {commit[:12]}, "
          f"monorepo main = {git('rev-parse', 'HEAD').strip()[:12]}, {len(built)} files built, "
          f"export digest {digest[:16]}")
    if leftovers:
        print(f"not counted: {len(leftovers)} untracked file(s) in the working folder, e.g. {leftovers[0]}")
    if problems:
        print(f"NOT READY: {len(problems)} problem(s)", file=sys.stderr)
        for line in problems[:200]:
            print(f"  {line}", file=sys.stderr)
        return 1
    print("READY: the mirror is what the monorepo's main would publish")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
