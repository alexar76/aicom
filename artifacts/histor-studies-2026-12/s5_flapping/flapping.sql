-- Study 5: tool lists that change and change back.
-- A change "returns" when the list it moves to is one the same target already served before (any earlier
-- state, not only the one just before). Targets: remote endpoints and packages, every change HISTOR recorded
-- between 2026-09-24 and the snapshot (2026-12-14 14:02 UTC). A target counts once even if its rows were split
-- by a delisting.
\pset footer off
DROP TABLE IF EXISTS s5_steps;
CREATE TABLE s5_steps AS
SELECT ch.id, ch.target_id, ch.observed_at, ch.from_toolset, ch.to_toolset, ch.from_server_version,
       ch.to_server_version, t.transport,
       row_number() OVER (PARTITION BY ch.target_id ORDER BY ch.observed_at, ch.id) AS n,
       false AS returns
FROM changes ch JOIN targets t ON t.id = ch.target_id
WHERE ch.from_toolset IS NOT NULL AND ch.to_toolset IS NOT NULL AND ch.from_toolset <> ch.to_toolset;
CREATE INDEX ON s5_steps(target_id, from_toolset, n);
UPDATE s5_steps s SET returns = true
WHERE EXISTS (SELECT 1 FROM s5_steps p WHERE p.target_id = s.target_id AND p.from_toolset = s.to_toolset AND p.n <= s.n);

-- Per target: changes, returns, distinct lists it served.
DROP TABLE IF EXISTS s5_targets;
CREATE TABLE s5_targets AS
SELECT target_id, min(transport) AS transport, count(*) AS changes, count(*) FILTER (WHERE returns) AS returns,
       (SELECT count(DISTINCT d) FROM (SELECT from_toolset d FROM s5_steps s2 WHERE s2.target_id = s.target_id
                                       UNION SELECT to_toolset FROM s5_steps s3 WHERE s3.target_id = s.target_id) u) AS lists,
       min(observed_at) AS first_change, max(observed_at) AS last_change,
       count(*) FILTER (WHERE returns AND coalesce(from_server_version, '') = coalesce(to_server_version, '')) AS returns_same_version
FROM s5_steps s GROUP BY target_id;

SELECT CASE WHEN transport = 'stdio' THEN 'package' ELSE 'remote' END AS kind,
       count(*) AS targets_with_a_change,
       count(*) FILTER (WHERE returns > 0) AS with_a_return,
       count(*) FILTER (WHERE returns >= 5) AS returns_5_plus,
       count(*) FILTER (WHERE returns >= 20) AS returns_20_plus,
       sum(changes) AS changes, sum(returns) AS returns,
       sum(returns_same_version) AS returns_same_version
FROM s5_targets GROUP BY 1;

-- Flappers by how many distinct lists they cycle through.
SELECT CASE WHEN lists = 2 THEN '2 lists' WHEN lists = 3 THEN '3 lists' WHEN lists <= 5 THEN '4-5'
            WHEN lists <= 10 THEN '6-10' ELSE '11+' END AS lists, count(*) AS flapping_targets, sum(returns) AS returns
FROM s5_targets WHERE returns >= 5 GROUP BY 1 ORDER BY min(lists);
