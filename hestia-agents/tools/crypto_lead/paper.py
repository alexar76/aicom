"""Forward paper positions using the Uniswap v3 ETH/USDC pool on Base."""

import json
import logging
import time
from urllib.request import Request, urlopen

UNIT = 10  # quote currency per hypothetical position
USDC = "833589fcd6edb6e08f4c7c32d4f71b54bda02913"
WETH = "4200000000000000000000000000000000000006"
QUOTER = "0x3d4e44eb1374240ce5f1b871ab261cd16335b76a"


def rpc(method, params):
    body = {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}
    req = Request(
        "https://mainnet.base.org",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "User-Agent": "aicom-paper/1"},
    )
    with urlopen(req, timeout=6) as response:  # noqa: S310 - fixed Base HTTPS origin
        return json.load(response)["result"]


def dex(amount, buy):
    first, second = (USDC, WETH) if buy else (WETH, USDC)
    words = [int(first, 16), int(second, 16), int(amount), 500, 0]
    data = "0xc6a5026a" + "".join(f"{w:064x}" for w in words)
    block = rpc("eth_blockNumber", [])
    result = rpc("eth_call", [{"to": QUOTER, "data": data}, block])
    if len(result) != 258 or int(result[2:66], 16) <= 0:
        raise ValueError("invalid QuoterV2 result")
    return int(result[2:66], 16), block


def update(db):
    db.execute("""CREATE TABLE IF NOT EXISTS paper_positions(
      venue TEXT, symbol TEXT, signal_ms INTEGER, opened INTEGER, reference TEXT,
      quantity TEXT, due INTEGER, closed INTEGER, proceeds REAL, exit_reference TEXT,
      PRIMARY KEY(venue,symbol,signal_ms))""")
    now = int(time.time())
    entries = db.execute(
        """SELECT a.entry_ms FROM alerts a WHERE a.symbol='ETHUSDT' AND a.observed_ms>=?
        AND NOT EXISTS (SELECT 1 FROM paper_positions p WHERE p.venue='uniswap'
            AND p.symbol=a.symbol AND p.signal_ms=a.entry_ms)""",
        ((now - 45) * 1000,),
    ).fetchall()
    for (signal,) in entries:
        try:
            quantity, block = dex(UNIT * 10**6, True)
            opened = int(time.time())
            with db:
                db.execute(
                    "INSERT OR IGNORE INTO paper_positions "
                    "VALUES('uniswap','ETHUSDT',?,?,?,?,?,NULL,NULL,NULL)",
                    (signal, opened, block, str(quantity), opened + 3600),
                )
        except Exception:
            logging.exception("Uniswap entry quote unavailable for signal %s", signal)

    exits = db.execute(
        "SELECT signal_ms,quantity FROM paper_positions "
        "WHERE venue='uniswap' AND symbol='ETHUSDT' AND closed IS NULL AND due<=?",
        (now,),
    ).fetchall()
    for signal, qty in exits:
        try:
            amount, block = dex(int(qty), False)
            with db:
                db.execute(
                    "UPDATE paper_positions SET closed=?,proceeds=?,exit_reference=? "
                    "WHERE venue='uniswap' AND symbol='ETHUSDT' AND signal_ms=? AND closed IS NULL",
                    (int(time.time()), amount / 10**6, block, signal),
                )
        except Exception:
            logging.exception("Uniswap exit quote unavailable for signal %s", signal)
