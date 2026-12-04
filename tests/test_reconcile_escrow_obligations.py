"""A legacy remainder stays owed until the finalized escrow covers that exact obligation."""
import sqlite3
import sys
from types import SimpleNamespace

import pytest

from scripts import reconcile_escrow_obligations as reconcile


@pytest.fixture
def ledger(tmp_path, monkeypatch):
    from aimarket_hub import chain_net
    from aimarket_hub.escrow_bridge import chain

    path = tmp_path / "channels.db"
    with sqlite3.connect(path) as conn:
        conn.executescript("""
        CREATE TABLE channels(channel_id TEXT PRIMARY KEY,wallet TEXT,chain TEXT,token TEXT,escrow_channel TEXT);
        CREATE TABLE channel_payout_obligations(channel_id TEXT PRIMARY KEY,wallet TEXT,chain TEXT,token TEXT,
            amount_cents INTEGER,kind TEXT,status TEXT,payout_tx_hash TEXT,settled_at TEXT);
        INSERT INTO channels VALUES ('local','buyer','base','USDC','channel');
        INSERT INTO channel_payout_obligations VALUES ('local','buyer','base','USDC',10,'close_remainder','owed','','');
        """)
    with sqlite3.connect(tmp_path / "escrow_bridge.db") as bridge:
        bridge.executescript("""
        CREATE TABLE debit_authorizations(ledger_channel,chain_id,escrow_address,escrow_channel,depositor,token,status);
        INSERT INTO debit_authorizations VALUES ('local',8453,'historical-contract','channel','buyer','token','confirmed');
        """)
    network = SimpleNamespace(id="base", chain_id=8453, addresses={"USDC":"token"})
    state = SimpleNamespace(exists=True, channel_id="channel", token="token", depositor="buyer",
                            status_name="Settled", balance=100000)
    monkeypatch.setattr(chain_net, "network", lambda *a, **k: network)
    monkeypatch.setattr(chain, "chain_id", lambda: 8453)
    monkeypatch.setattr(chain, "escrow_address", lambda: "new-contract")

    def read(channel, *, address, block_tag):
        assert (channel, address, block_tag) == ("channel", "historical-contract", "finalized")
        return state

    monkeypatch.setattr(chain, "read_channel", read)
    monkeypatch.setattr(sys, "argv", ["reconcile", "--db", str(path), "--apply"])
    return path, state


def status(path):
    with sqlite3.connect(path) as conn:
        return conn.execute("SELECT status FROM channel_payout_obligations").fetchone()[0]


@pytest.mark.parametrize("final_state", ["Settled", "Expired", "Refunded"])
def test_discharge_once_after_finalized_credit(ledger, final_state, monkeypatch):
    path, state = ledger
    state.status_name = final_state
    with monkeypatch.context() as m:
        m.setattr(sys, "argv", sys.argv[:-1])
        assert reconcile.main() == 0
    assert status(path) == "owed"
    assert reconcile.main() == 0
    assert reconcile.main() == 0
    assert status(path) == "settled"


@pytest.mark.parametrize(("field","value"), [
    ("depositor","other"), ("balance",99999), ("token","other"), ("status_name","Open"),
    ("channel_id","different"), ("exists",False),
])
def test_unproven_debts_remain_open(ledger, field, value):
    path, state = ledger
    setattr(state, field, value)
    assert reconcile.main() == 0
    assert status(path) == "owed"


def test_unavailable_finalized_state_preserves_the_obligation(ledger, monkeypatch):
    from aimarket_hub.escrow_bridge import chain
    path, _ = ledger
    def unavailable(*args, **kwargs):
        raise TimeoutError("fixture")
    monkeypatch.setattr(chain, "read_channel", unavailable)
    assert reconcile.main() == 1
    assert status(path) == "owed"


def test_reconciliation_rechecks_amount_if_changed_during_rpc(ledger, monkeypatch):
    from aimarket_hub.escrow_bridge import chain
    path, state = ledger
    def read(*args, **kwargs):
        with sqlite3.connect(path) as conn:
            conn.execute("UPDATE channel_payout_obligations SET amount_cents=20")
        return state
    monkeypatch.setattr(chain, "read_channel", read)
    assert reconcile.main() == 0
    assert status(path) == "owed"

@pytest.mark.parametrize("change", [
    "DELETE FROM debit_authorizations",
    "UPDATE debit_authorizations SET chain_id=31337",
    "UPDATE debit_authorizations SET escrow_address=''",
    "UPDATE debit_authorizations SET status='pending'",
    "INSERT INTO debit_authorizations VALUES ('local',8453,'other','channel','buyer','token','confirmed')",
])
def test_unbound_historical_contract_cannot_discharge_a_debt(ledger, change):
    path, _ = ledger
    with sqlite3.connect(path.with_name("escrow_bridge.db")) as bridge:
        bridge.execute(change)
    assert reconcile.main() == 0
    assert status(path) == "owed"
