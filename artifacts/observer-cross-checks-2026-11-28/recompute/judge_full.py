import json, collections, datetime as dt
res = json.load(open("rejudged.json"))
T = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
far = {}
for line in open("far.out"):
    k, p, n = line.rstrip("\n").split("|"); far[k] = (p, n)
for k, x in res.items():
    v = x["true"]
    if k in far:
        p, n = far[k]; x["prev_any"], x["next_any"] = p, n
        if x["digest"] in (p.split(" ")[0] if p else None, n.split(" ")[0] if n else None):
            v = "agree"   # the script's rule: the nearest read on either side counts, at any distance
    x["full"] = v
json.dump(res, open("final.json", "w"))
for src in ("cc-feed", "cc-list", "mtl"):
    R = [x for x in res.values() if x["src"] == src]
    full = collections.Counter(x["full"] for x in R); last = collections.Counter(x["last"] for x in R); first = collections.Counter(x["first"] for x in R)
    print("==", src, len(R), "rows", len({x["id"] for x in R}), "servers")
    print("  full history:", dict(full)); print("  published first:", dict(first)); print("  published last :", dict(last))
    print("  published last -> full:", {a + ">" + b: c for (a, b), c in sorted(collections.Counter((x["last"], x["full"]) for x in R).items()) if a != b})
    print("  published first -> full:", {a + ">" + b: c for (a, b), c in sorted(collections.Counter((x["first"], x["full"]) for x in R).items()) if a != b})
    both = full["agree"] + full["agree_nearby"] + full["disagree"]
    print("  both sides have a digest: %d; agree %d = %.2f%%; disagree %d rows on %d servers" % (both, full["agree"], 100 * full["agree"] / both, full["disagree"], len({x["id"] for x in R if x["full"] == "disagree"})))
    nd = [x for x in R if x["full"] == "histor_no_digest"]
    c = collections.Counter()
    for x in nd:
        w = x["why"]
        if w.startswith("reads failed"):
            sts = set(w.split(": ")[1].split(","))
            w = "robots" if sts & {"robots-disallowed", "robots-unreachable"} else "other failed read"
        c[w] += 1
    print("  no digest:", dict(c), "servers", len({x["id"] for x in nd}))
dis = [x for x in res.values() if x["full"] == "disagree"]
print("== all disagreements:", len(dis))
for x in sorted(dis, key=lambda x: (x["src"], x["name"], x["read_at"])):
    print(" ", x["src"], x["name"], x["read_at"][:16], "theirs", x["digest"][7:13], "| distinct in window", x["n_dist"], "reads", x["n_ok"], "| prev", x.get("prev_any", x["prev"])[7:13], x.get("prev_any", x["prev"])[-20:-4], "| next", x.get("next_any", x["next"])[7:13], x.get("next_any", x["next"])[-20:-4])
