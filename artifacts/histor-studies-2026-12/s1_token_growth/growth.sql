-- Study 1: does a server's tool list get more expensive over time?
-- Tokens: blob_features.tokens (name + description + input schema as compact JSON, o200k_base), the count our
-- 19 October article used. Per target: its first successful reading in the window and its last; both must have
-- at least one tool. "Long-lived" = first ok reading before 2026-10-15 and last ok reading after 2026-11-30, so
-- every compared pair spans at least 46 days. The three hosts that each serve over 1,000 endpoints from one catalogue (see study 3) are reported separately
-- (column `mass_host`).
\pset footer off
DROP TABLE IF EXISTS s1_span;
CREATE TABLE s1_span AS
SELECT t.id, CASE WHEN t.transport = 'stdio' THEN 'package' ELSE 'remote' END AS kind,
       (lower(split_part(split_part(t.endpoint, '://', 2), '/', 1)) IN ('agent-observatory-sensor.nolimit-observatory.workers.dev', 'gateway.pipeworx.io', 'api.mcp.ai')) AS mass_host,
       fo.observed_at AS first_at, ff.tokens AS first_tokens, ff.n_tools AS first_tools,
       lo.observed_at AS last_at, fl.tokens AS last_tokens, fl.n_tools AS last_tools
FROM targets t
CROSS JOIN LATERAL (SELECT o.observed_at, o.toolset FROM observations o WHERE o.target_id = t.id AND o.status = 'ok'
                    AND o.toolset IS NOT NULL ORDER BY o.observed_at LIMIT 1) fo
CROSS JOIN LATERAL (SELECT o.observed_at, o.toolset FROM observations o WHERE o.target_id = t.id AND o.status = 'ok'
                    AND o.toolset IS NOT NULL ORDER BY o.observed_at DESC LIMIT 1) lo
JOIN blob_features ff ON ff.digest = fo.toolset
JOIN blob_features fl ON fl.digest = lo.toolset
WHERE t.delisted = 0 AND ff.n_tools > 0 AND fl.n_tools > 0;

SELECT kind, mass_host, count(*) AS long_lived,
       count(*) FILTER (WHERE last_tokens > first_tokens) AS grew,
       count(*) FILTER (WHERE last_tokens < first_tokens) AS shrank,
       count(*) FILTER (WHERE last_tokens = first_tokens) AS same,
       sum(first_tokens) AS first_total, sum(last_tokens) AS last_total,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY first_tokens) AS first_median,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY last_tokens) AS last_median,
       count(*) FILTER (WHERE last_tokens >= 2 * first_tokens) AS doubled_or_more,
       count(*) FILTER (WHERE last_tools > first_tools) AS more_tools,
       count(*) FILTER (WHERE last_tools = first_tools AND last_tokens > first_tokens) AS same_tools_more_tokens
FROM s1_span WHERE first_at < '2026-10-15' AND last_at >= '2026-11-30T14:02:00Z'
GROUP BY ROLLUP (kind, mass_host) ORDER BY 1, 2;

-- Size of the change for the ones that grew (remote and package, pipeworx left out).
SELECT kind, CASE WHEN last_tokens - first_tokens < 100 THEN '<100' WHEN last_tokens - first_tokens < 1000 THEN '100-999'
             WHEN last_tokens - first_tokens < 10000 THEN '1k-10k' ELSE '10k+' END AS added_tokens, count(*)
FROM s1_span WHERE first_at < '2026-10-15' AND last_at >= '2026-11-30T14:02:00Z' AND NOT mass_host AND last_tokens > first_tokens
GROUP BY 1, 2 ORDER BY 1, min(last_tokens - first_tokens);

-- Weekly: the median and total tokens of the remote lists read in each week (last ok reading per endpoint per week).
DROP TABLE IF EXISTS s1_weekly;
CREATE TABLE s1_weekly AS
SELECT wk, count(*) AS endpoints, percentile_cont(0.5) WITHIN GROUP (ORDER BY f.tokens) AS median_tokens,
       percentile_cont(0.9) WITHIN GROUP (ORDER BY f.tokens) AS p90_tokens, sum(f.tokens) AS total_tokens,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY f.n_tools) AS median_tools
FROM (SELECT DISTINCT ON (o.target_id, date_trunc('week', o.observed_at::timestamptz))
             date_trunc('week', o.observed_at::timestamptz)::date AS wk, o.toolset
      FROM observations o JOIN targets t ON t.id = o.target_id
      WHERE t.transport <> 'stdio' AND o.status = 'ok' AND o.toolset IS NOT NULL
        AND NOT lower(split_part(split_part(t.endpoint, '://', 2), '/', 1)) IN ('agent-observatory-sensor.nolimit-observatory.workers.dev', 'gateway.pipeworx.io', 'api.mcp.ai')
      ORDER BY o.target_id, date_trunc('week', o.observed_at::timestamptz), o.observed_at DESC) w
JOIN blob_features f ON f.digest = w.toolset WHERE f.n_tools > 0
GROUP BY wk ORDER BY wk;
SELECT * FROM s1_weekly;
