-- Study 6, without the three mass hosts of study 3 (one of them alone is 2,096 of the 3,007 names in s6_pairs).
\pset footer off
DROP TABLE IF EXISTS s6_p;
CREATE TABLE s6_p AS SELECT * FROM s6_pairs
WHERE lower(split_part(split_part(remote, '://', 2), '/', 1)) NOT IN
      ('agent-observatory-sensor.nolimit-observatory.workers.dev', 'gateway.pipeworx.io', 'api.mcp.ai');
SELECT count(DISTINCT name) AS names, count(*) AS pairs, count(*) FILTER (WHERE package LIKE 'npm:%') AS npm,
       count(*) FILTER (WHERE package LIKE 'pypi:%') AS pypi FROM s6_p;
WITH ranked AS (
  SELECT name, verdict, p_tools, r_tools, p_tokens, r_tokens, row_number() OVER (PARTITION BY name ORDER BY CASE verdict
    WHEN 'identical' THEN 1 WHEN 'same names, other text or schemas' THEN 2 WHEN 'remote has more tools' THEN 3
    WHEN 'package has more tools' THEN 4 WHEN 'overlap, each has tools the other lacks' THEN 5 ELSE 6 END) AS k
  FROM s6_p)
SELECT verdict, count(*) AS names, percentile_cont(0.5) WITHIN GROUP (ORDER BY r_tools - p_tools) AS median_tool_gap,
       percentile_cont(0.5) WITHIN GROUP (ORDER BY r_tokens - p_tokens) AS median_token_gap
FROM ranked WHERE k = 1 GROUP BY 1 ORDER BY 2 DESC;
-- Same names, other text: which fields differ? (one per name, from blob bodies)

-- serverInfo.version of each half (its last successful reading), one pair per entry. Result 2026-12-14: identical
-- lists 262 entries, 211 same version; different lists 649 entries, 274 same version.
WITH b AS (SELECT DISTINCT ON (p.name) p.name, p.verdict,
   (SELECT o.server_version FROM observations o WHERE o.target_id = p.remote_id AND o.status = 'ok' ORDER BY o.observed_at DESC LIMIT 1) AS rv,
   (SELECT o.server_version FROM observations o WHERE o.target_id = p.package_id AND o.status = 'ok' ORDER BY o.observed_at DESC LIMIT 1) AS pv
  FROM s6_p p ORDER BY p.name, (p.p_set = p.r_set) DESC)
SELECT verdict = 'identical' AS identical, count(*) AS names, count(*) FILTER (WHERE pv = rv) AS same_serverinfo_version
FROM b GROUP BY 1;
