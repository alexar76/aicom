-- Study 8: when remote MCP servers change their tool lists.
-- A change is seen at a reading; it happened after the reading before it. Only changes whose window
-- (previous reading of the same endpoint -> the reading that saw the change) is at most 2 hours are timed; the
-- time used is the middle of that window. Changes that return to a list the endpoint served before (study 5) are
-- left out, so a flapping endpoint does not set the clock. Remote endpoints only: packages are read once a night,
-- so their changes would all land at the crawl's hours.
\pset footer off
DROP TABLE IF EXISTS s8_timed;
CREATE TABLE s8_timed AS
SELECT s.id, s.target_id, s.observed_at::timestamptz AS seen,
       (SELECT max(o.observed_at) FROM observations o
         WHERE o.target_id = s.target_id AND o.observed_at < s.observed_at)::timestamptz AS before
FROM s5_steps s
WHERE s.transport <> 'stdio' AND NOT s.returns;
ALTER TABLE s8_timed ADD COLUMN at timestamptz;
UPDATE s8_timed SET at = before + (seen - before) / 2 WHERE before IS NOT NULL;

SELECT count(*) AS changes, count(*) FILTER (WHERE seen - before <= interval '2 hours') AS timed_2h,
       count(*) FILTER (WHERE seen - before <= interval '1 hour') AS timed_1h,
       count(DISTINCT target_id) FILTER (WHERE seen - before <= interval '2 hours') AS endpoints_2h
FROM s8_timed;

-- Hour of day (UTC) and weekday, timed changes only.
SELECT extract(hour FROM at AT TIME ZONE 'UTC')::int AS hour_utc, count(*) FROM s8_timed
WHERE seen - before <= interval '2 hours' GROUP BY 1 ORDER BY 1;
SELECT extract(isodow FROM at AT TIME ZONE 'UTC')::int AS weekday, count(*) FROM s8_timed
WHERE seen - before <= interval '2 hours' GROUP BY 1 ORDER BY 1;

-- The denominator: pairs of consecutive readings of a remote endpoint at most 2 hours apart, by the hour (UTC)
-- and weekday of their middle. Changes per 1,000 such pairs removes the effect of reading more at some hours.
DROP TABLE IF EXISTS s8_pairs;
CREATE TABLE s8_pairs AS
SELECT extract(hour FROM mid AT TIME ZONE 'UTC')::int AS hour_utc, extract(isodow FROM mid AT TIME ZONE 'UTC')::int AS weekday,
       count(*) AS pairs
FROM (SELECT o.observed_at::timestamptz AS seen,
             lag(o.observed_at::timestamptz) OVER (PARTITION BY o.target_id ORDER BY o.observed_at, o.id) AS before
      FROM observations o JOIN targets t ON t.id = o.target_id WHERE t.transport <> 'stdio') x
CROSS JOIN LATERAL (SELECT before + (seen - before) / 2 AS mid) m
WHERE before IS NOT NULL AND seen - before <= interval '2 hours'
GROUP BY 1, 2;

SELECT p.hour_utc, sum(p.pairs) AS pairs, coalesce(c.n, 0) AS changes,
       round(1000.0 * coalesce(c.n, 0) / sum(p.pairs), 3) AS per_1000_pairs
FROM s8_pairs p LEFT JOIN (SELECT extract(hour FROM at AT TIME ZONE 'UTC')::int AS h, count(*) AS n FROM s8_timed
                           WHERE seen - before <= interval '2 hours' GROUP BY 1) c ON c.h = p.hour_utc
GROUP BY p.hour_utc, c.n ORDER BY 1;
SELECT p.weekday, sum(p.pairs) AS pairs, coalesce(c.n, 0) AS changes,
       round(1000.0 * coalesce(c.n, 0) / sum(p.pairs), 3) AS per_1000_pairs
FROM s8_pairs p LEFT JOIN (SELECT extract(isodow FROM at AT TIME ZONE 'UTC')::int AS d, count(*) AS n FROM s8_timed
                           WHERE seen - before <= interval '2 hours' GROUP BY 1) c ON c.d = p.weekday
GROUP BY p.weekday, c.n ORDER BY 1;
