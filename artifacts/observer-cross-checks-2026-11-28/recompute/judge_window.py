import json, collections, datetime as dt
rows = json.load(open("rows.json"))
T = lambda s: dt.datetime.fromisoformat(s.replace("Z", "+00:00"))
res = {}
for line in open("all.out"):
    p = line.rstrip("\n").split("|")
    k, n_all, n_ok, n_dist, n_match, bad, prev, nxt, first = p
    r = rows[k]
    pd = prev.split(" ")[0] if prev else None; nd = nxt.split(" ")[0] if nxt else None
    if r["digest"] in (pd, nd): v = "agree"
    elif int(n_match): v = "agree_nearby"
    elif int(n_ok) == 0: v = "histor_no_digest"
    else: v = "disagree"
    why = ""
    if v == "histor_no_digest":
        if first and first > r["read_at"]: why = "first HISTOR read is later"
        elif int(n_all) == 0: why = "no read in window"
        else: why = "reads failed: " + ",".join(sorted(set(bad.split(","))))
    res[k] = dict(r, true=v, why=why, n_all=int(n_all), n_ok=int(n_ok), n_dist=int(n_dist), prev=prev, next=nxt,
                  first=r["verdicts"][0][1], last=r["verdicts"][-1][1], first_day=r["verdicts"][0][0])
json.dump(res, open("rejudged.json", "w"))
for src in ("cc-feed", "cc-list", "mtl"):
    R = [x for x in res.values() if x["src"] == src]
    print("==", src, len(R), "rows,", len({x["id"] for x in R}), "servers")
    print("  true:", dict(collections.Counter(x["true"] for x in R)))
    print("  first reported:", dict(collections.Counter(x["first"] for x in R)))
    print("  last reported:", dict(collections.Counter(x["last"] for x in R)))
    print("  last reported -> true:", {a + ">" + b: c for (a, b), c in sorted(collections.Counter((x["last"], x["true"]) for x in R).items())})
    print("  first reported -> true:", {a + ">" + b: c for (a, b), c in sorted(collections.Counter((x["first"], x["true"]) for x in R).items())})
    nd = [x for x in R if x["true"] == "histor_no_digest"]
    c = collections.Counter(w.split(":")[0] if w.startswith("reads") else w for w in (x["why"] for x in nd))
    print("  no digest why:", dict(c))
    st = collections.Counter()
    for x in nd:
        if x["why"].startswith("reads failed"):
            for s in x["why"].split(": ")[1].split(","): st[s] += 1
    print("  failed-read statuses:", st.most_common(8))
    # age of the peer's read when first compared
    ages = [(T(x["first_day"] + "T12:00:00Z") - T(x["read_at"])).total_seconds() / 86400 for x in R]
    b = collections.Counter("<=3d" if a <= 3 else "3-8d" if a <= 8 else ">8d" for a in ages); print("  age at first comparison:", dict(b))
    wrong = [x for x in R if x["first"] != x["true"]]
    print("  first reported != true:", len(wrong), dict(collections.Counter("<=3d" if (T(x["first_day"] + "T12:00:00Z") - T(x["read_at"])).total_seconds() / 86400 <= 3 else ">3d" for x in wrong)))
