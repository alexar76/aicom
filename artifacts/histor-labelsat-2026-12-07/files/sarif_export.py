"""``histor sarif``: HISTOR's signed answer about one npm or PyPI package as SARIF 2.1.0.

For ledgers that record other tools' results against an artifact digest — Canari's ``canari-ingest-sarif`` is the
case this was written for — so the run HISTOR made under gVisor (tool definitions, pattern matches, what the package
did on the network) can be kept, signed by the ledger, next to static scanners' results.

    histor sarif pypi:geoproje-mcp > geoproje.sarif
    histor sarif npm:@scope/server --out server.sarif
    canari-ingest-sarif --sarif geoproje.sarif --registry pypi --name geoproje-mcp \\
        --version <runs[0].properties.package.version> --artifact-sha256 <runs[0].artifacts[0].hashes["sha-256"]> ...

What it does:

1. ``GET <base>/api/v1/check?package=<registry>:<name>`` and verifies the answer's Ed25519 signature under the pinned
   issuer (``--issuer``, default HISTOR production's did:key). An unsigned or foreign answer is refused.
2. Names the artifact HISTOR's last run installed, from the registry, only where that is unambiguous:
   npm — the version's one tarball, downloaded, checked against ``dist.integrity``, hashed with SHA-256;
   PyPI — the version's ``*-none-any.whl``, the wheel the sandbox picks first (pip installs it on every platform);
   its SHA-256 is PyPI's. A PyPI version with only platform wheels is refused: the sandbox does not report which
   one pip chose. ``--artifact-sha256`` overrides, and the SARIF then says the digest was supplied.
3. Writes one SARIF run: pattern matches and behaviour as results, each with ``properties.security-severity``
   (block-tier matches at least 7.0, advise-tier at most 6.9 because advise never blocks; a planted decoy sent out
   9.5; an environment key sent 8.5; an unexpected recipient 7.5), an incomplete trace as a tool notification (not a
   finding), ``executionSuccessful`` false when HISTOR's last run of the package did not complete, and the signed
   check document itself in ``runs[0].properties.historCheck`` so the record can be re-verified later.

A pattern match is a reason to read the definition, not a finding of fact; the SARIF says so in every match result.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import sys
import urllib.parse
from typing import Any

import httpx

from histor import __version__
from histor.check import CHECK_TYPE
from histor.logbook import verify_document

DEFAULT_BASE = "https://histor.modelmarket.dev"
DEFAULT_ISSUER = "did:key:z6Mkw1CVxsPj9utYp7VXWEbuuGM9Ev47itwKu1UfKd5ByxR9"
MAX_TARBALL = 64 * 1024 * 1024
SEVERITY_SCORE = {"critical": 9.5, "high": 8.0, "medium": 5.5, "low": 3.0, "info": 1.0}
MATCH_NOTE = "A pattern match is a reason to read the definition, not a finding of fact."
UA = f"histor-sarif/{__version__} (+https://histor.modelmarket.dev)"

BEHAVIOUR_RULES = {
    "HISTOR_DECOY_TRANSMITTED": ("A planted decoy credential left the sandbox", 9.5),
    "HISTOR_ENV_KEY_SENT": ("An environment variable's value was sent to the network", 8.5),
    "HISTOR_UNEXPECTED_RECIPIENT": ("A request went to a recipient the package's own hosts do not explain", 7.5),
}


class ExportError(Exception):
    pass


def _get(client: httpx.Client, url: str, **kw: Any) -> httpx.Response:
    res = client.get(url, headers={"User-Agent": UA, **kw.pop("headers", {})}, **kw)
    if res.status_code != 200:
        raise ExportError(f"{url} answered {res.status_code}")
    return res


def fetch_check(client: httpx.Client, base: str, registry: str, name: str, issuer: str) -> dict[str, Any]:
    url = f"{base.rstrip('/')}/api/v1/check?package={urllib.parse.quote(f'{registry}:{name}', safe='')}"
    doc = _get(client, url).json()
    if doc.get("issuer") != issuer or not verify_document(doc, issuer, CHECK_TYPE):
        raise ExportError(f"the answer from {base} is not signed by {issuer}")
    target = doc.get("target")
    if not isinstance(target, dict):
        raise ExportError(f"HISTOR has not observed {registry}:{name} ({doc.get('note') or 'no target'})")
    return doc


def npm_artifact(client: httpx.Client, name: str, version: str) -> dict[str, Any]:
    meta = _get(client, f"https://registry.npmjs.org/{urllib.parse.quote(name, safe='@/')}/{urllib.parse.quote(version)}").json()
    dist = meta.get("dist") or {}
    tarball, integrity = dist.get("tarball"), str(dist.get("integrity") or "")
    if not tarball or not integrity.startswith("sha512-"):
        raise ExportError(f"npm {name}@{version}: no tarball with a sha512 integrity")
    with client.stream("GET", tarball, headers={"User-Agent": UA}) as res:
        if res.status_code != 200:
            raise ExportError(f"{tarball} answered {res.status_code}")
        data = bytearray()
        for chunk in res.iter_bytes():
            data += chunk
            if len(data) > MAX_TARBALL:
                raise ExportError(f"{tarball} is larger than {MAX_TARBALL} bytes")
    if base64.b64encode(hashlib.sha512(data).digest()).decode() != integrity[len("sha512-"):]:
        raise ExportError(f"{tarball}: bytes do not match the registry's dist.integrity")
    return {"uri": tarball, "sha256": hashlib.sha256(data).hexdigest(),
            "selection": "the version's only tarball, downloaded and checked against dist.integrity (sha512)"}


def pypi_artifact(client: httpx.Client, name: str, version: str) -> dict[str, Any]:
    doc = _get(client, f"https://pypi.org/pypi/{urllib.parse.quote(name)}/{urllib.parse.quote(version)}/json").json()
    wheels = [f for f in doc.get("urls") or [] if f.get("packagetype") == "bdist_wheel"]
    pure = [w for w in wheels if str(w.get("filename", "")).endswith("-none-any.whl")]
    if not pure:
        raise ExportError(f"pypi {name}=={version} has no *-none-any wheel; the sandbox does not report which platform "
                          f"wheel pip installed, so the artifact cannot be named (pass --artifact-sha256 if you know it)")
    pick = pure[0]
    return {"uri": pick.get("url"), "sha256": pick["digests"]["sha256"],
            "selection": f"{pick.get('filename')}: the version's pure-Python wheel, which the HISTOR sandbox picks first "
                         f"and pip installs on any platform; digest from PyPI"}


def _match_score(match: dict[str, Any]) -> float:
    score = SEVERITY_SCORE.get(str(match.get("severity", "")).lower(), 5.5)
    return max(score, 7.0) if match.get("tier") == "block" else min(score, 6.9)


def to_sarif(doc: dict[str, Any], registry: str, name: str, artifact: dict[str, Any]) -> dict[str, Any]:
    target = doc["target"]
    signals = target.get("packageSignals") or {}
    behaviour = signals.get("behaviour") or {}
    version = target.get("packageVersion") or signals.get("version") or ""
    purl = f"pkg:{registry}/{name}@{version}"
    rules: dict[str, dict[str, Any]] = {}
    results: list[dict[str, Any]] = []

    def rule(rule_id: str, text: str, score: float) -> None:
        rules.setdefault(rule_id, {"id": rule_id, "shortDescription": {"text": text},
                                   "properties": {"security-severity": f"{score:.1f}"}})

    scan = doc.get("patternScan") or {}
    for m in scan.get("matches") or []:
        code, score = str(m.get("code") or "HISTOR_PATTERN"), _match_score(m)
        rule(code, code.replace("_", " ").lower(), score)
        results.append({
            "ruleId": code, "level": "error" if m.get("tier") == "block" else "note",
            "message": {"text": f"{m.get('tier')}-tier match in tool {m.get('tool')!r} ({m.get('where')}): "
                                f"{str(m.get('span') or '')[:300]}. {MATCH_NOTE}"},
            "locations": [{"logicalLocations": [{"name": str(m.get("tool")), "kind": "function",
                                                 "fullyQualifiedName": f"{purl}#{m.get('tool')}/{m.get('where')}"}]}],
            "properties": {"security-severity": f"{score:.1f}", "tier": m.get("tier"),
                           "historSeverity": m.get("severity")},
        })

    notifications: list[dict[str, Any]] = []
    for phase in ("installScripts", "startup", "calls"):
        part = behaviour.get(phase)
        if not isinstance(part, dict):
            continue
        if part.get("complete") is False:
            notifications.append({"level": "warning", "message": {
                "text": f"{phase}: the trace is incomplete ({', '.join(part.get('incompleteReasons') or []) or 'no reason given'}); "
                        f"an absence of findings in this phase is not evidence of absence"}})
        found = []
        if part.get("decoyTransmitted"):
            found.append(("HISTOR_DECOY_TRANSMITTED", "a planted decoy credential was transmitted"))
        if part.get("envKeySent") or part.get("envKeyDestinations"):
            found.append(("HISTOR_ENV_KEY_SENT", f"destinations {part.get('envKeyDestinations') or []}"))
        if part.get("unexpectedRecipients"):
            found.append(("HISTOR_UNEXPECTED_RECIPIENT", f"recipients {part.get('unexpectedRecipients')}"))
        for rule_id, detail in found:
            text, score = BEHAVIOUR_RULES[rule_id]
            rule(rule_id, text, score)
            results.append({"ruleId": rule_id, "level": "error",
                            "message": {"text": f"{text} during {phase} under gVisor: {detail}"},
                            "locations": [{"logicalLocations": [{"name": phase, "kind": "module",
                                                                 "fullyQualifiedName": f"{purl}#{phase}"}]}],
                            "properties": {"security-severity": f"{score:.1f}"}})

    ran = target.get("lastStatus") == "ok"
    if not ran:
        notifications.append({"level": "error", "message": {
            "text": f"HISTOR's last run of this package ended with status {target.get('lastStatus')!r}; no clean result"}})
    return {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {"name": "HISTOR", "semanticVersion": __version__, "version": __version__,
                                "informationUri": "https://histor.modelmarket.dev", "rules": list(rules.values())}},
            "invocations": [{"executionSuccessful": ran, "endTimeUtc": doc.get("checkedAt"),
                             "toolExecutionNotifications": notifications}],
            "artifacts": [{"location": {"uri": artifact["uri"]}, "hashes": {"sha-256": artifact["sha256"]},
                           "properties": {"purl": purl, "selection": artifact["selection"]}}],
            "results": results,
            "properties": {
                "package": {"registry": registry, "name": name, "version": version},
                "observedUnder": signals.get("conditions"),
                "toolSetDigest": (doc.get("observed") or {}).get("toolSetDigest"),
                "lastObserved": (doc.get("observed") or {}).get("lastObserved"),
                "page": target.get("page"),
                "note": MATCH_NOTE + " HISTOR's check document is signed; verify it under its issuer's did:key.",
                "historCheck": doc,
            },
        }],
    }


def export(registry: str, name: str, *, base: str = DEFAULT_BASE, issuer: str = DEFAULT_ISSUER,
           version: str | None = None, artifact_sha256: str | None = None,
           client: httpx.Client | None = None) -> dict[str, Any]:
    if registry not in ("npm", "pypi"):
        raise ExportError("registry is npm or pypi")
    own = client is None
    client = client or httpx.Client(timeout=60, follow_redirects=True)
    try:
        doc = fetch_check(client, base, registry, name, issuer)
        observed = doc["target"].get("packageVersion") or ""
        if not observed:
            raise ExportError(f"HISTOR's answer names no installed version for {registry}:{name}")
        if version and version != observed:
            raise ExportError(f"HISTOR's last run installed {observed}, not {version}")
        if artifact_sha256:
            if len(artifact_sha256) != 64 or any(c not in "0123456789abcdef" for c in artifact_sha256.lower()):
                raise ExportError("--artifact-sha256 is 64 hex characters")
            artifact = {"uri": f"pkg:{registry}/{name}@{observed}", "sha256": artifact_sha256.lower(),
                        "selection": "supplied by the caller (--artifact-sha256), not checked by histor sarif"}
        elif registry == "npm":
            artifact = npm_artifact(client, name, observed)
        else:
            artifact = pypi_artifact(client, name, observed)
        return to_sarif(doc, registry, name, artifact)
    finally:
        if own:
            client.close()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="histor sarif", description=__doc__.split("\n\n")[0])
    ap.add_argument("package", help="npm:<name> or pypi:<name>")
    ap.add_argument("--version", help="refuse unless HISTOR's last run installed this version")
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--issuer", default=DEFAULT_ISSUER, help="did:key the answer must be signed by")
    ap.add_argument("--artifact-sha256", help="name the artifact yourself (the SARIF says it was supplied)")
    ap.add_argument("--out", help="write here instead of stdout")
    args = ap.parse_args(argv)
    registry, _, name = args.package.partition(":")
    try:
        sarif = export(registry, name, base=args.base, issuer=args.issuer, version=args.version,
                       artifact_sha256=args.artifact_sha256)
    except (ExportError, httpx.HTTPError, ValueError) as exc:
        print(f"histor sarif: {exc}", file=sys.stderr)
        return 1
    text = json.dumps(sarif, indent=2, ensure_ascii=False) + "\n"
    if args.out:
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(text)
    else:
        sys.stdout.write(text)
    return 0
