"""Reconcile Base USDC entries lacking a Hub receipt. Output contains totals only."""
from collections import Counter
import hashlib
import json
import os
from pathlib import Path
import re
import sqlite3
from datetime import datetime, timezone
from urllib.request import Request, urlopen

TOKEN = "0x833589fcd6edb6e08f4c7c32d4f71b54bda02913"
TRANSFER = "0xddf252ad1be2c89b69c2b068fc378daa952ba7f163c4a11628f55a4df523b3ef"


def rpc(method, args):
    for url in ("https://mainnet.base.org", "https://base-rpc.publicnode.com"):
        try:
            req = Request(url, data=json.dumps(dict(id=1,jsonrpc="2.0",method=method,params=args)).encode(),
                          headers={"Content-Type":"application/json","User-Agent":"alexar76-owner-reconciliation"})
            with urlopen(req, timeout=6) as result:
                data = json.load(result)
            if "result" in data:
                return data["result"]
        except (OSError,ValueError):
            continue
    raise RuntimeError("RPC unavailable")


def transfer_status(row, finalized):
    tx = row["settle_tx_hash"] or ""
    if not re.fullmatch(r"0x[0-9a-fA-F]{64}", tx):
        return "missing_transaction_hash"
    receipt = rpc("eth_getTransactionReceipt", [tx])
    if not receipt:
        return "no_rpc_receipt"
    if int(receipt["blockNumber"], 16) > finalized:
        return "not_finalized"
    if receipt["status"] != "0x1":
        return "reverted"
    for log in receipt.get("logs", []):
        topics = log.get("topics", [])
        if (len(topics) == 3 and topics[0].lower() == TRANSFER and log["address"].lower() == TOKEN
                and "0x"+topics[1][-40:].lower() == (row["payer"] or "").lower()
                and "0x"+topics[2][-40:].lower() == (row["pay_to"] or "").lower()
                and int(log["data"],16) == int(row["amount_atomic"])):
            return "finalized_matching_transfer"
    return "transfer_not_matched"


def main():
    dsn = os.getenv("DATABASE_URL", "")
    pg = dsn.startswith(("postgres://", "postgresql://"))
    if pg:
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(dsn, row_factory=dict_row, connect_timeout=5,
            options="-c default_transaction_read_only=on -c statement_timeout=6000")
        conn.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ, READ ONLY")
    else:
        db = Path(os.getenv("AIMARKET_DB_PATH") or "data/hub.db").resolve(strict=True)
        conn = sqlite3.connect(db.as_uri()+"?mode=ro", uri=True, timeout=3)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA query_only=ON")
        conn.execute("BEGIN")

    def query(statement, *values):
        if pg:
            statement = statement.replace("?", "%s")
            statement = re.sub(r"json_valid\((\w+)\)", r"NULLIF(\1,'') IS NOT NULL", statement)
            statement = re.sub(r"json_extract\((\w+),'\$\.([\w.]+)'\)",
                lambda m: "(NULLIF(" + m[1]+",'')::jsonb #>> '{" + m[2].replace(".",",")+"}')", statement)
        return conn.execute(statement,values).fetchall()
    rows = []
    for row in query("""SELECT nonce,settle_tx_hash,payer,pay_to,amount_atomic,capability_id FROM x402_payments
        WHERE status='settled' AND lower(asset)=? AND lower(network)='base' AND COALESCE(receipt_id,'')=''""", TOKEN):
        # Join on BOTH the stored offer and payment, as the normal delivery path does.
        answers = query("""SELECT json_extract(response_json,'$.status') AS status,
              json_extract(response_json,'$.receipt.nonce') AS proof FROM seller_operations
              WHERE json_valid(state_json) AND json_valid(response_json)
                AND json_extract(state_json,'$.offer.invoice.nonce')=?
                AND lower(json_extract(state_json,'$.request.tx_hash'))=lower(?)""",row["nonce"],row["settle_tx_hash"])
        refunds = query("""SELECT json_extract(response_json,'$.tx_hash') AS refund_tx FROM pipeline_refunds WHERE lower(original_tx_hash)=lower(?)
              AND json_valid(response_json) AND json_extract(response_json,'$.status')='refunded'""",row["settle_tx_hash"])
        confirmation = hashlib.sha256(("delivery|" + (row["settle_tx_hash"] or "").lower()).encode()).hexdigest()
        buyer = query("SELECT 1 FROM delivery_confirmations WHERE id=? AND kind='delivery'", confirmation)
        linkage = ("recorded_refund" if refunds else "buyer_confirmed_delivery" if buyer else
                   "stored_delivery_receipt" if any(r["proof"] and r["status"] == "completed" for r in answers)
                   else "no_matching_delivery_or_refund_record")
        rows.append((row, linkage, refunds[0]["refund_tx"] if refunds else None))
    conn.close()
    finalized = None
    if rows:
        try:
            if int(rpc("eth_chainId", []),16) == 8453:
                finalized = int(rpc("eth_getBlockByNumber", ["finalized",False])["number"],16)
        except (OSError,TypeError,ValueError,RuntimeError):
            pass
    count,units,routes = Counter(),Counter(),Counter()
    for row,linkage,refund_tx in rows:
        try:
            status = transfer_status(row,finalized) if finalized is not None else "rpc_unavailable"
        except (OSError,TypeError,ValueError,RuntimeError,KeyError):
            status = "rpc_unavailable"
        if refund_tx and finalized is not None:
            reverse = dict(settle_tx_hash=refund_tx, payer=row["pay_to"], pay_to=row["payer"],
                           amount_atomic=row["amount_atomic"])
            try:
                if transfer_status(reverse, finalized) == "finalized_matching_transfer":
                    linkage = "finalized_full_refund"
            except (OSError,TypeError,ValueError,RuntimeError,KeyError):
                pass
        routes["credits_topup" if row["capability_id"] == "credits.topup" else "other"] += 1
        count[status,linkage] += 1
        units[status,linkage] += int(row["amount_atomic"])
    print(json.dumps({"utc":datetime.now(timezone.utc).isoformat(timespec="seconds"),"asset":"Base USDC",
                      "finalized_block":finalized,"routes":dict(routes),"groups":[dict(network_check=k[0],local_evidence=k[1],
                      count=n,atomic_units=units[k]) for k,n in sorted(count.items())]}))


if __name__ == "__main__":
    main()
