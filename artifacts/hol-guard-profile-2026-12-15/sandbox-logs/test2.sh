set -u
R=/work/repo/hol-guard-c7eb068f95df5edbbc8ecb63f319b1263b5cc95b
SP=/work/venv/lib/python3.12/site-packages/codex_plugin_scanner
cd $R
/work/venv/bin/python - <<'PY'
import json, jsonschema
schema = json.load(open("contracts/mcp-servers/contribution.v1.schema.json"))
doc = json.load(open("contributions/mcp-servers/mcp.aimarket-oracle-gateway.json"))
jsonschema.Draft202012Validator.check_schema(schema)
errs = sorted(jsonschema.Draft202012Validator(schema).iter_errors(doc), key=lambda e: list(e.path))
print("schema errors:", len(errs), [e.message[:120] for e in errs[:5]])
import collections
print("tools:", len(doc["tools"]), collections.Counter(t["state"] for t in doc["tools"]), "risks:", doc["riskClasses"], "launch:", doc["launch"])
PY
echo "generated data in the wheel: $(ls $SP/guard/contracts/data/extensions 2>/dev/null | tr '\n' ' ')"
echo "same folder in the source tree: $(ls src/codex_plugin_scanner/guard/contracts/data/extensions 2>/dev/null | tr '\n' ' ')"
mkdir -p src/codex_plugin_scanner/guard/contracts/data/extensions
for f in $(ls $SP/guard/contracts/data/extensions); do [ -e src/codex_plugin_scanner/guard/contracts/data/extensions/$f ] || cp $SP/guard/contracts/data/extensions/$f src/codex_plugin_scanner/guard/contracts/data/extensions/ && echo "borrowed $f"; done
PYTHONPATH=$R/src /work/venv/bin/python -m pytest -q --no-header -p no:cacheprovider tests/test_guard_mcp_server_contribution.py > /work/pytest2.out 2>&1; echo "pytest exit=$?"
tail -14 /work/pytest2.out | cut -c1-260
