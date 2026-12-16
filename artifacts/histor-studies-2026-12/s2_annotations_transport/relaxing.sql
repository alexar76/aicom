-- Study 2: annotation changes that relax a client's caution on a tool that already existed: readOnlyHint false -> true,
-- destructiveHint true -> false (and the reverse, tightening), from extras_changes (HISTOR keeps annotations beside the
-- tool-set digest and records their changes since 2026-10-22). Remote endpoints, the three mass hosts left out.
\pset footer off
WITH ch AS (
  SELECT c.target_id, c.observed_at, tool, ann
  FROM extras_changes c JOIN targets t ON t.id = c.target_id,
       jsonb_each(c.summary::jsonb->'tools') AS x(tool, body),
       LATERAL (SELECT body->'annotations' AS ann) a
  WHERE t.transport <> 'stdio' AND jsonb_typeof(body->'annotations') = 'object'
    AND lower(split_part(split_part(t.endpoint, '://', 2), '/', 1)) NOT IN
        ('agent-observatory-sensor.nolimit-observatory.workers.dev', 'gateway.pipeworx.io', 'api.mcp.ai'))
SELECT count(*) FILTER (WHERE ann->'readOnlyHint' = '[false, true]'::jsonb) AS readonly_false_to_true,
       count(DISTINCT target_id) FILTER (WHERE ann->'readOnlyHint' = '[false, true]'::jsonb) AS endpoints_ro_relaxed,
       count(*) FILTER (WHERE ann->'readOnlyHint' = '[true, false]'::jsonb) AS readonly_true_to_false,
       count(*) FILTER (WHERE ann->'destructiveHint' = '[true, false]'::jsonb) AS destructive_true_to_false,
       count(DISTINCT target_id) FILTER (WHERE ann->'destructiveHint' = '[true, false]'::jsonb) AS endpoints_destr_relaxed,
       count(*) FILTER (WHERE ann->'destructiveHint' = '[false, true]'::jsonb) AS destructive_false_to_true,
       count(*) FILTER (WHERE ann->'readOnlyHint'->>0 IS NULL AND ann->'readOnlyHint'->>1 = 'true') AS readonly_added_true
FROM ch;
