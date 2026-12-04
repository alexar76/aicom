"""Signed addon-declaration/0.2 statement for dev.modelmarket/mcp-security 1.0.4, which only drops its repository — 2026-12-04, third round.

MCPpedia (mcppedia.com) links one registry entry per repository URL and skips a second live entry on the same one.
dev.modelmarket/mcp-security pointed at github.com/alexar76/warden, the repository of io.github.alexar76/warden as
well, and WARDEN's MCPpedia page gets no registry points: mcp-security 1.0.4 drops the field (owner «делай»). The
tool list does not change (1.0.3's contract); HISTOR checks a statement against the listing's version, so the new
version gets its own statement. symmartys was meant to gain github.com/alexar76/symmartys here too, but SYMMARTYS
0.6.1 (f56e44cd1) changed its door's tool list the same morning; that 1.0.5 is left to the session rolling 0.6.1.
Same method as ../../addon-declarations-2026-12-04b/.

Two steps, so the private key never leaves the apex host:

  prepare  --issued <UTC>  reads each server's tools/list live, digests it with the
           mcp-tool-set-digest/1 Python reference, refuses if HISTOR computes something else,
           and writes the unsigned statement plus its signing input (spec, LF, RFC 8785 text).
  assemble reads the signatures made on the apex host (sign.sh), checks every declaration with
           HISTOR's own verifier against the key published at modelmarket.dev, and writes the
           files to serve (by-hash) and the server.json of the next version with the pointer.

Run from the repository root with HISTOR's virtualenv:
  histor/.venv/bin/python artifacts/addon-declarations-2026-12-04c/kit/build.py prepare --issued <apex UTC>
  bash artifacts/addon-declarations-2026-12-04c/kit/sign.sh
  histor/.venv/bin/python artifacts/addon-declarations-2026-12-04c/kit/build.py assemble
"""

from __future__ import annotations

import argparse
import base64
import copy
import hashlib
import json
import sys
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "histor"))
sys.path.insert(0, str(ROOT / "mcp-tool-set-digest" / "implementations" / "python"))

import tool_set_digest as tsd  # noqa: E402
from histor import addon_declaration as ad  # noqa: E402

KIT = Path(__file__).resolve().parent
WORK = KIT.parent / "work"
OUT = KIT.parent / "out"
DOMAIN = "modelmarket.dev"
CONTACT = "mailto:qwezzy721@gmail.com"
VALID_DAYS = 180
PUBLISHED = ROOT / "deploy" / "mcp-registry"

# registry name -> (folder under deploy/mcp-registry, remote URL, the registry version this declares)
ENTRIES = {
    "dev.modelmarket/mcp-security": ("security", "https://modelmarket.dev/tools/mcp/security", "1.0.4"),
}
# registry name -> the repository member of the new version (None drops it)
REPOSITORY = {
    "dev.modelmarket/mcp-security": None,
}


def _post(url: str, body: dict, sid: str | None = None, proto: str | None = None) -> tuple[str, str | None]:
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream",
               "User-Agent": "modelmarket-addon-declaration/1"}
    if sid:
        headers["Mcp-Session-Id"] = sid
    if proto:
        headers["MCP-Protocol-Version"] = proto
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers)
    with urllib.request.urlopen(req, timeout=30) as r:
        raw = r.read().decode()
        sid = r.headers.get("Mcp-Session-Id") or sid
        if r.headers.get("Content-Type", "").startswith("text/event-stream"):
            data = [line[5:].strip() for line in raw.splitlines() if line.startswith("data:")]
            raw = data[-1] if data else ""
        return raw, sid


def live_tools(url: str) -> list[dict]:
    raw, sid = _post(url, {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {
        "protocolVersion": "2025-11-25", "capabilities": {},
        "clientInfo": {"name": "modelmarket-addon-declaration", "version": "1"}}})
    proto = json.loads(raw)["result"]["protocolVersion"]
    try:
        _post(url, {"jsonrpc": "2.0", "method": "notifications/initialized"}, sid, proto)
    except Exception:
        pass
    tools: list[dict] = []
    cursor, page = None, 0
    while True:
        raw, sid = _post(url, {"jsonrpc": "2.0", "id": 2 + page, "method": "tools/list",
                               "params": {"cursor": cursor} if cursor else {}}, sid, proto)
        result = json.loads(raw)["result"]
        tools += result.get("tools", [])
        cursor, page = result.get("nextCursor"), page + 1
        if not cursor:
            return tools
        if page > 50:
            raise RuntimeError(f"{url}: more than 50 pages")


def histor_computed(url: str, tools: list[dict]) -> str | None:
    """The contract digest HISTOR computes for this tool list (its /check, which reads nothing itself)."""
    req = urllib.request.Request("https://histor.modelmarket.dev/api/v1/check",
                                 data=json.dumps({"endpoint": url, "tools": tools}).encode(),
                                 headers={"Content-Type": "application/json",
                                          "User-Agent": "modelmarket-addon-declaration/1"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return (json.load(r).get("query") or {}).get("toolSetDigest")


def histor_digests(name: str, url: str) -> tuple[str | None, str | None]:
    sid = hashlib.sha256(f"{name}\n{url}".encode()).hexdigest()[:16]
    with urllib.request.urlopen(f"https://histor.modelmarket.dev/api/v1/servers/{sid}", timeout=30) as r:
        doc = json.load(r)
    server = doc.get("server", doc)
    return server.get("toolSetDigest"), server.get("toolExtrasDigest") or None


def key_records() -> list[ad.Record]:
    with urllib.request.urlopen(f"https://{DOMAIN}/.well-known/mcp-registry-auth", timeout=30) as r:
        return ad.parse_records(r.read().decode())


def _slug(name: str) -> str:
    return name.replace("/", "__")


def prepare(issued: str) -> None:
    when = ad.instant(issued)
    if when is None:
        raise SystemExit("--issued must look like 2026-11-28T09:40:00Z (take it from a server clock)")
    expires = (when + timedelta(days=VALID_DAYS)).strftime("%Y-%m-%dT%H:%M:%SZ")
    records = [r for r in key_records() if r.kind == "MCPv1" and r.alg == "ed25519"]
    if len(records) != 1:
        raise SystemExit(f"expected one ed25519 MCPv1 record at {DOMAIN}, found {len(records)}")
    WORK.mkdir(parents=True, exist_ok=True)
    for name, (folder, url, version) in ENTRIES.items():
        tools = live_tools(url)
        contract, extras = tsd.digests(json.dumps({"tools": tools}))
        computed = histor_computed(url, tools)
        if contract != computed:
            raise SystemExit(f"{name}: reference digest {contract} differs from HISTOR's {computed}")
        try:
            recorded = histor_digests(name, url)[0]
        except Exception:  # not read by HISTOR (not listed in the registry yet)
            recorded = None
        note = "HISTOR's reading equal" if recorded == contract else f"HISTOR's last reading {recorded} (older set or not read)"
        statement = {
            "spec": ad.FORMAT_02,
            "name": name,
            "version": version,
            "toolSetDigest": {"spec": ad.DIGEST_SPEC, "contract": contract, "extras": extras},
            "remotes": [{"type": "streamable-http", "url": url}],
            "contact": CONTACT,
            "issuedAt": issued,
            "expiresAt": expires,
            "key": {"method": "http", "domain": DOMAIN, "alg": "ed25519", "id": records[0].id},
            # A placeholder so check_members sees every member; signing_input drops it.
            "signature": base64.b64encode(bytes(64)).decode(),
        }
        ad.check_members(statement)
        (WORK / f"{_slug(name)}.statement.json").write_text(json.dumps(statement, indent=2) + "\n")
        (WORK / f"{_slug(name)}.input").write_bytes(ad.signing_input(statement))
        print(f"{name}: {len(tools)} tools, contract {contract}, extras {extras}; {note}")
    print(f"unsigned statements and signing inputs in {WORK}")


def assemble() -> None:
    records = key_records()
    now = datetime.now(UTC)
    OUT.mkdir(parents=True, exist_ok=True)
    pointers = {}
    for name, (folder, url, version) in ENTRIES.items():
        statement = json.loads((WORK / f"{_slug(name)}.statement.json").read_text())
        signature = (WORK / f"{_slug(name)}.sig").read_bytes()
        if len(signature) != 64:
            raise SystemExit(f"{name}: signature is {len(signature)} bytes, not 64")
        statement["signature"] = base64.b64encode(signature).decode()
        body = (json.dumps(statement, indent=2, ensure_ascii=False) + "\n").encode()
        result = ad.verify(body, records, now=now)
        if result.state != "valid":
            raise SystemExit(f"{name}: {result.state} {result.reasons}")
        digest = result.hash
        path = f".well-known/addon-declaration/{name}/by-hash/{digest[7:]}.json"
        target = OUT / "www" / path.removeprefix(".well-known/")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body)
        pointer = {"url": f"https://{DOMAIN}/{path}", "hash": digest}
        pointers[name] = pointer
        manifest = json.loads((PUBLISHED / folder / "server.json").read_text())
        manifest = copy.deepcopy(manifest)
        manifest["version"] = version
        if REPOSITORY[name] is None:
            manifest.pop("repository", None)
        else:
            # keep the schema's member order: repository right after description
            manifest = {k: v for k, v in manifest.items() if k != "repository"}
            ordered = {}
            for k, v in manifest.items():
                ordered[k] = v
                if k == "description":
                    ordered["repository"] = REPOSITORY[name]
            manifest = ordered
        meta = manifest.setdefault("_meta", {}).setdefault("io.modelcontextprotocol.registry/publisher-provided", {})
        meta["addonDeclaration"] = pointer
        if json.loads(json.dumps(manifest["remotes"])) != [{"type": "streamable-http", "url": url}]:
            raise SystemExit(f"{name}: the manifest's remotes differ from the declaration's")
        dest = OUT / "server-json" / folder / "server.json"
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n")
        print(f"{name}: valid, {digest}")
    (OUT / "pointers.json").write_text(json.dumps(pointers, indent=2) + "\n")
    print(f"files to serve in {OUT / 'www'}, manifests in {OUT / 'server-json'}")


def main() -> None:
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("--issued", required=True)
    sub.add_parser("assemble")
    args = parser.parse_args()
    prepare(args.issued) if args.cmd == "prepare" else assemble()


if __name__ == "__main__":
    main()
