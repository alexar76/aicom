-- Read-only, on log v2's database. Remote servers read successfully since 2026-12-22T00:00Z and still listed;
-- at most 20 per host (the 20 with the smallest md5(id)), in md5(id) order so hosts are spread over the run.
set default_transaction_read_only=on;
set statement_timeout='120s';
with r as (
  select id, endpoint, lower(split_part(split_part(split_part(endpoint,'://',2),'/',1),':',1)) h from targets
  where endpoint like 'http%' and delisted=0 and last_ok >= '2026-12-22T00:00:00Z' and endpoint !~ E'[\t\n\r]'
), k as (select *, row_number() over (partition by h order by md5(id)) n, count(*) over (partition by h) c from r)
select id, endpoint from k where n <= 20 order by md5(id);
