"""Aggregate existing Hub or Factory ledgers without starting either application."""
from contextlib import closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import sqlite3
import sys
import time

CHANNELS = {
    "channels_by_status": "SELECT status, COUNT(*) AS n FROM channels GROUP BY status",
    "open_balance_mismatches": """
        SELECT COUNT(*) AS n FROM channels c LEFT JOIN (
            SELECT channel_id, SUM(amount_cents) AS held FROM channel_holds
            WHERE status='held' GROUP BY channel_id
        ) h ON h.channel_id=c.channel_id WHERE c.status='open' AND
        (c.balance_cents < 0 OR c.used_cents < 0 OR
         c.balance_cents+c.used_cents+COALESCE(h.held,0) <> c.original_deposit_cents)""",
    "active_channel_holds": """
        SELECT COUNT(*) AS n, COALESCE(SUM(amount_cents),0) AS cents, MIN(created_at) AS oldest
        FROM channel_holds WHERE status='held'""",
    "payout_obligations": """
        SELECT chain,token,kind,COUNT(*) AS n,SUM(amount_cents) AS cents,MIN(created_at) AS oldest
        FROM channel_payout_obligations WHERE status='owed' GROUP BY chain,token,kind""",
}
HUB = {
    "active_credit_holds": """
        SELECT COUNT(*) AS n,COALESCE(SUM(amount_mc),0) AS millicredits,MIN(created_at) AS oldest
        FROM credit_holds WHERE status='held'""",
    "credit_reserve_mismatches": """
        SELECT COUNT(*) AS n FROM credit_accounts a LEFT JOIN (
          SELECT account_id,SUM(amount_mc) AS amount_mc FROM credit_holds
          WHERE status='held' GROUP BY account_id
        ) h ON a.account_id=h.account_id WHERE a.held_mc<>COALESCE(h.amount_mc,0)""",
    "payment_proofs": """
        SELECT network,asset,status,COUNT(*) AS n,
            SUM(CASE WHEN COALESCE(receipt_id,'')='' THEN 1 ELSE 0 END) AS without_receipt,
            SUM(CASE WHEN COALESCE(receipt_id,'')='' THEN CAST(amount_atomic AS NUMERIC) ELSE 0 END) AS units_without_receipt
        FROM x402_payments GROUP BY network,asset,status""",
    "consumed_invoices_without_payment_row": """
        SELECT COUNT(*) AS n FROM settle_invoices i WHERE i.consumed_at>0 AND NOT EXISTS
        (SELECT 1 FROM x402_payments x WHERE x.nonce=i.nonce)""",
    "verified_settlements_in_flight": """
        SELECT status,COUNT(*) AS n,MIN(created_at) AS oldest FROM verified_settlements
        WHERE status IN ('pending','processing') GROUP BY status""",
    "pipeline_refunds": """
        SELECT COUNT(*) AS n, COALESCE(SUM(busy),0) AS busy FROM pipeline_refunds""",
    "card_topups": "SELECT livemode,status,COUNT(*) AS n FROM card_topups GROUP BY livemode,status",
    "observed_deposits": """SELECT status,COUNT(*) AS n,SUM(amount_units) AS units,
        MIN(seen_at) AS oldest FROM hub_deposits GROUP BY status""",
    "topups_redeeming": """SELECT COUNT(*) AS n,MIN(redeeming_since) AS oldest
        FROM credit_topup_quotes WHERE status='redeeming'""",
    "publisher_withdrawals": """SELECT status,COUNT(*) AS n,MIN(created_at) AS oldest
        FROM publisher_withdrawals GROUP BY status""",
}
FACTORY = {
    "orders": "SELECT status,COUNT(*) AS n FROM orders GROUP BY status",
    "licenses": "SELECT status,COUNT(*) AS n FROM licenses GROUP BY status",
    "paid_orders_missing_license": """
        SELECT COUNT(*) AS n FROM orders o WHERE o.status='paid' AND NOT EXISTS
        (SELECT 1 FROM licenses l WHERE l.order_id=o.id AND l.license_key=o.license_key)""",
}


def snapshot(queries, path, dsn=""):
    pg = dsn.startswith(("postgres://", "postgresql://"))
    if pg:
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5,
            options="-c default_transaction_read_only=on -c statement_timeout=6000")
    else:
        path = Path(path).resolve()
        if not path.is_file():
            return {"status": "configured_file_absent"}
        conn = sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=2)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
    results = {}
    with closing(conn):
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY" if pg else "BEGIN")
        for name, sql in queries.items():
            if pg:
                conn.execute("SAVEPOINT audit_query")
            else:
                deadline = time.monotonic() + 6
                conn.set_progress_handler(lambda: int(time.monotonic() > deadline), 5000)
            try:
                results[name] = [dict(r) for r in conn.execute(sql)]
            except Exception as exc:
                results[name] = {"error": type(exc).__name__}
                if pg:
                    conn.execute("ROLLBACK TO SAVEPOINT audit_query")
            if pg:
                conn.execute("RELEASE SAVEPOINT audit_query")
    return {"backend": "postgres" if pg else "sqlite", "results": results}


if __name__ == "__main__":
    report = {"utc": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    if sys.argv[1:] == ["factory"]:
        # Factory's existing checkout database on the data volume.
        report["commerce"] = snapshot(FACTORY, Path(os.getenv("AIFACTORY_DATA_ROOT", "/app/data"))/"store"/"commerce.db")
    elif sys.argv[1:] == ["hub"]:
        dsn = os.getenv("DATABASE_URL", "")
        for key, queries, env, default in [
            ("hub", HUB, "AIMARKET_DB_PATH", "data/hub.db"),
            ("channels", CHANNELS, "AIMARKET_CHANNELS_DB_PATH", "data/channels.db"),
        ]:
            try:
                report[key] = snapshot(queries, os.getenv(env) or default, dsn)
            except Exception as exc:
                report[key] = {"error": type(exc).__name__}
    else:
        raise SystemExit("use factory or hub")
    print(json.dumps(report, default=str))
