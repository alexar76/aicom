"""Run inside the image against an empty Postgres: old refused attempts go, recent ones stay, and the index exists."""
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
con.execute("DELETE FROM port_knock_events")
for name, seen, stored in (("old", 91, 91), ("new", 89, 89), ("undated-old", None, 91), ("undated-new", None, 1)):
    con.execute("INSERT INTO port_knock_events(server_name, remote_addr, event_type, ts_utc, line_raw, line_sha1, ingested_at_utc)"
                " VALUES('pushed', '203.0.113.1', 'ufw_block', ?, 'x', ?, ?)",
                (seen and (now - timedelta(days=seen)).isoformat(), name, (now - timedelta(days=stored)).isoformat()))
con.commit()
got = api_server._apply_retention()
left = sorted(r["line_sha1"] for r in con.execute("SELECT line_sha1 FROM port_knock_events").fetchall())
assert left == ["new", "undated-new"], (got, left)
assert got[2] == 2, got
assert con.execute("SELECT 1 AS x FROM pg_indexes WHERE indexname = 'idx_port_knock_ts'").fetchone()
print("SMOKE-OK knock retention")
