-- Study 8, the population for the article: remote endpoints outside the three mass hosts of study 3, and not
-- "constant changers" (50 or more recorded changes: lists that change at nearly every reading, mostly because a
-- date or counter sits in a description). Changes are timed as in timing.sql (window <= 2 h, middle of the window,
-- returns to an earlier list left out); the denominator is every pair of consecutive readings of the same endpoints
-- at most 2 hours apart, by the hour (UTC) and weekday of its middle.
\pset footer off
DROP TABLE IF EXISTS s8_pop;
CREATE TABLE s8_pop AS
SELECT t.id FROM targets t LEFT JOIN s5_targets k ON k.target_id = t.id
WHERE t.transport <> 'stdio' AND coalesce(k.changes, 0) < 50
  AND lower(split_part(split_part(t.endpoint, '://', 2), '/', 1)) NOT IN
      ('agent-observatory-sensor.nolimit-observatory.workers.dev', 'gateway.pipeworx.io', 'api.mcp.ai');
CREATE INDEX ON s8_pop(id);

DROP TABLE IF EXISTS s8_pairs2;
CREATE TABLE s8_pairs2 AS
SELECT extract(hour FROM mid AT TIME ZONE 'UTC')::int AS hour_utc, extract(isodow FROM mid AT TIME ZONE 'UTC')::int AS weekday,
       count(*) AS pairs
FROM (SELECT o.observed_at::timestamptz AS seen,
             lag(o.observed_at::timestamptz) OVER (PARTITION BY o.target_id ORDER BY o.observed_at, o.id) AS before
      FROM observations o JOIN s8_pop p ON p.id = o.target_id) x
CROSS JOIN LATERAL (SELECT before + (seen - before) / 2 AS mid) m
WHERE before IS NOT NULL AND seen - before <= interval '2 hours'
GROUP BY 1, 2;

DROP TABLE IF EXISTS s8_t2;
CREATE TABLE s8_t2 AS SELECT s.* FROM s8_timed s JOIN s8_pop p ON p.id = s.target_id
WHERE s.seen - s.before <= interval '2 hours';
SELECT count(*) AS timed_changes, count(DISTINCT target_id) AS endpoints, (SELECT count(*) FROM s8_pop) AS population,
       (SELECT sum(pairs) FROM s8_pairs2) AS pairs FROM s8_t2;

\pset format unaligned
\pset tuples_only on
\o timing.json
SELECT json_build_object(
  'hours', (SELECT json_agg(x ORDER BY h) FROM (SELECT p.hour_utc AS h, sum(p.pairs) AS pairs,
             (SELECT count(*) FROM s8_t2 WHERE extract(hour FROM at AT TIME ZONE 'UTC') = p.hour_utc) AS changes
             FROM s8_pairs2 p GROUP BY p.hour_utc) x),
  'weekdays', (SELECT json_agg(x ORDER BY d) FROM (SELECT p.weekday AS d, sum(p.pairs) AS pairs,
             (SELECT count(*) FROM s8_t2 WHERE extract(isodow FROM at AT TIME ZONE 'UTC') = p.weekday) AS changes
             FROM s8_pairs2 p GROUP BY p.weekday) x),
  'grid', (SELECT json_agg(x) FROM (SELECT p.weekday AS d, p.hour_utc AS h, p.pairs,
             (SELECT count(*) FROM s8_t2 WHERE extract(isodow FROM at AT TIME ZONE 'UTC') = p.weekday
                AND extract(hour FROM at AT TIME ZONE 'UTC') = p.hour_utc) AS changes FROM s8_pairs2 p) x),
  'timed_changes', (SELECT count(*) FROM s8_t2), 'endpoints', (SELECT count(DISTINCT target_id) FROM s8_t2),
  'population', (SELECT count(*) FROM s8_pop), 'pairs', (SELECT sum(pairs) FROM s8_pairs2));
\o
