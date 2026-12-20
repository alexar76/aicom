import json, sys, hashlib, os
from jsonschema import Draft202012Validator
R = sys.argv[1]
schema = json.load(open(R + "/contracts/mcp-servers/contribution.v1.schema.json"))
doc = json.load(open(R + "/contributions/mcp-servers/mcp.aimarket-oracle-gateway.json"))
errs = sorted(Draft202012Validator(schema).iter_errors(doc), key=lambda e: list(e.path))
print("schema errors:", len(errs)); [print("  ", list(e.path), e.message[:160]) for e in errs[:5]]
print("operations in profile:", len(doc.get("operations", doc.get("tools", []))), "| id:", doc.get("id"), "| version:", doc.get("upstreamVersion") or doc.get("version"))
files = ["contracts/extensions/trust/command.mcp-aimarket-oracle-gateway.v1.json"] + ["contributions/authoring/mcp.aimarket-oracle-gateway/" + f for f in ("README.md", "discovery.json", "record.json", "report.json", "review.json")] + ["contributions/mcp-servers/mcp.aimarket-oracle-gateway.json"]
for f in files: print(hashlib.sha256(open(os.path.join(R, f), "rb").read()).hexdigest(), "", f)
