-- Study 2: tool annotations, titles, output schemas, and the transport a remote server registers.
-- Population "live": not delisted, read with a tool list in the last 14 days (last_ok >= 2026-11-30 14:02 UTC),
-- at least one tool. Remote = streamable-http or sse, package = stdio. Extras come from the tool list HISTOR
-- read last (targets.current_extras -> extras_features); a list with none of these fields has no extras blob.
-- outputSchema is part of the tool-set entries themselves (output_features, from the toolset blobs).
\pset footer off
DROP TABLE IF EXISTS s2_live;
CREATE TABLE s2_live AS
SELECT t.id, CASE WHEN t.transport = 'stdio' THEN 'package' ELSE 'remote' END AS kind, t.transport,
       (lower(split_part(split_part(t.endpoint, '://', 2), '/', 1)) IN ('agent-observatory-sensor.nolimit-observatory.workers.dev', 'gateway.pipeworx.io', 'api.mcp.ai')) AS mass_host, f.n_tools,
       coalesce(x.annotated, 0) AS annotated, coalesce(x.read_only_set, 0) AS read_only_set,
       coalesce(x.read_only_true, 0) AS read_only_true, coalesce(x.destructive_set, 0) AS destructive_set,
       coalesce(x.destructive_true, 0) AS destructive_true, coalesce(x.titled, 0) AS titled,
       coalesce(of.n_output, 0) AS output_schema
FROM targets t JOIN blob_features f ON f.digest = t.current_toolset
LEFT JOIN extras_features x ON x.digest = t.current_extras
LEFT JOIN output_features of ON of.digest = t.current_toolset
WHERE t.delisted = 0 AND t.last_ok >= '2026-11-30T14:02:00Z' AND f.n_tools > 0;

-- Servers: share with at least one tool carrying each field, and with every tool carrying it.
SELECT kind, mass_host, count(*) AS servers,
       round(100.0 * count(*) FILTER (WHERE annotated > 0) / count(*), 1) AS pct_any_annotation,
       round(100.0 * count(*) FILTER (WHERE annotated >= n_tools) / count(*), 1) AS pct_all_annotated,
       round(100.0 * count(*) FILTER (WHERE read_only_set > 0) / count(*), 1) AS pct_readonly_set,
       round(100.0 * count(*) FILTER (WHERE destructive_set > 0) / count(*), 1) AS pct_destructive_set,
       round(100.0 * count(*) FILTER (WHERE titled > 0) / count(*), 1) AS pct_title,
       round(100.0 * count(*) FILTER (WHERE output_schema > 0) / count(*), 1) AS pct_output_schema
FROM s2_live GROUP BY ROLLUP (kind, mass_host) ORDER BY 1, 2;

-- Tools: of all tools on live servers, how many carry each field (the three mass hosts left out).
SELECT kind, sum(n_tools) AS tools, sum(annotated) AS annotated, sum(read_only_set) AS read_only_set,
       sum(read_only_true) AS read_only_true, sum(destructive_set) AS destructive_set,
       sum(destructive_true) AS destructive_true, sum(titled) AS titled, sum(output_schema) AS output_schema
FROM s2_live WHERE NOT mass_host GROUP BY 1;

-- Weekly trend on remote endpoints (the three mass hosts left out): per ISO week, each endpoint's last successful reading
-- of that week, and whether that reading's tool list carried annotations / an outputSchema.
DROP TABLE IF EXISTS s2_weekly;
CREATE TABLE s2_weekly AS
SELECT wk, count(*) AS endpoints,
       count(*) FILTER (WHERE x.annotated > 0) AS with_annotations,
       count(*) FILTER (WHERE x.read_only_set > 0) AS with_readonly,
       count(*) FILTER (WHERE of.n_output > 0) AS with_output_schema,
       count(*) FILTER (WHERE x.titled > 0) AS with_title
FROM (SELECT DISTINCT ON (o.target_id, date_trunc('week', o.observed_at::timestamptz))
             date_trunc('week', o.observed_at::timestamptz)::date AS wk, o.target_id, o.extras, o.toolset
      FROM observations o JOIN targets t ON t.id = o.target_id
      WHERE t.transport <> 'stdio' AND o.status = 'ok' AND o.tool_count > 0
        AND NOT lower(split_part(split_part(t.endpoint, '://', 2), '/', 1)) IN ('agent-observatory-sensor.nolimit-observatory.workers.dev', 'gateway.pipeworx.io', 'api.mcp.ai')
      ORDER BY o.target_id, date_trunc('week', o.observed_at::timestamptz), o.observed_at DESC) w
LEFT JOIN extras_features x ON x.digest = w.extras
LEFT JOIN output_features of ON of.digest = w.toolset
GROUP BY wk ORDER BY wk;
SELECT wk, endpoints, round(100.0 * with_annotations / endpoints, 1) AS pct_ann,
       round(100.0 * with_readonly / endpoints, 1) AS pct_ro, round(100.0 * with_output_schema / endpoints, 1) AS pct_out,
       round(100.0 * with_title / endpoints, 1) AS pct_title
FROM s2_weekly ORDER BY wk;

-- Transport registered, by the week a remote entry was first listed (first_listed), all remote entries.
SELECT date_trunc('month', first_listed::timestamptz)::date AS listed_month, count(*) AS remotes,
       count(*) FILTER (WHERE transport = 'sse') AS sse, round(100.0 * count(*) FILTER (WHERE transport = 'sse') / count(*), 2) AS pct_sse
FROM targets WHERE transport <> 'stdio' AND registry LIKE '%registry.modelcontextprotocol.io' GROUP BY 1 ORDER BY 1;
-- SSE endpoints that still answer today vs streamable-http.
SELECT transport, count(*) AS listed, count(*) FILTER (WHERE last_ok >= '2026-11-30T14:02:00Z') AS answered_last_14d
FROM targets WHERE transport <> 'stdio' AND delisted = 0 GROUP BY 1;

-- The same endpoints in the weeks of 26 Oct and 7 Dec (fixed cohort): did existing servers add annotations?
-- Result 2026-12-14: 12,483 endpoints; 8,479 annotated before, 8,859 after; 385 added, 5 dropped.
WITH w AS (SELECT DISTINCT ON (o.target_id, date_trunc('week', o.observed_at::timestamptz))
                  date_trunc('week', o.observed_at::timestamptz)::date AS wk, o.target_id, o.extras
           FROM observations o JOIN targets t ON t.id = o.target_id
           WHERE t.transport <> 'stdio' AND o.status = 'ok' AND o.tool_count > 0 AND o.observed_at >= '2026-10-26'
             AND lower(split_part(split_part(t.endpoint, '://', 2), '/', 1)) NOT IN
                 ('agent-observatory-sensor.nolimit-observatory.workers.dev', 'gateway.pipeworx.io', 'api.mcp.ai')
           ORDER BY o.target_id, date_trunc('week', o.observed_at::timestamptz), o.observed_at DESC),
a AS (SELECT w.target_id, w.wk, coalesce(x.annotated, 0) > 0 AS ann FROM w LEFT JOIN extras_features x ON x.digest = w.extras),
c AS (SELECT a1.ann AS ann1, a2.ann AS ann2 FROM a a1 JOIN a a2 ON a2.target_id = a1.target_id
      AND a1.wk = '2026-10-26' AND a2.wk = '2026-12-07')
SELECT count(*) AS cohort, count(*) FILTER (WHERE ann1) AS before_, count(*) FILTER (WHERE ann2) AS after_,
       count(*) FILTER (WHERE NOT ann1 AND ann2) AS added, count(*) FILTER (WHERE ann1 AND NOT ann2) AS dropped FROM c;

-- Export for the figures -> adoption.json
\pset format unaligned
\pset tuples_only on
\o adoption.json
SELECT json_build_object(
  'servers', (SELECT json_agg(x) FROM (SELECT kind, count(*) n,
       count(*) FILTER (WHERE annotated > 0) ann, count(*) FILTER (WHERE read_only_set > 0) ro,
       count(*) FILTER (WHERE destructive_set > 0) de, count(*) FILTER (WHERE titled > 0) ti,
       count(*) FILTER (WHERE output_schema > 0) os FROM s2_live WHERE NOT mass_host GROUP BY kind) x),
  'tools', (SELECT json_agg(x) FROM (SELECT kind, sum(n_tools) tools, sum(annotated) ann, sum(read_only_true) ro_true,
       sum(destructive_true) de_true, sum(output_schema) os FROM s2_live WHERE NOT mass_host GROUP BY kind) x),
  'weekly_remote', (SELECT json_agg(x ORDER BY wk) FROM (SELECT wk::text, endpoints, with_annotations, with_readonly,
       with_output_schema, with_title FROM s2_weekly) x),
  'sse_by_listed_month', (SELECT json_agg(x) FROM (SELECT date_trunc('month', first_listed::timestamptz)::date::text AS m,
       count(*) remotes, count(*) FILTER (WHERE transport = 'sse') sse FROM targets
       WHERE transport <> 'stdio' AND registry LIKE '%registry.modelcontextprotocol.io' GROUP BY 1 ORDER BY 1) x));
\o
