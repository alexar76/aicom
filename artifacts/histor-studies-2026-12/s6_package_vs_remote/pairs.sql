-- Study 6: one registry entry, two ways to run it. The official registry lets a server list packages (npm, PyPI,
-- run locally over stdio) and remotes (an https endpoint). HISTOR reads both, as separate targets with the same
-- registry name. Pairs: a package target and a remote target with the same name, both not delisted, both read
-- with a tool list in the last 14 days (last_ok >= 2026-11-30 14:02 UTC), each with at least one tool. When a name
-- has several packages or remotes, every package × remote combination is a pair, and the name counts once in
-- the per-name line.
\pset footer off
DROP TABLE IF EXISTS s6_pairs;
CREATE TABLE s6_pairs AS
SELECT p.name, p.id AS package_id, r.id AS remote_id, p.endpoint AS package, r.endpoint AS remote,
       p.current_toolset AS p_set, r.current_toolset AS r_set, fp.nameset AS p_names, fr.nameset AS r_names,
       fp.n_tools AS p_tools, fr.n_tools AS r_tools, fp.tokens AS p_tokens, fr.tokens AS r_tokens,
       fp.names AS p_list, fr.names AS r_list, p.package_version, r.version AS registry_version
FROM targets p
JOIN targets r ON r.name = p.name AND r.transport <> 'stdio'
JOIN blob_features fp ON fp.digest = p.current_toolset
JOIN blob_features fr ON fr.digest = r.current_toolset
WHERE p.transport = 'stdio' AND p.delisted = 0 AND r.delisted = 0
  AND p.last_ok >= '2026-11-30T14:02:00Z' AND r.last_ok >= '2026-11-30T14:02:00Z'
  AND fp.n_tools > 0 AND fr.n_tools > 0;

ALTER TABLE s6_pairs ADD COLUMN verdict TEXT;
UPDATE s6_pairs SET verdict = CASE
  WHEN p_set = r_set THEN 'identical'
  WHEN p_names = r_names THEN 'same names, other text or schemas'
  WHEN NOT EXISTS (SELECT 1 FROM jsonb_array_elements_text(p_list) x WHERE x NOT IN (SELECT jsonb_array_elements_text(r_list)))
    THEN 'remote has more tools'
  WHEN NOT EXISTS (SELECT 1 FROM jsonb_array_elements_text(r_list) x WHERE x NOT IN (SELECT jsonb_array_elements_text(p_list)))
    THEN 'package has more tools'
  WHEN EXISTS (SELECT 1 FROM jsonb_array_elements_text(p_list) x WHERE x IN (SELECT jsonb_array_elements_text(r_list)))
    THEN 'overlap, each has tools the other lacks'
  ELSE 'no tool in common' END;

SELECT count(DISTINCT name) AS names, count(*) AS pairs FROM s6_pairs;
-- One verdict per name: its best-matching pair (identical > same names > subsets > overlap > none).
WITH ranked AS (
  SELECT name, verdict, row_number() OVER (PARTITION BY name ORDER BY CASE verdict
    WHEN 'identical' THEN 1 WHEN 'same names, other text or schemas' THEN 2 WHEN 'remote has more tools' THEN 3
    WHEN 'package has more tools' THEN 4 WHEN 'overlap, each has tools the other lacks' THEN 5 ELSE 6 END) AS k
  FROM s6_pairs)
SELECT verdict, count(*) AS names FROM ranked WHERE k = 1 GROUP BY 1 ORDER BY 2 DESC;

-- Tokens: remote vs package for the same name (best pair).
SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY r_tokens - p_tokens) AS median_token_gap,
       count(*) FILTER (WHERE r_tools > p_tools) AS remote_more_tools, count(*) FILTER (WHERE r_tools < p_tools) AS package_more_tools
FROM (SELECT DISTINCT ON (name) * FROM s6_pairs ORDER BY name, (p_set = r_set) DESC) b;
