#!/usr/bin/env bash
# Record tests/warden_scan_expected.json: what agents/warden-scan/src/entry.ts answers for each case in
# tests/warden_scan_cases.json when esbuild bundles it for Node, with Node's own crypto, Buffer and TextDecoder
# (not the sandbox shims). tests/test_warden_scan.py holds the QuickJS bundle (handler.js) to these answers byte
# for byte, so run this after build_warden_scan.sh whenever WARDEN changes, and read the diff before committing.
#
#   ESBUILD=/path/to/esbuild scripts/record_warden_scan_expected.sh
set -euo pipefail
here="$(cd "$(dirname "$0")/.." && pwd)"
agent="$here/agents/warden-scan"
warden="$here/../warden"
esbuild="${ESBUILD:-esbuild}"
version="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["version"])' "$warden/package.json")"
tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT
cd "$here"
"$esbuild" "$agent/src/entry.ts" --bundle --format=esm --platform=node --target=node20 --log-level=warning \
  --define:WARDEN_VERSION="\"$version\"" --outfile="$tmp/entry.mjs"
node --input-type=module -e '
  const [bundle, cases, out] = process.argv.slice(1);
  const { handle } = await import(bundle);
  const fs = await import("node:fs");
  const answers = [];
  // The version is left out: the test reads it from the bundle header and checks it separately.
  for (const c of JSON.parse(fs.readFileSync(cases, "utf8"))) { const a = await handle(c); delete a.warden; answers.push(a); }
  fs.writeFileSync(out, JSON.stringify(answers, null, 1) + "\n");
' "$tmp/entry.mjs" "$here/tests/warden_scan_cases.json" "$here/tests/warden_scan_expected.json"
echo "tests/warden_scan_expected.json: $(python3 -c 'import json,sys; print(len(json.load(open(sys.argv[1]))))' "$here/tests/warden_scan_expected.json") answers, WARDEN $version"
