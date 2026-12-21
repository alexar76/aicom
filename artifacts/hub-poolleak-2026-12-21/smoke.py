"""Smoke for hub 3.23.3: a session dropped without commit/rollback returns its connection at the next checkout.
Runs inside the hub image or venv; no database needed (a fake pool). Fails on 3.23.2 and older."""
import contextvars, gc, logging
from aimarket_hub import __version__
from aimarket_hub.db_backend import PostgresBackend

class Conn:
    def __init__(self, n): self.n = n; self.info = type("I", (), {"transaction_status": 0})()
    def execute(self, sql, params=()): return type("C", (), {"fetchall": lambda s: [], "fetchone": lambda s: None, "rowcount": 0, "description": None})()
    def commit(self): pass
    def rollback(self): pass

class Pool:
    def __init__(self): self.out = set(); self.n = 0
    def getconn(self):
        if len(self.out) >= 2: raise SystemExit("pool exhausted: the leak is not reclaimed")
        self.n += 1; self.out.add(self.n); return Conn(self.n)
    def putconn(self, c): self.out.discard(c.n)

logging.basicConfig(level=logging.ERROR)
b = object.__new__(PostgresBackend); b._pool = Pool(); b.database_url = "postgresql://fake/fake"
b._last_conn = None; b._last_cursor = None; b._dirty = False
for _ in range(4):
    contextvars.copy_context().run(lambda: b.execute("UPDATE t SET n = n + 1")); gc.collect()
b.execute("SELECT 1")
print(f"smoke ok: hub {__version__}, leaked connections reclaimed: {b.leaked_connections}")
