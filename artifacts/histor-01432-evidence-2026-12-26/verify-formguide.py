#!/usr/bin/env python3
"""Run the WARDEN action step against Formguide and verify the resulting public HISTOR proof."""

from __future__ import annotations

import argparse
import json
import os
import runpy
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
from histor.logbook import STH_TYPE, verify_document

from histor import merkle

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ARCHIVE = HERE.parent / "histor-warden-diff-2026-12-26"
DIST = ROOT / "warden/dist"
HISTOR = "https://histor.modelmarket.dev"
EXPECTED_PATH = "/api/v1/changes/1049608/evidence"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--preflight", action="store_true", help="check the live MCP digest before the HISTOR update")
    parser.add_argument("--package-version", help="use the public npm package instead of the local WARDEN build")
    parser.add_argument("--output", type=Path, help="directory for the report, summary and verified evidence")
    parser.add_argument("--before-sth", type=Path, default=HERE / "before-sth.json",
                        help="public signed log head saved before deployment")
    args = parser.parse_args()

    proof_tools = runpy.run_path(str(ARCHIVE / "replay.py"))
    change = json.loads((ARCHIVE / "source/change.json").read_text())
    proof_tools["verify_source"](change)
    endpoint = change["endpoint"]
    before = change["from_toolset"]
    after = change["to_toolset"]

    with tempfile.TemporaryDirectory(prefix="warden-formguide-ci-") as temp:
        work = Path(temp)
        config = work / ".mcp.json"
        config.write_text(json.dumps({"mcpServers": {"formguide": {"url": endpoint}}}) + "\n")
        # Generate the reviewed pin with WARDEN's regular lock writer and the original pre-change definitions.
        make_lock = f"""
import assert from 'node:assert/strict';
import {{readFile}} from 'node:fs/promises';
import {{lockEntryFor, writeLock, LOCK_VERSION}} from {json.dumps((DIST / "scan-lock.js").as_uri())};
import {{staticScanRulesetRef}} from {json.dumps((DIST / "static-scan.js").as_uri())};
import {{mtlToolSetDigest}} from {json.dumps((DIST / "mtl.js").as_uri())};
import {{listAllTools}} from {json.dumps((DIST / "tool-list.js").as_uri())};
const raw = await readFile({json.dumps(str(ARCHIVE / "source/before.json"))}, 'utf8');
const original = JSON.parse(raw);
const digest = mtlToolSetDigest(original);
assert.equal(digest, {json.dumps(before)});
const tools = await listAllTools(async () => ({{result: {{tools: original}}, bytes: Buffer.byteLength(raw)}}));
const server = {{id: 'formguide', name: 'formguide', transport: 'http', url: {json.dumps(endpoint)}}};
const entry = lockEntryFor(server, tools, digest, undefined, {json.dumps(change["observed_at"])});
await writeLock('warden.lock.json', {{
  lockfileVersion: LOCK_VERSION, generatedBy: 'WARDEN Formguide archived baseline',
  ruleset: staticScanRulesetRef(), servers: {{formguide: entry}}
}});
"""
        subprocess.run(["node", "--input-type=module", "-e", make_lock], cwd=work, check=True, timeout=30)
        env = os.environ.copy()
        env.pop("WARDEN_BIN", None)
        env.update({
            "CI": "true", "RUNNER_TEMP": str(work), "GITHUB_ACTIONS": "true",
            "GITHUB_STEP_SUMMARY": str(work / "ci-summary.md"),
            "GITHUB_OUTPUT": str(work / "ci-output.txt"),
            "WARDEN_STATE_DIR": str(work / "warden-state"),
            "WARDEN_CONFIG": str(config), "WARDEN_VERSION": args.package_version or "0.44.0",
            "WARDEN_LOCK": "warden.lock.json", "WARDEN_REQUIRE_LOCK": "true",
            "WARDEN_HISTOR": "true", "WARDEN_PUBLIC_ONLY": "true", "WARDEN_LAUNCH_STDIO": "false",
            "WARDEN_CLASSIFIER_URL_INPUT": "", "WARDEN_CLASSIFIER_MODEL_INPUT": "", "WARDEN_SARIF": "",
            "WARDEN_FAIL_ON": "high",
        })
        if not args.package_version:
            env["WARDEN_BIN"] = str(DIST / "mcp-server.js")
        status = subprocess.run(["bash", str(ROOT / "warden/action/run.sh")], cwd=work, env=env, timeout=90)
        report_raw = (work / "warden-report.json").read_text()
        report = json.loads(report_raw)
        summary = (work / "ci-summary.md").read_text()
        output = (work / "ci-output.txt").read_text()
        server, = report["servers"]
        assert status.returncode == 1 and server["status"] == "scanned", server
        assert server["mtlDigest"] == after, server["mtlDigest"]
        assert server["histor"]["targetId"] == change["target_id"], server["histor"]
        assert "TOOL_DEF_DRIFT" in {item["code"] for item in server["findings"]}
        assert "blocked=1" in output.splitlines() and "servers=1" in output.splitlines()
        evidence_url = server["lock"].get("evidenceUrl")
        print(f"CI exit=1, Formguide digest={after}, HISTOR evidence={evidence_url}")
        if args.preflight:
            return
        assert evidence_url == HISTOR + EXPECTED_PATH and evidence_url in summary

        with httpx.Client(base_url=HISTOR, trust_env=False, timeout=20) as client:
            def read(url, **params):
                absolute = urljoin(HISTOR, url)
                parts = urlsplit(absolute)
                assert parts.scheme == "https" and parts.netloc == urlsplit(HISTOR).netloc, absolute
                response = client.get(absolute, params=params or None, headers={"Cache-Control": "no-cache"})
                response.raise_for_status()
                return response.json()

            proof = read(evidence_url)
            assert proof["type"] == "histor.change-evidence/v1"
            assert proof["changeId"] == change["id"]
            assert proof["target"]["id"] == change["target_id"]
            assert proof["before"]["toolSetDigest"] == before and proof["after"]["toolSetDigest"] == after
            assert proof["summary"]["modified"] == change["summary"]["modified"]
            assert all(proof[side]["protocolVersion"] == "2026-07-28" for side in ("before", "after"))

            def read_side(_, item):
                return [read(item[key]) for key in ("toolSetUrl", "descriptorUrl", "labelUrl", "proofUrl")]

            did = proof_tools["HISTOR_DID"]
            proof_tools["verify_evidence"](proof, read_side, did)
            kept = json.loads(args.before_sth.read_text())
            current = read("/api/v1/log/sth")
            for label, head in (("saved", kept), ("current", current)):
                assert head["log"] == did and verify_document(head, did, STH_TYPE), f"Invalid {label} log signature"
            first, second = kept["treeSize"], current["treeSize"]
            assert current["treeSize"] >= proof["sth"]["treeSize"], "The current signed head predates the evidence"
            assert first <= second, "The log shrank across deployment"
            if first < second:
                consistency = read("/api/v1/log/proof/consistency", first=first, second=second)
                assert consistency["first"] == first and consistency["second"] == second
            else:
                consistency = {"first": first, "second": second, "proof": []}
            assert merkle.verify_consistency(
                first, second, [bytes.fromhex(value) for value in consistency["proof"]],
                bytes.fromhex(kept["rootHash"]), bytes.fromhex(current["rootHash"]),
            ), "The log history changed across deployment"
        print(f"Public HTTP 200; diff, both digests and both inclusion proofs verified at signed tree size {proof['sth']['treeSize']}.")
        print(f"Public signed heads are consistent across deployment: {first} → {second}.")
        if args.output:
            args.output.mkdir(parents=True, exist_ok=True)
            (args.output / "ci-summary.md").write_text(summary)
            (args.output / "ci-report.json").write_text(report_raw)
            (args.output / "public-evidence.json").write_text(json.dumps(proof, indent=2) + "\n")
            (args.output / "after-sth.json").write_text(json.dumps(current, indent=2) + "\n")
            (args.output / "rollout-consistency.json").write_text(json.dumps(consistency, indent=2) + "\n")


if __name__ == "__main__":
    main()
