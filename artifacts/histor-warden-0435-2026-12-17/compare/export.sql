\set ON_ERROR_STOP on
SET statement_timeout = '120s';
SELECT json_build_object('id', 'm:' || b.digest, 'server', json_build_object('id','sample','name','sample','url',''), 'tools', b.body::jsonb)::text
FROM (SELECT toolset FROM scans WHERE pattern_set = (SELECT value FROM meta WHERE key='pattern_set') AND matches <> '[]' LIMIT 4000) s
JOIN blobs b ON b.digest = s.toolset AND b.kind = 'toolset';
SELECT json_build_object('id', 'r:' || digest, 'server', json_build_object('id','sample','name','sample','url',''), 'tools', body::jsonb)::text
FROM blobs TABLESAMPLE SYSTEM (4) WHERE kind = 'toolset' AND left(body,1) = '[' LIMIT 12000;
