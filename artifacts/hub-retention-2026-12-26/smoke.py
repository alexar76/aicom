"""Smoke test for the retention change, run inside the new image, offline: a started hub deletes old free-call counters and
addresses by itself, keeps recent ones, and its log names no caller address. Fails on the code before the change."""
import logging
import os
import tempfile
import time

os.chdir(tempfile.mkdtemp())
for name in [k for k in os.environ if k.startswith(("AIMARKET_", "AIFACTORY_", "DATABASE_URL"))]:
    del os.environ[name]
os.environ.update({"AIMARKET_AUTO_CRAWL": "0", "AIMARKET_FEDERATION_ASSAY": "0", "AIFACTORY_CRYPTO_ENABLED": "0",
                   "AIMARKET_SANDBOX_DB_PATH": os.path.abspath("trials.db"), "AIMARKET_SANDBOX_QUOTA_WINDOW": "hourly"})

import aimarket_hub
from aimarket_hub import sandbox_trials
from aimarket_hub.api import create_app
from aimarket_hub.config import HubConfig
from fastapi.testclient import TestClient

assert aimarket_hub.__version__ == "3.26.9", aimarket_hub.__version__
led = sandbox_trials._get_ledger()
old = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - 16 * 86400))
with led._backend.get_connection() as conn:
    conn.execute("INSERT INTO visitor_trials_windowed VALUES ('visitor-old', 'w', 1, ?)", (old,))
    conn.execute("INSERT INTO visitor_trials VALUES ('visitor-old', 1, ?)", (old,))
    conn.execute("INSERT INTO ip_hits VALUES ('203.0.113.1', ?)", (time.time() - 7300,))
    conn.commit()
led.consume("visitor-new")


def rows():
    with led._backend.get_connection() as conn:
        return [conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("visitor_trials_windowed", "visitor_trials", "ip_hits")]


with TestClient(create_app(HubConfig(db_path="hub.db"))) as client:
    assert client.get("/ai-market/v2/health").status_code == 200
    for _ in range(50):
        if rows() == [1, 0, 0]:
            break
        time.sleep(0.1)
    assert rows() == [1, 0, 0], rows()
    record = logging.LogRecord("uvicorn.access", 20, "", 1, '%s - "%s %s HTTP/%s" %d', ("203.0.113.1:5", "GET", "/x", "1.1", 200), None)
    for f in logging.getLogger("uvicorn.access").filters:
        f.filter(record)
    assert record.getMessage() == '- - "GET /x HTTP/1.1" 200', record.getMessage()
print("SMOKE-OK 3.26.9 retention")
