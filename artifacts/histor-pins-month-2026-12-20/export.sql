-- Read-only, on the frozen first log's database: psql -At with default_transaction_read_only=on; output gzipped.
\echo T
select t.id, case when t.endpoint like 'http%' then 'remote' else 'package' end, split_part(split_part(t.endpoint,'://',2),'/',1), t.endpoint, t.current_toolset from targets t where t.first_pinned < '2026-11-20T16:30:00Z' and t.last_ok >= '2026-12-17T16:30:00Z' and t.delisted=0;
\echo H
select split_part(split_part(endpoint,'://',2),'/',1), count(*) from targets where endpoint like 'http%' group by 1 having count(*)>1000;
\echo C
with f as (select distinct on (target_id) target_id, id from changes where observed_at >= '2026-11-20T16:30:00Z' order by target_id, id)
select c.target_id, c.from_toolset, c.observed_at, coalesce(c.from_package_version,'')||'>'||coalesce(c.to_package_version,''), coalesce(c.from_server_version,'')||'>'||coalesce(c.to_server_version,''), replace(c.summary, E'\n', ' ') from f join changes c on c.id=f.id;
\echo S
