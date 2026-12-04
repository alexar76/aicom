#!/usr/bin/env python3
"""Discharge payout obligations that AIMarketEscrow has already paid.

    python3 scripts/reconcile_escrow_obligations.py            # dry-run
    python3 scripts/reconcile_escrow_obligations.py --apply

Run inside the hub container: it uses the hub's own escrow bridge, so it inherits the
configured contract, network and RPC pool rather than introducing a second source of
truth.

`outstanding_obligations_usd` is published on `/ai-market/v2/stats/live` as the hub's
solvency number — money the operator owes depositors and has not paid. For channels
funded through escrow it was always wrong: `close()` books the unspent remainder as a
debt because on the transfer path the operator is holding the deposit, but an escrow
deposit never leaves the contract and `settleChannel` returns it to the depositor
directly. The live hub was advertising $3.84 owed while the chain showed every one of
those four remainders already returned.

`channels._record_payout_obligation` no longer creates these. This script clears the
ones booked before that fix. Transfer-funded debts require separate payout evidence.

A closed escrow can discharge the operator's legacy remainder only when the finalized
contract state covers the same payee, asset and amount. V2 can assign a withdrawable
credit to the depositor. This is not proof of receipt in the depositor's wallet.
"""

from __future__ import annotations

import argparse
from contextlib import ExitStack, closing
from pathlib import Path
import sqlite3

# Both contracts retain the balance sent (or assigned as a pull credit) to the depositor.
TERMINAL = {"Settled", "Refunded", "Expired"}
OWED = """
    SELECT o.channel_id, o.wallet, o.chain, o.token, o.amount_cents, o.kind,
           c.escrow_channel, c.wallet AS funded_wallet, c.chain AS funded_chain,
           c.token AS funded_token,
           (SELECT COUNT(*) FROM channels other
            WHERE lower(other.escrow_channel)=lower(c.escrow_channel)) AS linked_channels
    FROM channel_payout_obligations o JOIN channels c USING(channel_id)
    WHERE o.status='owed' AND c.escrow_channel <> ''
"""


def confirmed_remainder(row, state, network):
    token = (network.addresses or {}).get(row["token"].upper())
    return (
        row["kind"] in {"close_remainder", "expiry_remainder"} and row["linked_channels"] == 1
        and row["chain"].lower() == row["funded_chain"].lower() == network.id.lower()
        and row["token"].upper() == row["funded_token"].upper() and bool(token)
        and state.exists and state.status_name in TERMINAL
        and state.channel_id.lower() == row["escrow_channel"].lower()
        and state.depositor.lower() == row["wallet"].lower() == row["funded_wallet"].lower()
        and state.token.lower() == token.lower()
        and 0 < row["amount_cents"] * 10_000 <= state.balance
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default="/app/data/channels.db")
    ap.add_argument("--bridge-db", help="existing escrow authorization database (default: configured path or sibling)")
    ap.add_argument("--apply", action="store_true", help="write changes (default: dry-run)")
    args = ap.parse_args()
    from aimarket_hub import chain_net
    from aimarket_hub.escrow_bridge import chain, config

    mode = "rw" if args.apply else "ro"
    uri = Path(args.db).resolve().as_uri() + "?mode=" + mode
    with ExitStack() as stack:
        conn = stack.enter_context(closing(sqlite3.connect(uri, uri=True)))
        conn.row_factory = sqlite3.Row
        rows = conn.execute(OWED).fetchall()
        confirmed = []
        unreadable = 0
        if rows:
            network = chain_net.network(config.network_id() or None)
            if not network.chain_id or chain.chain_id() != network.chain_id:
                print("Configured escrow network could not be verified; obligations retained")
                return 1
            # Channel IDs are depositor-chosen and can recur on a replacement escrow
            # contract. Only the recorded signature domain identifies the deployment.
            bridge_path = Path(args.bridge_db or config.db_path() or Path(args.db).with_name("escrow_bridge.db"))
            if not bridge_path.is_file():
                print("No escrow authorization database; obligations retained for manual verification")
                return 1
            bridge = stack.enter_context(closing(sqlite3.connect(bridge_path.resolve().as_uri() + "?mode=ro", uri=True)))
            for row in rows:
                bindings = bridge.execute("""
                    SELECT chain_id, lower(escrow_address), lower(escrow_channel),
                           lower(depositor), lower(token), MAX(CASE WHEN status='confirmed' THEN 1 ELSE 0 END)
                    FROM debit_authorizations WHERE ledger_channel=? GROUP BY 1,2,3,4,5
                """, (row["channel_id"],)).fetchall()
                if len(bindings) != 1:
                    continue
                chain_id, contract, escrow_id, depositor, token, confirmed_debit = bindings[0]
                expected_token = (network.addresses or {}).get(row["token"].upper(), "").lower()
                if (not confirmed_debit or not contract or chain_id != network.chain_id or escrow_id != row["escrow_channel"].lower()
                        or depositor != row["wallet"].lower() or not expected_token or token != expected_token):
                    continue
                try:
                    state = chain.read_channel(row["escrow_channel"], address=contract, block_tag="finalized")
                except Exception as exc:
                    unreadable += 1
                    print(f"{row['channel_id']}: finalized state unavailable ({type(exc).__name__})")
                    continue
                if confirmed_remainder(row, state, network):
                    confirmed.append((row, state.status_name))

        print(f"{len(confirmed)} of {len(rows)} escrow obligations covered by finalized state")
        if not args.apply:
            return int(unreadable > 0)
        changed = 0
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            for row, status in confirmed:
                # The chain read ran outside the write transaction. Recheck the obligation,
                # channel ownership and uniqueness together before discharging the debt.
                current = conn.execute(OWED + " AND o.channel_id=?", (row["channel_id"],)).fetchone()
                if current != row:
                    continue
                changed += conn.execute(
                    "UPDATE channel_payout_obligations SET status='settled', settled_at=datetime('now'), "
                    "payout_tx_hash=COALESCE(NULLIF(payout_tx_hash,''), ?) WHERE channel_id=? AND status='owed'",
                    ("escrow:" + status, row["channel_id"]),
                ).rowcount
        print(f"Discharged {changed} escrow obligations")
    return int(unreadable > 0)


if __name__ == "__main__":
    raise SystemExit(main())
