import json, sys, datetime as dt
res = json.load(open("rejudged.json")); ks = sorted((k for k, x in res.items() if x["true"] == "histor_no_digest"), key=int)
a, b = int(sys.argv[1]), int(sys.argv[2])
if a == -1: print(len(ks)); sys.exit()
f = lambda y: y.strftime("%Y-%m-%dT%H:%M:%SZ")
vals = []
for k in ks[a:b]:
    r = res[k]; x = dt.datetime.fromisoformat(r["read_at"].replace("Z", "+00:00")).astimezone(dt.timezone.utc)
    vals.append("(%s,'%s','%s')" % (k, r["id"], f(x)))
if not vals: sys.exit()
print("""SET default_transaction_read_only = on; SET statement_timeout = '90s';
WITH r(k, tid, t) AS (VALUES
%s
)
SELECT r.k,
 coalesce((SELECT o.toolset || ' ' || o.observed_at FROM observations o WHERE o.target_id=r.tid AND o.observed_at <= r.t AND o.toolset IS NOT NULL ORDER BY o.observed_at DESC LIMIT 1), ''),
 coalesce((SELECT o.toolset || ' ' || o.observed_at FROM observations o WHERE o.target_id=r.tid AND o.observed_at > r.t AND o.toolset IS NOT NULL ORDER BY o.observed_at ASC LIMIT 1), '')
FROM r ORDER BY r.k;""" % ",\n".join(vals))
