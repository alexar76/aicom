import json, sys
kit, og_path, out = sys.argv[1], sys.argv[2], sys.argv[3]
report = json.load(open(kit + "/report.json")); review = json.load(open(kit + "/review.json")); og = json.load(open(og_path))
name = {op["id"]: op["toolName"] for op in report["operations"]}
assert set(name) == set(review["entries"]), "ids differ"
base = "https://github.com/alexar76/aimarket-oracle-gateway/blob/%s/" % og["sha"]
n = {"review": 0, "inherit": 0}
for op_id, entry in review["entries"].items():
    tool = name[op_id]; f, line = og["lines"][tool][0]
    entry["evidenceUrl"] = "%s%s#L%d" % (base, f, line)
    entry["reviewed"] = True
    if tool == "list_oracle_capabilities":
        entry["state"] = "inherit"
        entry["riskClasses"] = ["execution"]
        entry["rationale"] = "Returns the catalogue compiled into the package (tool names, capability ids, prices): it takes no arguments, makes no network call and no payment. Guard's existing handling is kept."
        entry["saferAlternative"] = "None needed: the tool only reads the package's own catalogue."
    else:
        entry["state"] = "review"
        entry["riskClasses"] = ["execution", "network_egress"]
        entry["rationale"] = "Sends the call's arguments to the configured AIMarket hub or oracle URL (AIMARKET_HUB_URL or AIMARKET_ORACLE_URL) and is a metered paid call; the price is stated in the tool description and in list_oracle_capabilities. A review shows the destination and the cost before the call."
        entry["saferAlternative"] = "Call list_oracle_capabilities first to see the price, and check which hub or oracle URL the server is configured with before approving."
    n[entry["state"]] += 1
json.dump(review, open(out, "w"), indent=2, sort_keys=True); open(out, "a").write("\n")
print(n)
