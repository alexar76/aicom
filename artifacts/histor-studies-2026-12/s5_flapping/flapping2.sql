-- Study 5, second part: the same counts without the three mass hosts of study 3, and what a return changes.
\pset footer off
DROP TABLE IF EXISTS s5_x;
CREATE TABLE s5_x AS SELECT s.*, lower(split_part(split_part(t.endpoint, '://', 2), '/', 1)) AS host
FROM s5_steps s JOIN targets t ON t.id = s.target_id
WHERE s.transport <> 'stdio'
  AND lower(split_part(split_part(t.endpoint, '://', 2), '/', 1)) NOT IN
      ('agent-observatory-sensor.nolimit-observatory.workers.dev', 'gateway.pipeworx.io', 'api.mcp.ai');

SELECT count(DISTINCT target_id) AS endpoints_with_a_change, count(*) AS changes,
       count(DISTINCT target_id) FILTER (WHERE returns) AS endpoints_with_a_return, count(*) FILTER (WHERE returns) AS returns,
       count(*) FILTER (WHERE returns AND coalesce(from_server_version, '') = coalesce(to_server_version, '')) AS returns_same_version
FROM s5_x;

-- Endpoints by number of returns, and by distinct lists they cycle through.
WITH e AS (SELECT target_id, count(*) FILTER (WHERE returns) r, count(*) c,
                  (SELECT count(DISTINCT d) FROM (SELECT from_toolset d FROM s5_x a WHERE a.target_id = x.target_id
                                                  UNION SELECT to_toolset FROM s5_x b WHERE b.target_id = x.target_id) u) lists
           FROM s5_x x GROUP BY target_id)
SELECT CASE WHEN r = 0 THEN '0' WHEN r = 1 THEN '1' WHEN r < 5 THEN '2-4' WHEN r < 20 THEN '5-19' ELSE '20+' END AS returns,
       count(*) AS endpoints, sum(r) AS returns_total, percentile_cont(0.5) WITHIN GROUP (ORDER BY lists) AS median_lists
FROM e GROUP BY 1 ORDER BY min(r);

-- What the returning change does, from changes.summary (added / removed / modified tools and fields).
SELECT CASE WHEN (c.summary::jsonb->'added') <> '[]'::jsonb OR (c.summary::jsonb->'removed') <> '[]'::jsonb THEN 'tools added or removed'
            ELSE 'same tools, ' || coalesce((SELECT string_agg(DISTINCT f, '+' ORDER BY f) FROM jsonb_array_elements(c.summary::jsonb->'modified') m,
                                             jsonb_object_keys(m->'fields') f), 'no field') END AS kind,
       count(*) AS returns, count(DISTINCT x.target_id) AS endpoints
FROM s5_x x JOIN changes c ON c.id = x.id WHERE x.returns GROUP BY 1 ORDER BY 2 DESC LIMIT 10;

-- Time between a change and the return that undoes it (A->B then B->A), median and quartiles, in hours.
WITH p AS (SELECT a.target_id, extract(epoch FROM (b.observed_at::timestamptz - a.observed_at::timestamptz)) / 3600 AS h
           FROM s5_x a JOIN s5_x b ON b.target_id = a.target_id AND b.n = a.n + 1
           WHERE b.to_toolset = a.from_toolset)
SELECT count(*) AS undo_pairs, count(DISTINCT target_id) AS endpoints,
       percentile_cont(ARRAY[0.25, 0.5, 0.75]) WITHIN GROUP (ORDER BY h) AS hours_q1_median_q3,
       count(*) FILTER (WHERE h < 1) AS within_1h, count(*) FILTER (WHERE h < 24) AS within_24h
FROM p;
