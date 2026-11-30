SET default_transaction_read_only = on; SET statement_timeout = '60s';
WITH r(name, t, theirs) AS (VALUES
 ('com.evidentagents/reviews','2026-11-14T21:05:40Z','sha256-YGHecV5b323ID+cdjOW7/Si73iNHv5oWHoigQM7Tp2A='),
 ('com.odilelabs/gate','2026-11-16T18:37:54Z','sha256-SAM+K0QllsYttdvHdj2mtaapy3ehRL4YvmFDTSYiz8A='),
 ('ca.bakhour/profitcollector','2026-11-12T18:49:29Z',''),
 ('au.com.dwelldelta/dwelldelta','2026-11-12T15:49:31Z','sha256-SznIwvKQUO12ZIgisB7kY73KFo52AifJjZCt+JjVwMc='),
 ('io.github.linxule/vellum','2026-11-26T06:52:22Z',''),
 ('fr.boncourant/boncourant','2026-11-10T03:50:35Z',''))
SELECT r.name, tg.id, tg.endpoint,
 coalesce((SELECT o.tool_count || ' tools ' || left(o.toolset,14) || ' ' || coalesce(o.protocol,'-') || ' @' || o.observed_at FROM observations o WHERE o.target_id=tg.id AND o.observed_at <= r.t AND o.toolset IS NOT NULL ORDER BY o.observed_at DESC LIMIT 1), 'no read before'),
 CASE WHEN r.theirs <> '' THEN (SELECT count(*) FROM observations o WHERE o.target_id=tg.id AND o.toolset = r.theirs)::text ELSE '' END AS theirs_seen_here
FROM r JOIN targets tg ON tg.name = r.name ORDER BY 1, 3;
