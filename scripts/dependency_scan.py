#!/usr/bin/env python3
"""Vulnerability scan of EVERY dependency manifest in the monorepo.

    python3 scripts/dependency_scan.py                 # whole tree, fail on high+
    python3 scripts/dependency_scan.py aimarket-hub    # one subtree
    python3 scripts/dependency_scan.py --level critical
    python3 scripts/dependency_scan.py --json out.json

Why this exists
---------------
A miner was dropped into a production Next.js container through an unauthenticated RCE.
Two scanners were already running and neither could have caught it:

  * Dependabot used to watch only five directories.
  * The npm-audit job used to audit only `web/frontend` and the TypeScript SDK.

Dependabot now covers nested npm manifests, and npm-dependency-audit.yml audits
every committed npm lockfile daily, including dev dependencies. This OSV scanner
also covers pinned dependencies in the other ecosystems listed below.

So it queries OSV.dev directly from the lockfiles instead of running `npm audit` per
project: no install step, no network of node_modules, transitive versions included,
and the same database GitHub advisories come from. Findings are deduplicated by
(ecosystem, package, version), so 66 lockfiles cost a few hundred queries, not tens
of thousands.

It answers "is the SOURCE vulnerable". It deliberately does NOT answer "is what is
RUNNING vulnerable" — that is the gap that let the miner stay up, because the repo
said 15.5.7 while the container ran 15.5.4. See scripts/deployed_versions.py.

A bare run includes every first-party subtree, including independently released products.
Pinned upstream checkouts under .upstreams are skipped unless scanned explicitly.

It reads npm lockfiles/exact manifest pins, requirements*.txt/requirements*.lock, pyproject.toml exact
pins, uv.lock, Cargo.lock, pubspec.lock and go.mod. Unresolved version ranges need a
lockfile; this is not a dependency resolver.
A manifest it cannot read is an incomplete scan (exit 2), never a clean one.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

try:  # Python 3.11+; tomli is the same parser for older interpreters.
    import tomllib
except ModuleNotFoundError:
    try:
        import tomli as tomllib  # type: ignore
    except ModuleNotFoundError:
        tomllib = None

OSV_BATCH = "https://api.osv.dev/v1/querybatch"
OSV_VULN = "https://api.osv.dev/v1/vulns/"
SKIP_DIRS = {
    "node_modules", ".git", ".next", ".venv", "venv", "dist", "build",
    "__pycache__", ".mypy_cache", ".pytest_cache", "out", ".turbo",
    ".claude", ".kilo", ".tmp", "target", "artifacts",
}
# Kept as a compatibility attribute; publication boundaries never exclude first-party code.
INDEPENDENT: set[str] = set()
RANK = {"CRITICAL": 4, "HIGH": 3, "MODERATE": 2, "LOW": 1, "UNKNOWN": 0}


class IncompleteScan(RuntimeError):
    """The scanner cannot establish a clean result."""


def walk(root: Path, respect_independent: bool = True):
    for base, dirs, files in os.walk(root):
        dirs[:] = [
            d for d in dirs
            if d not in SKIP_DIRS
            and not d.startswith((".cache", ".venv"))
            # Pinned upstream checkouts are gitignored, so CI never sees them: a bare
            # run skips them to match, and a subtree scanned on purpose includes them.
            and not (respect_independent and d == ".upstreams")
        ]
        yield Path(base), files


def npm_packages(lock: Path) -> set[tuple[str, str, str]]:
    """(ecosystem, name, version) for every resolved package in a lockfile."""
    try:
        data = json.loads(lock.read_text())
    except (OSError, ValueError) as exc:
        raise IncompleteScan(f"cannot parse {lock}") from exc
    if not isinstance(data, dict):
        raise IncompleteScan(f"cannot parse {lock}")
    packages = data.get("packages")
    dependencies = data.get("dependencies")
    if packages is not None and not isinstance(packages, dict) \
            or dependencies is not None and not isinstance(dependencies, dict):
        raise IncompleteScan(f"cannot parse {lock}: dependency entries must be objects")
    if data.get("lockfileVersion") in (2, 3) and not isinstance(packages, dict) \
            or packages is None and dependencies is None:
        raise IncompleteScan(f"cannot parse {lock}: missing resolved dependency graph")
    found: set[tuple[str, str, str]] = set()
    # lockfileVersion 2/3
    for path, meta in (packages or {}).items():
        if not isinstance(meta, dict):
            raise IncompleteScan(f"cannot parse {lock}: unreadable package entry")
        if not path or meta.get("link"):
            continue  # "" is the project itself; workspace links have no registry version.
        version = meta.get("version")
        name = meta.get("name") or path.split("node_modules/")[-1]
        if not isinstance(version, str) or not version or not isinstance(name, str) or not name:
            raise IncompleteScan(f"cannot parse {lock}: {path} has no resolved name/version")
        found.add(("npm", name, version))
    # lockfileVersion 1
    def walk_deps(deps):
        if deps is not None and not isinstance(deps, dict):
            raise IncompleteScan(f"cannot parse {lock}: dependency entries must be objects")
        for name, meta in (deps or {}).items():
            if not isinstance(meta, dict) or not isinstance(meta.get("version"), str) or not meta["version"]:
                raise IncompleteScan(f"cannot parse {lock}: {name} has no resolved version")
            found.add(("npm", name, meta["version"]))
            walk_deps(meta.get("dependencies"))
    walk_deps(dependencies)
    return found


# Extras ("uvicorn[standard]==0.30.6") belong to the name, not to the pin.
PIN = re.compile(r"^\s*([A-Za-z0-9._-]+)(?:\[[^\]]*\])?\s*==\s*([A-Za-z0-9._+!-]+)")


def pip_packages(req: Path) -> set[tuple[str, str, str]]:
    found: set[tuple[str, str, str]] = set()
    try:
        lines = req.read_text().splitlines()
    except (OSError, ValueError) as exc:
        raise IncompleteScan(f"cannot read {req}") from exc
    for number, line in enumerate(lines, 1):
        if line.lstrip().startswith("#"):
            continue
        m = PIN.match(line)
        if m:
            found.add(("PyPI", m.group(1), m.group(2)))
        elif "==" in line.split(";", 1)[0]:
            # An exact pin this cannot read would otherwise drop out unchecked.
            raise IncompleteScan(f"cannot parse the pin on line {number} of {req}")
    return found


def toml_lock(lock: Path) -> dict:
    if tomllib is None:
        raise IncompleteScan(f"cannot parse {lock}: reading TOML needs Python 3.11+ or tomli")
    try:
        data = tomllib.loads(lock.read_text())
    except (OSError, ValueError) as exc:
        raise IncompleteScan(f"cannot parse {lock}") from exc
    if not isinstance(data.get("package", []), list):
        raise IncompleteScan(f"cannot parse {lock}")
    return data


# The project itself, local paths and git checkouts have no registry version to look up.
UV_LOCAL = {"editable", "virtual", "path", "directory", "git"}


def uv_packages(lock: Path) -> set[tuple[str, str, str]]:
    found: set[tuple[str, str, str]] = set()
    for pkg in toml_lock(lock).get("package", []):
        source = pkg.get("source") if isinstance(pkg, dict) else None
        if not isinstance(source, dict):
            raise IncompleteScan(f"cannot parse {lock}: a package has no source")
        if "registry" in source or "url" in source:
            if not pkg.get("name") or not pkg.get("version"):
                raise IncompleteScan(f"cannot parse {lock}: {pkg.get('name')} has no version")
            found.add(("PyPI", pkg["name"], pkg["version"]))
        elif not UV_LOCAL & source.keys():
            raise IncompleteScan(f"cannot parse {lock}: unknown source for {pkg.get('name')}")
    return found


def cargo_packages(lock: Path) -> set[tuple[str, str, str]]:
    found: set[tuple[str, str, str]] = set()
    for pkg in toml_lock(lock).get("package", []):
        source = pkg.get("source") if isinstance(pkg, dict) else ""
        if source is None or str(source).startswith(("git+", "path+")):
            continue  # a workspace member, path or git dependency
        if not str(source).startswith(("registry+", "sparse+")) or not pkg.get("name") \
                or not pkg.get("version"):
            raise IncompleteScan(f"cannot parse {lock}: unreadable package entry")
        found.add(("crates.io", pkg["name"], pkg["version"]))
    return found


def pub_packages(lock: Path) -> set[tuple[str, str, str]]:
    """pubspec.lock is YAML that `dart pub` always writes in one layout. Read that
    layout without needing PyYAML, and refuse anything else."""
    try:
        lines = lock.read_text().splitlines()
    except (OSError, ValueError) as exc:
        raise IncompleteScan(f"cannot read {lock}") from exc
    packages: dict[str, dict[str, str]] = {}
    section = current = None
    for number, line in enumerate(lines, 1):
        if not line.strip() or line.lstrip().startswith("#"):
            continue
        indent = len(line) - len(line.lstrip(" "))
        key, sep, value = line.strip().partition(":")
        value = value.strip()
        if len(value) > 1 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if not sep or indent % 2:
            raise IncompleteScan(f"cannot parse line {number} of {lock}")
        if indent == 0:
            section, current = key, None
            if key == "packages" and value not in ("", "{}"):
                raise IncompleteScan(f"cannot parse line {number} of {lock}")
        elif section != "packages":
            continue
        elif indent == 2:
            current = packages.setdefault(key, {})
        elif current is None:
            raise IncompleteScan(f"cannot parse line {number} of {lock}")
        elif indent == 4:
            current[key] = value
    found: set[tuple[str, str, str]] = set()
    for name, meta in packages.items():
        if meta.get("source") == "hosted" and meta.get("version"):
            found.add(("Pub", name, meta["version"]))
        elif meta.get("source") not in ("sdk", "path", "git"):
            raise IncompleteScan(f"cannot parse {lock}: {name} has no hosted version")
    return found


def pyproject_packages(manifest: Path) -> set[tuple[str, str, str]]:
    """Scan exact PEP 621 and dependency-group pins even without uv.lock."""
    data = toml_lock(manifest)
    project = data.get("project") or {}
    requirements = list(project.get("dependencies") or [])
    for group in (project.get("optional-dependencies") or {}).values():
        requirements.extend(group)
    for group in (data.get("dependency-groups") or {}).values():
        requirements.extend(item for item in group if isinstance(item, str))
    found = set()
    for requirement in requirements:
        if not isinstance(requirement, str):
            raise IncompleteScan(f"cannot parse a dependency in {manifest}")
        match = PIN.match(requirement)
        if match and "*" not in requirement.split(";", 1)[0]:
            found.add(("PyPI", match.group(1), match.group(2)))
        elif "==" in requirement.split(";", 1)[0] and "*" not in requirement:
            raise IncompleteScan(f"cannot parse the pin {requirement!r} in {manifest}")
    return found


def npm_manifest_packages(manifest: Path) -> set[tuple[str, str, str]]:
    try:
        data = json.loads(manifest.read_text())
        if not isinstance(data, dict):
            raise ValueError("manifest must be an object")
        found = set()
        for group in ("dependencies", "devDependencies", "optionalDependencies", "peerDependencies"):
            deps = data.get(group) or {}
            if not isinstance(deps, dict):
                raise ValueError("dependencies must be an object")
            for name, version in deps.items():
                if not isinstance(version, str):
                    raise ValueError("dependency version must be a string")
                if re.fullmatch(r"\d+\.\d+\.\d+(?:[-+][A-Za-z0-9.+-]+)?", version):
                    found.add(("npm", name, version))
        return found
    except (OSError, ValueError) as exc:
        raise IncompleteScan(f"cannot parse {manifest}") from exc


def go_packages(manifest: Path) -> set[tuple[str, str, str]]:
    """Check the language floor, explicit build toolchain and pinned modules."""
    try:
        lines = manifest.read_text().splitlines()
    except OSError as exc:
        raise IncompleteScan(f"cannot read {manifest}") from exc
    found = set()
    in_require = False
    for line in lines:
        line = line.split("//", 1)[0].strip()
        if line.startswith(("toolchain ", "toolchain\t")):
            toolchain = line.split(maxsplit=1)[1]
            if toolchain == "default":
                continue  # no specific version requested
            if not re.fullmatch(r"go\d+\.\d+(?:\.\d+)?(?:rc\d+|beta\d+)?", toolchain):
                raise IncompleteScan(f"cannot parse Go toolchain in {manifest}")
            found.add(("Go", "stdlib", toolchain[2:]))
            found.add(("Go", "toolchain", toolchain[2:]))
        elif line.startswith(("go ", "go\t")):
            version = line.split()[1]
            if not re.fullmatch(r"\d+\.\d+(?:\.\d+)?", version):
                raise IncompleteScan(f"cannot parse Go version in {manifest}")
            found.add(("Go", "stdlib", version))
        elif line == "require (":
            in_require = True
        elif line == ")":
            in_require = False
        elif line.startswith("require ") or in_require:
            parts = line.removeprefix("require ").split()
            if not parts:
                continue
            if len(parts) != 2 or not parts[1].startswith("v"):
                raise IncompleteScan(f"cannot parse Go requirement in {manifest}")
            found.add(("Go", parts[0], parts[1]))
        elif line.startswith("replace "):
            # Replacement modules may run different code from the declared pin.
            raise IncompleteScan(f"Go replacements require a resolved module inventory: {manifest}")
    return found


def collect(root: Path, respect_independent: bool = True):
    packages: set[tuple[str, str, str]] = set()
    owners: dict[tuple[str, str, str], set[str]] = {}
    for base, files in walk(root, respect_independent):
        for name in files:
            if name == "package-lock.json":
                got = npm_packages(base / name)
            elif name == "package.json":
                got = npm_manifest_packages(base / name)
            elif name == "pyproject.toml":
                got = pyproject_packages(base / name)
            elif name == "go.mod":
                got = go_packages(base / name)
            elif name.startswith("requirements") and name.endswith((".txt", ".lock")):
                got = pip_packages(base / name)
            elif name == "uv.lock":
                got = uv_packages(base / name)
            elif name == "Cargo.lock":
                got = cargo_packages(base / name)
            elif name == "pubspec.lock":
                got = pub_packages(base / name)
            else:
                continue
            where = str(base.relative_to(root)) or "."
            for key in got:
                packages.add(key)
                owners.setdefault(key, set()).add(where)
    return packages, owners


def osv_batch(packages: list[tuple[str, str, str]]) -> dict[tuple[str, str, str], list[str]]:
    """Ask OSV which of these versions are affected. Returns package -> [vuln ids]."""
    hits: dict[tuple[str, str, str], list[str]] = {}
    for start in range(0, len(packages), 900):
        chunk = packages[start : start + 900]
        body = json.dumps(
            {"queries": [
                {"package": {"ecosystem": eco, "name": name}, "version": version}
                for eco, name, version in chunk
            ]}
        ).encode()
        req = urllib.request.Request(
            OSV_BATCH, data=body, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=120) as fh:
                payload = json.loads(fh.read())
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            raise IncompleteScan(f"OSV query failed; {len(chunk)} packages unchecked") from exc
        results = payload.get("results") if isinstance(payload, dict) else None
        if not isinstance(results, list) or len(results) != len(chunk):
            raise IncompleteScan("OSV returned an incomplete batch")
        for key, result in zip(chunk, results):
            if not isinstance(result, dict) or result.get("next_page_token"):
                raise IncompleteScan("OSV returned an invalid or paginated result")
            vulns = result.get("vulns", [])
            if not isinstance(vulns, list) or any(
                not isinstance(v, dict) or not isinstance(v.get("id"), str) or not v["id"].strip()
                for v in vulns
            ):
                raise IncompleteScan("OSV returned invalid vulnerability identifiers")
            ids = [v["id"] for v in vulns]
            if ids:
                hits[key] = ids
        print(f"  queried {min(start + len(chunk), len(packages))}/{len(packages)}", file=sys.stderr)
    return hits


def vuln_details(ids: set[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for n, vid in enumerate(sorted(ids), 1):
        try:
            with urllib.request.urlopen(OSV_VULN + vid, timeout=60) as fh:
                out[vid] = json.loads(fh.read())
        except Exception as exc:
            raise IncompleteScan(f"OSV advisory unavailable: {vid}") from exc
        if not isinstance(out[vid], dict) or out[vid].get("id") != vid:
            raise IncompleteScan(f"OSV advisory invalid: {vid}")
        if n % 25 == 0:
            print(f"  detailed {n}/{len(ids)}", file=sys.stderr)
    return out


# CVSS v3.x base metric weights, from FIRST's specification (section 7.4).
CVSS3 = {
    "AV": {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2},
    "AC": {"L": 0.77, "H": 0.44},
    "UI": {"N": 0.85, "R": 0.62},
    "C": {"H": 0.56, "L": 0.22, "N": 0.0},
    "I": {"H": 0.56, "L": 0.22, "N": 0.0},
    "A": {"H": 0.56, "L": 0.22, "N": 0.0},
}
CVSS3_PR = {"U": {"N": 0.85, "L": 0.62, "H": 0.27}, "C": {"N": 0.85, "L": 0.68, "H": 0.5}}


def cvss3_score(vector: str):
    """Base score of a CVSS:3.0 or 3.1 vector, or None for anything else."""
    parts = vector.split("/")
    if parts[0] not in ("CVSS:3.0", "CVSS:3.1"):
        return None
    metrics = dict(p.split(":", 1) for p in parts[1:] if ":" in p)
    try:
        scope = metrics["S"]
        pr = CVSS3_PR[scope][metrics["PR"]]
        w = {k: CVSS3[k][metrics[k]] for k in CVSS3}
    except KeyError:
        return None
    iss = 1 - (1 - w["C"]) * (1 - w["I"]) * (1 - w["A"])
    impact = 6.42 * iss if scope == "U" else 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15
    if impact <= 0:
        return 0.0
    exploitability = 8.22 * w["AV"] * w["AC"] * pr * w["UI"]
    total = impact + exploitability if scope == "U" else 1.08 * (impact + exploitability)
    # The specification's Roundup, done in integers so float noise cannot bump a score.
    n = round(min(total, 10) * 100000)
    return n / 100000 if n % 10000 == 0 else (n // 10000 + 1) / 10


def cvss3_rating(score: float) -> str:
    return "CRITICAL" if score >= 9 else "HIGH" if score >= 7 else "MODERATE" if score >= 4 else "LOW"


def severity_of(vuln: dict) -> str:
    spec = (vuln.get("database_specific") or {}).get("severity")
    if isinstance(spec, str) and spec.upper() in RANK:
        return spec.upper()
    best = "UNKNOWN"
    for sev in vuln.get("severity") or []:
        score = str(sev.get("score", ""))
        if "CRITICAL" in score.upper():
            return "CRITICAL"
        base = cvss3_score(score)
        if base is not None and RANK[cvss3_rating(base)] > RANK[best]:
            best = cvss3_rating(base)
    # CVSS v2 and v4 vectors are not scored here; UNKNOWN keeps the gate closed on them.
    return best


def fixed_versions(vuln: dict, eco: str, name: str) -> list[str]:
    out: list[str] = []
    for aff in vuln.get("affected") or []:
        pkg = aff.get("package") or {}
        if pkg.get("name") != name or pkg.get("ecosystem") != eco:
            continue
        for rng in aff.get("ranges") or []:
            for ev in rng.get("events") or []:
                if "fixed" in ev:
                    out.append(ev["fixed"])
    return sorted(set(out))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("subtree", nargs="?", default=".", help="limit the scan to this path")
    ap.add_argument("--level", default="high", choices=["critical", "high", "moderate", "low"],
                    help="minimum severity that fails the run (default: high)")
    ap.add_argument("--json", help="write the full finding set here")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent.parent
    target = (root / args.subtree).resolve()
    print(f"scanning {target}", file=sys.stderr)

    # Bare runs cover all first-party products; explicit subtrees additionally
    # include their otherwise ignored .upstreams checkouts.
    try:
        packages, owners = collect(target, respect_independent=target == root)
    except IncompleteScan as exc:
        print(f"INCOMPLETE: {exc}", file=sys.stderr)
        return 2
    print(f"{len(packages)} distinct (ecosystem, package, version) across the tree", file=sys.stderr)
    if not packages:
        if args.json:
            Path(args.json).write_text("[]\n")
        print("no manifests found")
        return 0

    try:
        hits = osv_batch(sorted(packages))
    except IncompleteScan as exc:
        print(f"INCOMPLETE: {exc}", file=sys.stderr)
        return 2
    if not hits:
        if args.json:
            Path(args.json).write_text("[]\n")
        print("\nOK: OSV reports no known vulnerability for any pinned dependency.")
        return 0

    every_id = {vid for ids in hits.values() for vid in ids}
    print(f"{len(hits)} affected packages, {len(every_id)} advisories — fetching details", file=sys.stderr)
    try:
        details = vuln_details(every_id)
    except IncompleteScan as exc:
        print(f"INCOMPLETE: {exc}", file=sys.stderr)
        return 2

    findings = []
    for (eco, name, version), ids in hits.items():
        for vid in ids:
            vuln = details.get(vid) or {}
            findings.append({
                "ecosystem": eco, "package": name, "version": version, "id": vid,
                "severity": severity_of(vuln),
                "summary": (vuln.get("summary") or "").strip()[:110],
                "fixed": fixed_versions(vuln, eco, name)[-3:],
                "projects": sorted(owners[(eco, name, version)])[:4],
            })
    findings.sort(key=lambda f: (-RANK[f["severity"]], f["package"], f["version"]))

    if args.json:
        Path(args.json).write_text(json.dumps(findings, indent=2))
        print(f"wrote {args.json}", file=sys.stderr)

    gate = RANK[args.level.upper()]
    blocking = [f for f in findings if RANK[f["severity"]] >= gate]

    by_sev: dict[str, int] = {}
    for f in findings:
        by_sev[f["severity"]] = by_sev.get(f["severity"], 0) + 1
    print("\n=== severity totals ===")
    for sev in ("CRITICAL", "HIGH", "MODERATE", "LOW", "UNKNOWN"):
        if by_sev.get(sev):
            print(f"  {sev:<9} {by_sev[sev]}")

    if blocking:
        print(f"\n=== at or above {args.level.upper()} ({len(blocking)}) ===")
        for f in blocking[:60]:
            fix = ", ".join(f["fixed"]) or "no fix published"
            print(f"  {f['severity']:<8} {f['ecosystem']}:{f['package']}@{f['version']}")
            print(f"           {f['id']}  fix: {fix}")
            if f["summary"]:
                print(f"           {f['summary']}")
            print(f"           in: {', '.join(f['projects'])}")
        if len(blocking) > 60:
            print(f"  ... and {len(blocking) - 60} more (use --json)")
        return 1

    if by_sev.get("UNKNOWN"):
        print("INCOMPLETE: advisories with unknown severity require review", file=sys.stderr)
        return 2
    print(f"\nOK: nothing at or above {args.level.upper()}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
