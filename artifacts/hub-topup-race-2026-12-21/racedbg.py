"""Diagnostic pytest plugin (kit only): says what the shared SQLite connection was doing when a statement failed."""
import sqlite3, sys, threading
from aimarket_hub import db_backend as B

_orig_execute = B.SQLiteBackend.execute
_state = {}          # id(backend) -> (sql of the previous statement, its wrapped cursor, thread name)


class _Watch(B._LockedSQLiteCursor):
    def __init__(self, cursor, lock, sql):
        super().__init__(cursor, lock)
        self.sql, self.rows_read, self.finished = sql, 0, False

    def fetchone(self):
        row = super().fetchone()
        if row is None:
            self.finished = True
        else:
            self.rows_read += 1
        return row

    def fetchall(self):
        self.finished = True
        return super().fetchall()


def execute(self, sql, params=()):
    with self._lock:
        prev = _state.get(id(self))
        try:
            cur = self._conn.execute(sql, params)
        except sqlite3.Error as exc:
            p = prev[1] if prev else None
            sys.stderr.write(
                "RACEDBG error=%s name=%s in_tx_before_rollback=%s thread=%s\n  failing: %s\n  previous: %s\n"
                "  previous returned rows=%s finished=%s rows_read=%s by=%s\n" % (
                    exc, getattr(exc, "sqlite_errorname", "?"), self._conn.in_transaction,
                    threading.current_thread().name, " ".join(sql.split())[:110],
                    " ".join(p.sql.split())[:110] if p else None,
                    (p._cursor.description is not None) if p else None,
                    p.finished if p else None, p.rows_read if p else None, prev[2] if prev else None))
            self._abandon_failed_transaction()
            raise
        w = _Watch(cur, self._lock, sql)
        _state[id(self)] = (sql, w, threading.current_thread().name)
        self._last_cursor = w
        return w


B.SQLiteBackend.execute = execute
