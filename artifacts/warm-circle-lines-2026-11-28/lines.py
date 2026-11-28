"""Ready-to-paste tool-set lines for other publishers' registry entries (step 2 of the first-publishers plan).

For each registry name: the latest listing in the official MCP registry, HISTOR's record of every remote and
package in it, and for a remote a live tools/list read digested with the mcp-tool-set-digest/1 Python
reference. A remote whose live digests differ from HISTOR's stops the run. Packages are not run here: their
values are HISTOR's sandbox read of the version HISTOR ran, and the output says which version and when.

The output per name is the listing's server.json with one block added under
_meta["io.modelcontextprotocol.registry/publisher-provided"]["dev.modelmarket.histor/tool-sets"], checked with
HISTOR's own parser (histor.declared.declared_tool_sets) and, when mcp-publisher is installed, with
`mcp-publisher validate`.

Run from the repository root with HISTOR's virtualenv:
  histor/.venv/bin/python artifacts/warm-circle-lines-2026-11-28/lines.py
"""

from __future__ import annotations

import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import urllib.parse
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "histor"))
sys.path.insert(0, str(ROOT / "mcp-tool-set-digest" / "implementations" / "python"))

import tool_set_digest as tsd  # noqa: E402
from histor import declared  # noqa: E402

HERE = Path(__file__).resolve().parent
OUT = HERE / "results"
UA = "modelmarket-warm-circle/1 (+https://histor.modelmarket.dev)"
REGISTRY = "https://registry.modelcontextprotocol.io/v0/servers/"
HISTOR = "https://histor.modelmarket.dev/api/v1/servers/"

# contact -> registry names (from HISTOR's targets table, read-only, 2026-11-28)
CONTACTS = {
    "crawlcheck": ["io.github.emmanuelorta/crawlcheck"],
    "agentavow": ["com.agentavow/agentavow-trust", "io.github.kenneives/design-token-bridge-mcp"],
    "homouniversalis": [
        "ai.homouniversalis/diamond-verifier",
        "ai.homouniversalis/a2a-agent2agent-mcp-symbiotic-bridge-macaroons-capability-attenuation-tool-poisoning-rug-pull-schema-drift-merkle-dag-provenance-confused-deputy-swarm-security",
        "ai.homouniversalis/algorithmic-fairness-disparate-impact-bias-audit-nyc-local-law-144-counterfactual-recourse-iso-42001-nist-ai-rmf-california-ab-2013-sparse-merkle-revocation-ai-governance",
        "ai.homouniversalis/cryptography-merkle-tree-rfc6962-jws-ed25519-es256-zero-knowledge-python-ast-code-audit-formal-verification-mutation-testing-reed-muller-multi-agent-deep-think-crucible-barycenter",
        "ai.homouniversalis/double-entry-accounting-financial-audit-reconciliation-xbrl-dora-compliance-sox-404-rag-citation-verification-hallucination-spreadsheet-gb-45438-tc260-pipl-veritas",
        "ai.homouniversalis/mpc-multiparty-computation-quorum-secret-sharing-bgw-human-oversight-human-in-the-loop-article-14-post-quantum-pqc-dilithium-c2pa-sbom-cyclonedx-cyber-resilience-act-byzantine",
        "ai.homouniversalis/robotics-ros2-humanoid-embodied-ai-safety-proxemics-eu-ai-act-ieee-7001-w3c-vc-verifiable-credentials-human-dignity-guardrails-compliance-audit",
        "ai.homouniversalis/viveka-oracle",
        "ai.homouniversalis/astrologia-horoscopo-carta-natal-sinastria-oraculo-efemerides-constelaciones-familiares-tarot-bazi-maya-ching-cabala-diseno-humano-arquetipos-espiritual-alma-destino-ancestors",
        "ai.homouniversalis/astrology-swiss-ephemeris-natal-chart-synastry-horoscope-zodiac-draconic-astronomy-cosmos-cosmic-soul-spiritual-esoteric-destiny-numerology-meditation",
        "ai.homouniversalis/bazi-ba-zi-tarot-vedic-jyotish-nakshatra-mayan-iching-i-ching-human-design-humandesign-kabbalah-alchemy-karmic-compatibility-family-constellation",
        "ai.homouniversalis/four-pillars-tzolkin-dreamspell-hexagram-gene-keys-genekeys-sephiroth-tree-of-life-gematria-arcana-chakras-kundalini-ayurveda-elements-relationship-matchmaking-couple-lineage",
        "ai.homouniversalis/planetary-planets-lunar-solar-ascendant-transits-retrograde-chiron-lilith-nodes-houses-divination-mystic-karma-dharma-fate-consciousness-awakening-archetypes-jungian",
    ],
    "xinghua": [
        "io.github.zhaoxinghua09-cell/medxpert-library-connector",
        "io.github.zhaoxinghua09-cell/medxpert-ortho-mcp",
        "io.github.zhaoxinghua09-cell/medxpert-reg-connector",
        "io.github.zhaoxinghua09-cell/medxpert-standards-connector",
        "io.github.zhaoxinghua09-cell/synomosai-governance-mcp",
        "io.github.zhaoxinghua09-cell/uibc-core",
    ],
    "textokit": ["io.github.martinPisacreta/textokit-mcp"],
    "agent-embassy": ["pro.aemb/agent-embassy", "io.github.tacticalnoot/agent-embassy"],
}


def _get(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.load(r)


def _post(url: str, body: dict, sid: str | None = None, proto: str | None = None) -> tuple[str, str | None]:
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream", "User-Agent": UA}
    if sid:
        headers["Mcp-Session-Id"] = sid
    if proto:
        headers["MCP-Protocol-Version"] = proto
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=40) as r:
        raw = r.read().decode()
        sid = r.headers.get("Mcp-Session-Id") or sid
        if r.headers.get("Content-Type", "").startswith("text/event-stream"):
            data = [line[5:].strip() for line in raw.splitlines() if line.startswith("data:")]
            raw = data[-1] if data else ""
        return raw, sid


def live_tools(url: str) -> tuple[str, list[dict]]:
    raw, sid = _post(url, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "modelmarket-warm-circle", "version": "1"}}})
    proto = json.loads(raw)["result"]["protocolVersion"]
    try:
        _post(url, {"jsonrpc": "2.0", "method": "notifications/initialized"}, sid, proto)
    except Exception:  # noqa: BLE001 - a notification may get no body
        pass
    tools: list[dict] = []
    cursor = None
    for page in range(50):
        raw, sid = _post(url, {"jsonrpc": "2.0", "id": 2 + page, "method": "tools/list",
                               "params": {"cursor": cursor} if cursor else {}}, sid, proto)
        result = json.loads(raw)["result"]
        tools += result.get("tools", [])
        cursor = result.get("nextCursor")
        if not cursor:
            return proto, tools
    raise RuntimeError(f"{url}: more than 50 pages")


def latest_listing(name: str) -> dict:
    doc = _get(REGISTRY + urllib.parse.quote(name, safe="") + "/versions")
    rows = [r for r in doc.get("servers", [])
            if r.get("_meta", {}).get("io.modelcontextprotocol.registry/official", {}).get("isLatest")]
    if len(rows) != 1:
        raise SystemExit(f"{name}: {len(rows)} latest listings")
    return rows[0]


def histor_record(name: str, endpoint: str) -> dict:
    sid = hashlib.sha256(f"{name}\n{endpoint}".encode()).hexdigest()[:16]
    return _get(HISTOR + sid)


def sets_for(name: str, server: dict) -> tuple[list[dict], list[dict]]:
    """(sets for the block, facts per remote/package)."""
    parts: list[tuple[str, str, str]] = []  # (kind, endpoint, label)
    for remote in server.get("remotes") or []:
        parts.append(("remote", remote["url"], f"the remote at {remote['url']}"))
    for pkg in server.get("packages") or []:
        eco = {"pypi": "pypi", "npm": "npm"}.get(pkg.get("registryType"))
        if not eco:
            continue
        parts.append(("package", f"{eco}:{pkg['identifier']}", ""))
    facts, sets, seen = [], [], {}
    for kind, endpoint, label in parts:
        rec = histor_record(name, endpoint)
        s = rec["server"]
        fact = {"kind": kind, "endpoint": endpoint, "historId": s["id"], "historPage": f"https://histor.modelmarket.dev/s/{s['id']}",
                "contract": s.get("toolSetDigest"), "extras": s.get("toolExtrasDigest") or None, "count": s.get("toolCount"),
                "unchangedSince": s.get("unchangedSince"), "lastObserved": s.get("lastObserved"),
                "packageVersion": s.get("packageVersion"), "lastStatus": s.get("lastStatus")}
        if kind == "remote" and fact["contract"]:
            proto, tools = live_tools(endpoint)
            contract, extras = tsd.digests(json.dumps({"tools": tools}))
            fact["live"] = {"at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"), "protocol": proto,
                            "count": len(tools), "contract": contract, "extras": extras}
            if (contract, extras) != (fact["contract"], fact["extras"]):
                raise SystemExit(f"{name} {endpoint}: live {contract}/{extras} differs from HISTOR {fact['contract']}/{fact['extras']}")
        if kind == "package":
            eco, ident = endpoint.split(":", 1)
            label = f"the {'PyPI' if eco == 'pypi' else 'npm'} package {ident} {fact['packageVersion']} over stdio"
        facts.append(fact)
        if not fact["contract"]:
            continue
        if fact["contract"] in seen:
            seen[fact["contract"]].setdefault("_labels", []).append(label)
            continue
        entry = {"digest": fact["contract"], "count": fact["count"], "_labels": [label]}
        seen[fact["contract"]] = entry
        sets.append(entry)
    for entry in sets:
        labels = entry.pop("_labels")
        if len(sets) > 1:
            entry["when"] = " and ".join(labels)
    return sets, facts


def validate(server: dict) -> str:
    exe = shutil.which("mcp-publisher")
    if not exe:
        return "mcp-publisher not installed"
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "server.json"
        path.write_text(json.dumps(server, indent=2, ensure_ascii=False))
        run = subprocess.run([exe, "validate", str(path)], capture_output=True, text=True, timeout=60)
        return (run.stdout + run.stderr).strip().splitlines()[-1] if (run.stdout + run.stderr).strip() else f"exit {run.returncode}"


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {}
    for contact, names in CONTACTS.items():
        rows = []
        for name in names:
            listing = latest_listing(name)
            server = listing["server"]
            official = listing["_meta"]["io.modelcontextprotocol.registry/official"]
            sets, facts = sets_for(name, server)
            row = {"name": name, "registryVersion": server.get("version"), "publishedAt": official.get("publishedAt"),
                   "facts": facts}
            if sets:
                block = {"mtl": "1", "sets": sets}
                proposed = copy.deepcopy(server)
                provided = proposed.setdefault("_meta", {}).setdefault(declared.PUBLISHER_PROVIDED, {})
                provided[declared.FIELD] = block
                parsed, ignored, _ = declared.declared_tool_sets(proposed)
                if ignored or len(parsed) != len(sets):
                    raise SystemExit(f"{name}: HISTOR's parser took {parsed}, ignored {ignored}")
                row["block"] = {declared.FIELD: block}
                row["validate"] = validate(proposed)
                row["metaBytes"] = len(json.dumps(proposed["_meta"][declared.PUBLISHER_PROVIDED], separators=(",", ":")))
                folder = OUT / contact
                folder.mkdir(exist_ok=True)
                (folder / f"{name.replace('/', '__')}.server.json").write_text(
                    json.dumps(proposed, indent=2, ensure_ascii=False) + "\n")
            rows.append(row)
            print(f"{name[:60]}: {[(s['digest'][:15], s.get('count')) for s in sets] or 'no set'} {row.get('validate', '')}")
        summary[contact] = rows
    (OUT / "lines.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
    print(f"written {OUT / 'lines.json'}")


if __name__ == "__main__":
    main()
