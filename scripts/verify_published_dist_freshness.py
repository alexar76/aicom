#!/usr/bin/env python3
"""Is what we publish the code we have?

A distribution whose tree has moved on while its version string stayed put is worse than
an unpublished one: `pip install <name>==<same version>` serves an older codebase, so
every fix in the tree is unreachable and the docs describe behaviour that does not exist
in what people install. Nineteen distributions were in that state at once — aimarket-hub
(3.2.1, 42 files), skopos-fleet (0.1.5, 27), aimarket-metis (0.2.0, 14),
aimarket-bridges (0.1.0, whose whole `agent_framework` adapter and its `[agent-framework]`
extra were unreachable while five landing pages told people to install it) — because
nothing compared the two.

What this does: for every first-party pyproject.toml, read the declared name and version,
fetch that exact version's wheel from PyPI, and compare every file its packages ship (code
and data: pages, translations, templates) byte for byte against the tree. A difference at
the same version is a release blocker.

Usage:
    python3 scripts/verify_published_dist_freshness.py            # all first-party dists
    python3 scripts/verify_published_dist_freshness.py atlas gaia # only these trees
    python3 scripts/verify_published_dist_freshness.py --json     # machine-readable

Second check, same run: two distributions must not install the same TOP-LEVEL import
name. Three of them shipped `mcp_stdio_server` once, and with two installed the module in
site-packages belonged to whichever won the install — the header of
`plugins/aimarket-oracle-gateway/pyproject.toml` still carries that post-mortem. Ten
`*-course` distributions currently ship ten DIFFERENT `courselib` packages, so installing
two courses into one environment silently replaces one course's library with another's.

Exit code 1 if any distribution diverges at its published version, or if two PUBLISHED
distributions collide on an import name. A collision between distributions that are not
on PyPI yet is a pre-publication blocker: it is listed, loudly, but does not fail the run,
because nothing is broken for anyone until the second one is published. Needs network; a
distribution that is not on PyPI, or whose tree version is unpublished, is reported and
does NOT fail the run — the point is drift at an identical version, not release status.
Exit code 2 if no first-party pyproject.toml was found at all: that is broken discovery,
never a pass.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP_PARTS = ("node_modules", ".upstreams", ".venv", "venv", ".git", ".claude", ".kilo",
              "site-packages", ".cache", "uv-cache", "build", "dist", "output")
_NAME = re.compile(r'^\s*name\s*=\s*"([^"]+)"', re.M)
_VERSION = re.compile(r'^\s*version\s*=\s*"([^"]+)"', re.M)
TIMEOUT = 40

GREEN, RED, YELLOW, DIM, OFF = "\033[32m", "\033[31m", "\033[33m", "\033[2m", "\033[0m"


def _first_party_pyprojects() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "*pyproject.toml"],
        cwd=ROOT, capture_output=True, text=True
    )
    paths = []
    for rel in out.stdout.split():
        # Tracked release-source snapshots remain useful evidence, but they are
        # not another first-party project. Judge only the path BELOW this root:
        # an artifacts/ ancestor of the checkout must not hide its real sources.
        if Path(rel).parts[0] == "artifacts":
            continue
        # Judged on the path BELOW the repo root, never the absolute one. Agent sessions
        # work in checkouts under `.claude/worktrees/<name>/`; testing the absolute parts
        # skipped every pyproject there, so the run printed an empty table and exited 0 —
        # a clean bill of health for every distribution in the tree, none of them looked at.
        if any(part in SKIP_PARTS for part in Path(rel).parts):
            continue
        # `.tmp*/` is where sessions unpack copies (an audit put every mirror under
        # .tmp/audit-20261128/sources/). Git ignores it; a copy added by force is still a copy.
        if any(part.startswith(".tmp") for part in Path(rel).parts[:-1]):
            continue
        if (ROOT / rel).is_file():
            paths.append(ROOT / rel)
    return sorted(set(paths))


def _declared(proj: Path) -> tuple[str, str] | None:
    text = proj.read_text(encoding="utf-8", errors="replace")
    name, version = _NAME.search(text), _VERSION.search(text)
    if not (name and version):
        return None
    if name.group(1).startswith("__"):  # cookiecutter-style template
        return None
    return name.group(1), version.group(1)


def _pypi(name: str) -> dict | None:
    try:
        with urllib.request.urlopen(f"https://pypi.org/pypi/{name}/json", timeout=TIMEOUT) as r:
            return json.load(r)
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, json.JSONDecodeError):
        return None


def _wheel(url: str) -> zipfile.ZipFile | None:
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as r:
            return zipfile.ZipFile(io.BytesIO(r.read()))
    except Exception:
        return None


def _source_roots(proj: Path) -> list[Path]:
    """Where the importable packages sit: next to pyproject.toml, or under src/ (src layout).

    Looking only next to pyproject.toml skipped every src-layout distribution without a word:
    attested-memory 0.1.0 differed from its tree in two files, the gate reported nothing, and the
    upload of the same version reached PyPI and came back "400 Bad Request" (2026-11-03).
    """
    return [r for r in (proj.parent, proj.parent / "src") if r.is_dir()]


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _compare(proj: Path, wheel: zipfile.ZipFile) -> list[str]:
    """Files the wheel ships that differ from, or are missing against, the tree.

    Package data is compared too, not only `.py`. Until 2026-11-03 a change to a page, a
    translation or a template read as "identical": two hub page fixes made after aimarket-hub
    3.17.0 was published were invisible here, and only a byte compare of the built wheel found them.
    """
    shipped = [n for n in wheel.namelist() if not n.endswith("/")]
    shipped_tops = {n.split("/")[0] for n in shipped if n.endswith(".py")}
    diff: list[str] = []
    for top in sorted(shipped_tops):
        root = next((r for r in _source_roots(proj) if (r / top).is_dir()), None)
        if root is None:
            continue
        for py in sorted((root / top).rglob("*.py")):
            rel = py.relative_to(root).as_posix()
            # Tests are not part of every wheel; comparing them invents differences.
            if rel.startswith("tests/") or "/tests/" in f"/{rel}":
                continue
            try:
                published = wheel.read(rel)
            except KeyError:
                diff.append(f"+ {rel}  (in the tree, absent from the published wheel)")
                continue
            if _sha256(published) != _sha256(py.read_bytes()):
                diff.append(f"~ {rel}")
        # Data the wheel ships under this package. Only what was published is compared: a data
        # file in the tree may be left out of the wheel on purpose, and nothing here reads the
        # build configuration that decides which.
        for name in sorted(n for n in shipped if n.startswith(f"{top}/") and not n.endswith((".py", ".pyc"))):
            source = root / name
            note = ""
            if not source.is_file():
                # A build step may copy in an authored file kept beside pyproject.toml:
                # aimarket-hub's setup.py bundles terminal-home.html and its i18n files
                # into aimarket_hub/static/ui/, which git does not track.
                source = proj.parent / Path(name).name
                note = f"  (against {Path(name).name} beside pyproject.toml, bundled at build)"
                if not source.is_file():
                    continue  # generated at build time: nothing in the tree to compare with
            if _sha256(wheel.read(name)) != _sha256(source.read_bytes()):
                diff.append(f"~ {name}{note}")
    return diff


def _import_names(proj: Path) -> set[str]:
    """Top-level importable packages this distribution would install."""
    return {
        d.name
        for root in _source_roots(proj)
        for d in root.iterdir()
        # Only the child's own name: its parents already passed _first_party_pyprojects(),
        # and the absolute parts include wherever the checkout happens to live.
        if d.is_dir() and (d / "__init__.py").is_file() and d.name != "tests"
        and d.name not in SKIP_PARTS
    }


def _collisions(rows: list[dict]) -> dict[str, list[dict]]:
    owners: dict[str, list[dict]] = {}
    for r in rows:
        for name in r.get("imports", ()):
            owners.setdefault(name, []).append(r)
    return {
        name: rs for name, rs in owners.items()
        if len({r["dist"] for r in rs}) > 1
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("trees", nargs="*", help="limit to these top-level trees (e.g. atlas gaia)")
    ap.add_argument("--json", action="store_true", help="emit findings as JSON")
    args = ap.parse_args(argv)

    projects = _first_party_pyprojects()
    if not projects:
        # The monorepo always has pyprojects; finding none means discovery is broken, and
        # an empty table followed by "every published distribution matches" is a lie.
        print(f"{RED}No first-party pyproject.toml found under {ROOT} — nothing was checked.{OFF}",
              file=sys.stderr)
        return 2

    rows = []
    for proj in projects:
        rel = proj.relative_to(ROOT).as_posix()
        if args.trees and not any(rel == t or rel.startswith(t.rstrip("/") + "/") for t in args.trees):
            continue
        declared = _declared(proj)
        if not declared:
            continue
        name, version = declared
        meta = _pypi(name)
        if meta is None:
            rows.append({"dist": name, "tree": rel, "version": version, "state": "not-on-pypi", "diff": [], "imports": sorted(_import_names(proj))})
            continue
        latest = meta["info"]["version"]
        files = meta["releases"].get(version) or []
        wheels = [f for f in files if f["filename"].endswith(".whl")]
        if not files:
            rows.append({"dist": name, "tree": rel, "version": version, "latest": latest,
                         "state": "tree-ahead", "diff": [], "imports": sorted(_import_names(proj))})
            continue
        if not wheels:
            rows.append({"dist": name, "tree": rel, "version": version, "latest": latest,
                         "state": "sdist-only", "diff": [], "imports": sorted(_import_names(proj))})
            continue
        wheel = _wheel(wheels[0]["url"])
        if wheel is None:
            rows.append({"dist": name, "tree": rel, "version": version, "latest": latest,
                         "state": "wheel-unreachable", "diff": [], "imports": sorted(_import_names(proj))})
            continue
        diff = _compare(proj, wheel)
        rows.append({"dist": name, "tree": rel, "version": version, "latest": latest,
                     "state": "diverged" if diff else "identical", "diff": diff,
                     "imports": sorted(_import_names(proj))})

    diverged = [r for r in rows if r["state"] == "diverged"]
    collisions = _collisions(rows)
    published_collisions = {
        n: rs for n, rs in collisions.items()
        if sum(1 for r in rs if r["state"] != "not-on-pypi") > 1
    }

    if args.json:
        print(json.dumps({
            "rows": rows,
            "diverged": len(diverged),
            "import_name_collisions": {n: [r["dist"] for r in rs] for n, rs in collisions.items()},
            "published_collisions": sorted(published_collisions),
        }, indent=2))
        return 1 if (diverged or published_collisions) else 0

    print(f"{'distribution':32} {'version':10} state")
    for r in sorted(rows, key=lambda r: (r["state"] != "diverged", r["dist"])):
        colour = {"diverged": RED, "identical": GREEN}.get(r["state"], DIM)
        note = r["state"]
        if r["state"] == "diverged":
            note = f"DIVERGED — {len(r['diff'])} shipped file(s) differ at this exact version"
        elif r["state"] == "tree-ahead":
            note = f"tree ahead of PyPI (latest {r.get('latest')}) — unpublished, fine"
        print(f"{colour}{r['dist']:32} {r['version']:10} {note}{OFF}")
        for line in r["diff"][:8]:
            print(f"{DIM}{'':44}{line}{OFF}")
        if len(r["diff"]) > 8:
            print(f"{DIM}{'':44}… and {len(r['diff']) - 8} more{OFF}")

    if collisions:
        print("\nImport-name collisions across distributions:")
        for name, rs in sorted(collisions.items()):
            live = [r for r in rs if r["state"] != "not-on-pypi"]
            colour = RED if len(live) > 1 else YELLOW
            tag = "PUBLISHED COLLISION" if len(live) > 1 else "pre-publication blocker"
            print(f"  {colour}{name:24} {tag}{OFF}")
            for r in sorted(rs, key=lambda r: r["dist"]):
                where = "on PyPI" if r["state"] != "not-on-pypi" else "unpublished"
                print(f"{DIM}      {r['dist']:34} {r['tree']:46} {where}{OFF}")

    failed = bool(diverged or published_collisions)
    if diverged:
        print(f"\n{RED}{len(diverged)} distribution(s) diverged from their published version.{OFF}")
        print("Bump the version in each pyproject.toml (and any plugin class `version`")
        print("attribute that must match) before the next publish, or the fix stays unreachable.")
    if published_collisions:
        print(f"\n{RED}{len(published_collisions)} import name(s) are claimed by more than one "
              f"PUBLISHED distribution.{OFF} Installing both leaves whichever won the install.")
    if not failed:
        print(f"\n{GREEN}Every published distribution matches its tree.{OFF}")
        if collisions:
            print(f"{YELLOW}Rename before publishing the colliding names above.{OFF}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
