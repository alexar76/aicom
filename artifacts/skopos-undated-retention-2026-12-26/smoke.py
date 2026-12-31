"""Run inside the image against an empty Postgres: old requests go, with and without a time; recent ones stay."""
import os
import tempfile
from datetime import datetime, timedelta, timezone

import sys
sys.path.insert(0, "/app")
import api_server
from skopos.db import connect_for_config, init_db
from skopos.security.store import init_security_db

path = os.path.join(tempfile.mkdtemp(), "servers.yaml")
open(path, "w").write("servers:\n  - name: pushed\n    source: ssh_nginx_access_log\n    transport: agent-push\n    address: 9.9.9.9\n"
                      "    nginx: {access_log_path: /var/log/nginx/access.log}\n")
os.environ["SKOPOS_CONFIG_PATH"] = path
con = connect_for_config(api_server._skopos_cfg())
assert con.backend == "postgresql"
init_db(con)
init_security_db(con)
now = datetime.now(timezone.utc)
con.execute("DELETE FROM http_requests")
for path, seen, stored in (("old", 91, 91), ("new", 89, 89), ("undated-old", None, 91), ("undated-new", None, 1)):
    con.execute("INSERT INTO http_requests(server_name, path, ts_utc, line_raw, ingested_at_utc) VALUES('pushed', ?, ?, 'x', ?)",
                (path, seen and (now - timedelta(days=seen)).isoformat(), (now - timedelta(days=stored)).isoformat()))
con.commit()
got = api_server._apply_retention()
left = sorted(r["path"] for r in con.execute("SELECT path FROM http_requests").fetchall())
assert left == ["new", "undated-new"], (got, left)
assert got[1] == 2, got
print("SMOKE-OK undated retention")
