"""Rehearse the upgrade and rollback against an isolated copy with disposable keys."""
import json,os,sys,sqlite3,tempfile
from pathlib import Path
from contextlib import closing
new=sys.argv[1]=='new'
pg=sys.argv[2]=='hub-hunt'
dsn='postgresql://postgres@127.0.0.1:5432/smoke' if pg else ''
for key in list(os.environ):
    if key.startswith(('AIMARKET_', 'AIFACTORY_', 'PG')) or 'DATABASE' in key: del os.environ[key]
with tempfile.TemporaryDirectory() as home:
    os.chdir(home)
    path='/copy/smoke.db' if not pg else home+'/unused.db'
    os.environ.update(AIMARKET_AUTO_CRAWL='0',AIMARKET_FEDERATION_ASSAY='0',AIMARKET_UPDATE_CHECK='0',
                      AIMARKET_DB_PATH=path,AIMARKET_HUB_URL='https://smoke.invalid',AIMARKET_CHANNELS_DB_PATH=home+'/channels.db',
                      AIMARKET_SIGNING_KEY_PATH=home+'/key',HOME=home,DATABASE_URL=dsn)
    sys.path.insert(0,'/app')
    import aimarket_hub as hub
    from aimarket_hub.api import create_app
    from aimarket_hub.config import HubConfig
    from aimarket_hub.signing import Signer
    from aimarket_hub.database import HubDatabase
    from fastapi.testclient import TestClient
    def state():
        if pg:
            import psycopg
            db=psycopg.connect(dsn)
        else:
            db=sqlite3.connect(path)
        with closing(db):
            versions=[r[0] for r in db.execute('select version from _migrations order by version')]
            counts=[db.execute('select count(*) from '+t).fetchone()[0] for t in
                    ('credit_topup_quotes','card_topups','credit_ledger','pipeline_refunds','channels','invocation_stats')]
            return versions,counts
    before,counts=state()
    # The canary has 1-78 without 74 (its dynamis-meter image skipped it); 3.22.9 fills the gap.
    assert set(before) <= set(range(1,81)) and len(before) >= 77
    db=HubDatabase(path,database_url=dsn)
    after,counts2=state()
    assert after==list(range(1,81)) and counts==counts2
    assert (new or before==after) and hub.__version__==('3.22.9' if new else '3.22.0')
    config=HubConfig()
    app=create_app(config=config,db=db,signer=Signer(config.signing_key_path,pqc=True))
    with TestClient(app) as client:
        for route in ['/ai-market/v2/health','/.well-known/ai-market.json','/.well-known/agent-card.json','/mcp/server-card','/']:
            res=client.get(route)
            assert res.status_code==200, (route,res.status_code)
            if route.endswith('health'):
                assert res.json()['version']==hub.__version__
                assert res.json()['database_backend']==('postgresql' if pg else 'sqlite')
            if route.endswith('ai-market.json'):
                doc=res.json()
                assert doc['hub_version']==hub.__version__ and Signer.verify_object_signature(doc,doc['signature']['public_key'])
    print(json.dumps(dict(mode=sys.argv[1],version=hub.__version__,schema=[max(before),max(after)],counts_unchanged=counts==counts2,routes=5)))
