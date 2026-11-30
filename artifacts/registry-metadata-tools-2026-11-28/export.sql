-- Registry entries (latest, active) whose publisher-provided metadata lists tools, next to what HISTOR serves-reads
-- for the same server name. Read-only; one JSON line per entry. Run against HISTOR's PostgreSQL:
--   psql ... -f export.sql > results/export.jsonl
SET default_transaction_read_only=on;
SET statement_timeout = '4min';
\pset tuples_only on
\pset format unaligned
WITH e AS (
  SELECT name, version, published_key, body::jsonb AS b FROM registry_entries WHERE is_latest=1 AND status='active'
), p AS (
  SELECT name, version, published_key, b, b->'_meta'->'io.modelcontextprotocol.registry/publisher-provided' AS pp FROM e
  WHERE jsonb_typeof(b->'_meta'->'io.modelcontextprotocol.registry/publisher-provided') = 'object'
    AND (b->'_meta'->'io.modelcontextprotocol.registry/publisher-provided') ?| array['tools','tool_count','toolCount','tool-sets','dev.modelmarket.histor/tool-sets']
)
SELECT json_build_object(
  'name', p.name, 'version', p.version, 'published', p.published_key,
  'pp_keys', (SELECT json_agg(k) FROM jsonb_object_keys(p.pp) k),
  'tools', p.pp->'tools', 'tool_count', coalesce(p.pp->'tool_count', p.pp->'toolCount'),
  'histor_block', p.pp->'dev.modelmarket.histor/tool-sets',
  'n_remotes', jsonb_array_length(coalesce(p.b->'remotes','[]')), 'n_packages', jsonb_array_length(coalesce(p.b->'packages','[]')),
  'targets', (SELECT json_agg(json_build_object(
      'id', t.id, 'endpoint', t.endpoint, 'transport', t.transport, 'version', t.version, 'delisted', t.delisted,
      'last_ok', t.last_ok, 'last_status', t.last_status, 'served', t.current_toolset, 'served_n', t.current_count,
      'unchanged_since', t.unchanged_since,
      'served_body', (SELECT bl.body::json FROM blobs bl WHERE bl.digest=t.current_toolset)))
    FROM targets t WHERE t.name=p.name)
)::text
FROM p ORDER BY p.name;
