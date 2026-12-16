set -u
cd /work
R=/work/repo/hol-guard-c7eb068f95df5edbbc8ecb63f319b1263b5cc95b
echo "default descriptions already in their catalogue: $(grep -l 'Conservative operation knowledge compiled from a contributor inventory' $R/contributions/mcp-servers/*.json | wc -l) of $(ls $R/contributions/mcp-servers/*.json | wc -l)"
/work/venv/bin/hol-guard extensions apply /work/kit2 --repo $R --json > plan.json 2> plan.err; echo "plan exit=$?"
/work/venv/bin/python - <<'PY'
import json
p = json.load(open("/work/plan.json"))
print("keys:", list(p.keys()))
def walk(o, depth=0):
    if isinstance(o, dict):
        for k, v in o.items():
            if isinstance(v, (dict, list)) and depth < 2: print("  " * depth + k + ":"); walk(v, depth + 1)
            else: print("  " * depth + "%s = %s" % (k, str(v)[:150]))
    elif isinstance(o, list):
        for v in o[:14]:
            print("  " * depth + "- " + (json.dumps(v)[:230] if not isinstance(v, str) else v[:230]))
walk(p)
PY
