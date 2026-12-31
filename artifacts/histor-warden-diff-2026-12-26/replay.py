"""Replay the saved Formguide contract change through a local HISTOR and WARDEN CI step."""

from __future__ import annotations

import argparse
import copy
import json
import os
import socket
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import httpx
import uvicorn
from fastapi import Request, Response
from fastapi.responses import JSONResponse
from histor.app import create_app
from histor.config import load_settings
from histor.logbook import STH_TYPE, verify_document
from histor.mcpclient import McpReader
from histor.netguard import PinnedTarget
from histor.registry import Target, target_id
from histor.service import build
from histor.subject import REGISTRY_OFFICIAL, tool_set_digest

from awr import canonical_sri, canonicalize
from histor import diffing, merkle

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SOURCE = HERE / "source"
HISTOR_DID = "did:key:z6Mko1qrqDuDGZmbYanhUTadkRZ5JUWPfY7mUnZVcjPaVc3u"
REPLAY_HOST = "replay.formguide.dev"


def load(path):
    return json.loads(path.read_text())


def verify_evidence(record, read_side, did):
    head = record["sth"]
    assert head["log"] == did and verify_document(head, did, STH_TYPE), "untrusted head"
    entries, labels, indices = [], [], []
    for role in ("before", "after"):
        side = record[role]
        tools, descriptor, label, proof = read_side(role, side)
        subject = label["credentialSubject"]
        assert tool_set_digest(tools)[0] == side["toolSetDigest"], "tool set digest mismatch"
        assert subject["mcpTrustLabel"]["toolSet"]["digestSRI"] == descriptor["toolSet"]["digestSRI"] == side["toolSetDigest"]
        assert canonical_sri(descriptor) == subject["verifiedWork"]["digestSRI"] == side["subjectDigest"]
        assert descriptor["artifact"]["endpoint"] == record["target"]["endpoint"]
        assert descriptor["server"]["name"] == record["target"]["name"]
        assert proof["sth"] == head and proof["labelId"] == label["id"]
        leaf = merkle.leaf_hash(canonicalize(label))
        assert merkle.verify_inclusion(leaf, proof["leafIndex"], head["treeSize"],
                                       [bytes.fromhex(value) for value in proof["inclusionProof"]],
                                       bytes.fromhex(head["rootHash"]))
        entries.append(tools)
        labels.append(label)
        indices.append(proof["leafIndex"])
    prior = labels[1]["credentialSubject"]["mcpTrustLabel"]["priorLabel"]
    assert indices[0] < indices[1]
    assert prior["id"] == labels[0]["id"] and prior["digestSRI"] == canonical_sri(labels[0])
    expected = diffing.tool_set_diff(*entries, [tool["name"] for tool in entries[0]],
                                     [tool["name"] for tool in entries[1]])
    for field in ("added", "removed", "modified"):
        assert record["summary"][field] == expected[field], f"{field} diff mismatch"


def verify_source(change):
    manifest = load(SOURCE / "source-manifest.json")
    record = {"type": "histor.change-evidence/v1", "changeId": change["id"],
              "target": {"id": change["target_id"], "name": change["name"], "endpoint": change["endpoint"]},
              "digestProfile": "mcp-tool-set-digest/1", "sth": load(SOURCE / "signed-head.json"),
              "summary": change["summary"]}
    for role, prefix in (("before", "from"), ("after", "to")):
        observed = manifest["scope"]["observations"][role]
        record[role] = {
            "toolSetDigest": change[f"{prefix}_toolset"], "subjectDigest": change[f"{prefix}_subject"],
            "observedAt": observed["lastObserved"], "protocolVersion": observed["protocolVersion"],
            "serverVersion": observed["serverVersion"], "packageVersion": change[f"{prefix}_package_version"],
            "labelId": observed["labelId"], "labelObservedAt": observed["labelObservedAt"],
            **{name: manifest["files"][f"{role}{suffix}.json"]["url"] for name, suffix in
               (("toolSetUrl", ""), ("descriptorUrl", ".descriptor"), ("labelUrl", ".label"), ("proofUrl", ".proof"))},
        }

    def read_side(role, _):
        return [load(SOURCE / f"{role}{suffix}.json") for suffix in ("", ".descriptor", ".label", ".proof")]

    verify_evidence(record, read_side, HISTOR_DID)
    return record


def replay(work: Path, listen: socket.socket, report_dir: Path):
    port = listen.getsockname()[1]
    base = f"http://127.0.0.1:{port}"
    endpoint = f"http://{REPLAY_HOST}:{port}/mcp"
    change = load(SOURCE / "change.json")
    verify_source(change)
    manifest = load(SOURCE / "source-manifest.json")
    name = change["name"]
    replay_target = Target(target_id(name, endpoint), name, endpoint, "streamable-http", REGISTRY_OFFICIAL,
                           "Formguide contract replay", None, "1.0.0", None, None, None)
    state = SimpleNamespace(tools=load(SOURCE / "before.json"), at=manifest["scope"]["observations"]["before"]["lastObserved"])

    def call(message):
        info = {"name": "formguide", "version": "1.0.0"}
        method = message["method"]
        if method == "notifications/initialized":
            return 202, None
        if method == "initialize":
            result = {"serverInfo": info, "protocolVersion": "2026-07-28", "capabilities": {"tools": {}}}
        elif method == "server/discover":
            result = {"supportedVersions": ["2026-07-28"], "capabilities": {"tools": {}}}
        elif method == "tools/list":
            result = {"tools": state.tools}
        else:
            return 200, {"jsonrpc": "2.0", "id": message.get("id"), "error": {"code": -32601, "message": "Replay is metadata-only"}}
        result["_meta"] = {"io.modelcontextprotocol/serverInfo": info}
        return 200, {"jsonrpc": "2.0", "id": message["id"], "result": result}

    def mcp_transport(request):
        if str(request.url) != f"{base}/mcp" or request.method != "POST":
            return httpx.Response(404)
        status, body = call(json.loads(request.content))
        return httpx.Response(status, json=body) if body else httpx.Response(status)

    scanner_dir = os.environ.get("HISTOR_REPLAY_SCANNER_DIR", str(ROOT / "histor/scanner"))
    with patch.dict(os.environ, {"HISTOR_DATA_DIR": str(work / "data"), "HISTOR_PUBLIC_BASE": base,
                                 "HISTOR_ALLOW_PRIVATE_TARGETS": "1", "HISTOR_SCANNER_DIR": scanner_dir,
                                 "HISTOR_CRAWL_INTERVAL_S": "0", "HISTOR_REMOTE_INTERVAL_S": "0",
                                 "HISTOR_CRAWL_ON_START": "0"}, clear=True):
        settings = load_settings()
    services = build(settings, crawler_kwargs={
        "clock": lambda: state.at, "harvest_fn": lambda _: [replay_target],
        "reader": McpReader(timeout=5, allow_private=True, transport=httpx.MockTransport(mcp_transport)),
    })
    app = create_app(services)

    @app.post("/mcp")
    async def mcp(request: Request):
        status, body = call(await request.json())
        return JSONResponse(body, status_code=status) if body else Response(status_code=status)

    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    runner = threading.Thread(target=server.run, kwargs={"sockets": [listen]}, daemon=True)

    def crawl(expected):
        pinned = PinnedTarget(f"{base}/mcp", f"{REPLAY_HOST}:{port}", None, "127.0.0.1")
        with patch("histor.mcpclient.resolve_public", return_value=pinned):
            services.crawler.run()
        target = services.store.target(replay_target.id)
        assert target["current_toolset"] == expected, (target["last_status"], target["last_detail"])

    try:
        crawl(change["from_toolset"])
        runner.start()
        deadline = time.monotonic() + 10
        while not server.started:
            assert runner.is_alive() and time.monotonic() < deadline, "HISTOR did not start"
            time.sleep(0.05)
        run_ci(work, base, endpoint)
        state.tools = load(SOURCE / "after.json")
        state.at = manifest["scope"]["observations"]["after"]["lastObserved"]
        crawl(change["to_toolset"])
        result, summary = run_ci(work, base, endpoint, changed=True)
        url = result["servers"][0]["lock"]["evidenceUrl"]
        assert url.startswith(f"{base}/api/v1/changes/") and url.endswith("/evidence") and url in summary
        with httpx.Client(base_url=base, trust_env=False) as client:
            def read(path):
                response = client.get(path)
                response.raise_for_status()
                return response.json()

            record = read(url)
            assert record["before"]["toolSetDigest"] == change["from_toolset"]
            assert record["after"]["toolSetDigest"] == change["to_toolset"]
            assert all(record[side]["protocolVersion"] == "2026-07-28" for side in ("before", "after"))
            assert record["summary"]["modified"] == change["summary"]["modified"]

            def read_side(_, item):
                return [read(item[key]) for key in ("toolSetUrl", "descriptorUrl", "labelUrl", "proofUrl")]

            verify_evidence(record, read_side, services.key.did)
            tampered = copy.deepcopy(record)
            tampered["summary"]["modified"] = []
            try:
                verify_evidence(tampered, read_side, services.key.did)
            except AssertionError as error:
                assert str(error) == "modified diff mismatch"
            else:
                raise AssertionError("the verifier accepted a modified diff")
        report_dir.mkdir(parents=True, exist_ok=True)
        (report_dir / "evidence.json").write_text(json.dumps(record, indent=2) + "\n")
        (report_dir / "ci-summary.md").write_text(summary)
        print("CI before=0 and after=1. HISTOR JSON, both inclusion proofs and diff verified. Tampered diff rejected.")
    finally:
        if runner.is_alive():
            server.should_exit = True
            runner.join(10)
        services.close()


def run_ci(work, base, endpoint, *, changed=False):
    cli = ROOT / "warden/dist/mcp-server.js"
    entry = work / "warden-replay.mjs"
    entry.write_text(f"""
import dns from 'node:dns';
import {{ syncBuiltinESMExports }} from 'node:module';
dns.lookup = (host, opts, callback) => {{
  if (host !== {json.dumps(REPLAY_HOST)}) throw new Error('Unexpected DNS in replay');
  callback(null, [{{address: '127.0.0.1', family: 4}}]);
}};
syncBuiltinESMExports();
if (process.argv.includes('--histor')) process.argv.push('--histor-url', {json.dumps(base)});
await import({json.dumps(cli.as_uri())});
""")
    config = work / ".mcp.json"
    config.write_text(json.dumps({"mcpServers": {"formguide": {"url": endpoint}}}))
    env = {**os.environ, "CI": "true", "GITHUB_ACTIONS": "true", "RUNNER_TEMP": str(work),
           "WARDEN_BIN": str(entry), "WARDEN_VERSION": "0.44.0", "WARDEN_PUBLIC_ONLY": "false",
           "WARDEN_LOCK": "warden.lock.json", "WARDEN_REQUIRE_LOCK": "true", "WARDEN_HISTOR": "true",
           "GITHUB_STEP_SUMMARY": str(work / "job-summary.md"), "GITHUB_OUTPUT": str(work / "job-output.txt")}
    if not changed:
        subprocess.run(["node", str(entry), "scan", "--project", "--lock", "warden.lock.json", "--update-lock"],
                       cwd=work, env=env, check=True, timeout=30)
    (work / "job-summary.md").write_text("")
    result = subprocess.run(["bash", str(ROOT / "warden/action/run.sh")], cwd=work, env=env, timeout=30)
    assert result.returncode == int(changed), f"unexpected CI exit {result.returncode}"
    report = load(work / "warden-report.json")
    summary = (work / "job-summary.md").read_text()
    assert report["summary"]["blocked"] == int(changed)
    if changed:
        assert any(finding["code"] == "TOOL_DEF_DRIFT" for finding in report["servers"][0]["findings"])
    return report, summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source-only", action="store_true", help="verify the archived production evidence and print its JSON")
    parser.add_argument("--output", type=Path, default=HERE / "stage", help="write the local replay reports here")
    args = parser.parse_args()
    if args.source_only:
        print(json.dumps(verify_source(load(SOURCE / "change.json")), indent=2))
    else:
        with tempfile.TemporaryDirectory(prefix="histor-warden-diff-") as temp, socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            listener.listen()
            replay(Path(temp), listener, args.output)
