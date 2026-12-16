set -u
cd /work
R=/work/repo/hol-guard-c7eb068f95df5edbbc8ecb63f319b1263b5cc95b
/work/venv/bin/hol-guard extensions apply /work/kit2 --repo $R --expected-plan 248f6cd87de4797ab4653fe77f7212866680032d10910f3b97dad5fbf9d7f3de --write > write.out 2>&1; echo "apply --write exit=$?"; tail -3 write.out | cut -c1-200
echo "authoring folders for MCP profiles in their repo: $(ls -d $R/contributions/authoring/mcp.* 2>/dev/null | wc -l)"
for d in $(ls -d $R/contributions/authoring/mcp.* 2>/dev/null | grep -v aimarket | head -4); do n=$(basename $d); /work/venv/bin/python - "$R" "$n" <<'PY'
import json, sys, hashlib, os
R, n = sys.argv[1], sys.argv[2]
c = json.load(open(os.path.join(R, "contributions/mcp-servers", n + ".json")))
rec = json.load(open(os.path.join(R, "contributions/authoring", n, "record.json")))
h = hashlib.sha256(open(os.path.join(R, "contributions/mcp-servers", n + ".json"), "rb").read()).hexdigest()
print(n, "| desc:", c["description"][:70], "| icon:", c["icon"].get("kind"), "| license:", c.get("license"), "| risks:", c["riskClasses"], "| record keys:", list(rec.keys())[:8], "| file hash in record:", h in json.dumps(rec))
PY
done
cat $R/contributions/authoring/mcp.aimarket-oracle-gateway/record.json | head -c 900; echo
cat $R/contracts/extensions/trust/command.mcp-aimarket-oracle-gateway.v1.json
cd $R && /work/venv/bin/python scripts/refresh_extension_artifacts.py --check-trust > /work/trust.out 2>&1; echo "check-trust exit=$?"; tail -4 /work/trust.out | cut -c1-220
