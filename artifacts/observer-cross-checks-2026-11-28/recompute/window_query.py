import json, sys, datetime as dt
rows = json.load(open("rows.json")); lo_i, hi_i = int(sys.argv[1]), int(sys.argv[2])
vals = []
f = lambda y: y.strftime("%Y-%m-%dT%H:%M:%SZ")
for k in sorted(rows, key=int)[lo_i:hi_i]:
    r = rows[k]; x = dt.datetime.fromisoformat(r["read_at"].replace("Z", "+00:00")).astimezone(dt.timezone.utc)
    vals.append("(%s,'%s','%s','%s','%s','%s')" % (k, r["id"], f(x), f(x - dt.timedelta(hours=24)), f(x + dt.timedelta(hours=24)), r["digest"]))
print("""SET default_transaction_read_only = on; SET statement_timeout = '90s';
WITH r(k, tid, t, lo, hi, d) AS (VALUES
%s
)
SELECT r.k, w.n_all, w.n_ok, w.n_dist, w.n_match, w.bad,
 coalesce((SELECT o.toolset || ' ' || o.observed_at FROM observations o WHERE o.target_id=r.tid AND o.observed_at <= r.t AND o.observed_at >= r.lo AND o.toolset IS NOT NULL ORDER BY o.observed_at DESC LIMIT 1), ''),
 coalesce((SELECT o.toolset || ' ' || o.observed_at FROM observations o WHERE o.target_id=r.tid AND o.observed_at > r.t AND o.observed_at <= r.hi AND o.toolset IS NOT NULL ORDER BY o.observed_at ASC LIMIT 1), ''),
 coalesce((SELECT min(o.observed_at) FROM observations o WHERE o.target_id=r.tid), '')
FROM r, LATERAL (SELECT count(*) n_all, count(o.toolset) n_ok, count(DISTINCT o.toolset) n_dist,
   count(*) FILTER (WHERE o.toolset = r.d) n_match,
   coalesce(string_agg(DISTINCT o.status, ',') FILTER (WHERE o.toolset IS NULL), '') bad
   FROM observations o WHERE o.target_id=r.tid AND o.observed_at BETWEEN r.lo AND r.hi) w
ORDER BY r.k;""" % ",\n".join(vals))
