-- Study 7: how long a remote MCP server keeps answering.
-- Population: remote endpoints (streamable-http, sse) from the official registry. Per endpoint, from every reading
-- HISTOR took up to the snapshot (2026-12-14 14:02 UTC):
--   first_ok  first reading that returned a tool list (status ok)
--   last_ok   last such reading
--   tail_*    readings in the last 14 days of the window (from 2026-11-30 14:02 UTC)
-- "Gone" = answered at least once, then read at least 3 times in the last 14 days and never answered there.
-- "Alive" = answered in the last 14 days. Everything else is unknown (not read enough lately) and is left out of
-- the rates. Lifetime of a gone server = last_ok - first_ok (a lower bound: it may have died any time between
-- last_ok and the next failed reading).
\pset footer off
DROP TABLE IF EXISTS s7_life;
CREATE TABLE s7_life AS
SELECT t.id, t.transport, t.first_listed, t.delisted, t.last_status,
       lower(split_part(split_part(t.endpoint, '://', 2), '/', 1)) AS host,
       min(o.observed_at) FILTER (WHERE o.status = 'ok') AS first_ok,
       max(o.observed_at) FILTER (WHERE o.status = 'ok') AS last_ok,
       min(o.observed_at) AS first_read,
       count(*) AS readings,
       count(*) FILTER (WHERE o.observed_at >= '2026-11-30T14:02:00Z') AS tail_readings,
       count(*) FILTER (WHERE o.observed_at >= '2026-11-30T14:02:00Z' AND o.status = 'ok') AS tail_ok
FROM targets t JOIN observations o ON o.target_id = t.id
WHERE t.transport <> 'stdio' AND t.registry LIKE '%registry.modelcontextprotocol.io'
GROUP BY t.id;

ALTER TABLE s7_life ADD COLUMN state TEXT;
UPDATE s7_life SET state = CASE
  WHEN first_ok IS NULL THEN 'never_answered'
  WHEN tail_ok > 0 THEN 'alive'
  WHEN tail_readings >= 3 THEN 'gone'
  ELSE 'unknown' END;

SELECT state, count(*) FROM s7_life GROUP BY 1 ORDER BY 2 DESC;

-- Cohort born inside the window: listed in the registry from 1 October on.
SELECT to_char(date_trunc('week', first_listed::timestamptz), 'YYYY-MM-DD') AS listed_week,
       count(*) AS listed, count(*) FILTER (WHERE state = 'never_answered') AS never,
       count(*) FILTER (WHERE state = 'alive') AS alive, count(*) FILTER (WHERE state = 'gone') AS gone,
       count(*) FILTER (WHERE state = 'unknown') AS unknown
FROM s7_life WHERE first_listed >= '2026-10-01' GROUP BY 1 ORDER BY 1;

-- Why the gone ones fail now (their status at the snapshot).
SELECT last_status, count(*) FROM s7_life WHERE state = 'gone' GROUP BY 1 ORDER BY 2 DESC LIMIT 12;

-- Outcomes for the article (the three mass hosts of study 3 left out), as one JSON object -> outcomes.json.
\pset format unaligned
\pset tuples_only on
\o outcomes.json
WITH L AS (SELECT * FROM s7_life WHERE host NOT IN ('agent-observatory-sensor.nolimit-observatory.workers.dev',
                                                       'gateway.pipeworx.io', 'api.mcp.ai'))
SELECT json_build_object(
  'snapshot', '2026-12-14T14:02Z',
  'endpoints', (SELECT count(*) FROM L),
  'never_login', (SELECT count(*) FROM L WHERE state = 'never_answered' AND last_status = 'http-401'),
  'never_robots', (SELECT count(*) FROM L WHERE state = 'never_answered' AND last_status IN ('robots-disallowed', 'robots-unreachable')),
  'never_other', (SELECT count(*) FROM L WHERE state = 'never_answered' AND last_status NOT IN ('http-401', 'robots-disallowed', 'robots-unreachable')),
  'never_other_top', (SELECT json_agg(x) FROM (SELECT last_status, count(*) n FROM L WHERE state = 'never_answered'
       AND last_status NOT IN ('http-401', 'robots-disallowed', 'robots-unreachable') GROUP BY 1 ORDER BY 2 DESC LIMIT 6) x),
  'answered_alive', (SELECT count(*) FROM L WHERE state = 'alive'),
  'answered_then_robots', (SELECT count(*) FROM L WHERE state = 'gone' AND last_status IN ('robots-disallowed', 'robots-unreachable')),
  'answered_gone', (SELECT count(*) FROM L WHERE state = 'gone' AND last_status NOT IN ('robots-disallowed', 'robots-unreachable')),
  'answered_unknown', (SELECT count(*) FROM L WHERE state = 'unknown'),
  'gone_status_top', (SELECT json_agg(x) FROM (SELECT last_status, count(*) n FROM L WHERE state = 'gone'
       AND last_status NOT IN ('robots-disallowed', 'robots-unreachable') GROUP BY 1 ORDER BY 2 DESC LIMIT 6) x),
  'never_top_hosts_401', (SELECT json_agg(x) FROM (SELECT count(*) n FROM L WHERE state = 'never_answered' AND last_status = 'http-401'
       GROUP BY host ORDER BY 1 DESC LIMIT 5) x)
);
\o

-- Endpoints that never answered and answer 401: does the registry entry (latest version of the same name, the
-- remote with the same URL) declare a header for a key? Result 2026-12-14: 15,374 endpoints, 14,612 matched,
-- 3,561 declare a header, 2,039 a required one.
\pset format aligned
\pset tuples_only off
WITH n AS (SELECT s.id, t.name, t.endpoint FROM s7_life s JOIN targets t ON t.id = s.id
           WHERE s.state = 'never_answered' AND s.last_status = 'http-401'
             AND s.host NOT IN ('agent-observatory-sensor.nolimit-observatory.workers.dev', 'gateway.pipeworx.io', 'api.mcp.ai')),
r AS (SELECT re.name, rem FROM registry_entries re, jsonb_array_elements(coalesce((re.body::jsonb)->'remotes', '[]'::jsonb)) rem
      WHERE re.is_latest = 1)
SELECT count(DISTINCT n.id) AS endpoints, count(DISTINCT n.id) FILTER (WHERE r.name IS NOT NULL) AS matched_entry,
       count(DISTINCT n.id) FILTER (WHERE jsonb_array_length(coalesce(r.rem->'headers', '[]'::jsonb)) > 0) AS declares_header,
       count(DISTINCT n.id) FILTER (WHERE EXISTS (SELECT 1 FROM jsonb_array_elements(coalesce(r.rem->'headers', '[]'::jsonb)) h
                                               WHERE (h->>'isRequired')::boolean)) AS required_header
FROM n LEFT JOIN r ON r.name = n.name AND r.rem->>'url' = n.endpoint;
