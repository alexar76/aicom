#!/usr/bin/env bash
# pack.sh OUT.zip: everything the laptop needs, in one archive. LAPTOP.md goes in as CLAUDE.md, the name Claude Code reads.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"; out="$(cd "$(dirname "$1")" && pwd)/$(basename "$1")"
tmp="$(mktemp -d)"; trap 'rm -rf "$tmp"' EXIT
mkdir "$tmp/version-lab"
"$here/build.sh" "$tmp/version-lab/version-lab-setup.sh"
cp "$here/studies/LAPTOP.md" "$tmp/version-lab/CLAUDE.md"
cp "$here/drift.py" "$here"/studies/{calls.py,tools.jsonl,readonly.jsonl,clock.jsonl,deps.jsonl} "$tmp/version-lab/"
rm -f "$out"; (cd "$tmp" && zip -q -r -X "$out" version-lab)
unzip -l "$out"
