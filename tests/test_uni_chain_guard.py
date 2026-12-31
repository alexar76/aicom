"""aicom-uni-chain-guard: the UNI bubble chain's state file is kept loadable and a good copy is kept beside it.

The cases are the ones that happened: on 2026-12-30 the file was cut inside its history member, on
2026-10-03 (the monitor's chain) before the chain's own members were complete.
"""
from __future__ import annotations

import importlib.machinery
import importlib.util
import json
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/ops/uni-chain-guard/aicom-uni-chain-guard"


def _state(block: int = 7, history: bool = False) -> bytes:
    core = {"block": {"number": hex(block)},
            "accounts": {"0x5fbdb2315678afecb367f032d93f642f64180aa3": {"nonce": 1, "balance": "0x0", "code": "0x60", "storage": {"0x1": "0x2"}}},
            "best_block_number": block,
            "blocks": [{"header": {"number": hex(i)}} for i in range(block + 1)],
            "transactions": [{"hash": "0x" + "ab" * 32}]}
    body = json.dumps(core, separators=(",", ":")).encode()
    if history:
        tail = json.dumps({"historical_states": {str(i): {"0xaa": {"storage": {"0x1": "0x" + "cd" * 32}}} for i in range(block + 1)}},
                          separators=(",", ":")).encode()
        body = body[:-1] + b"," + tail[1:]
    return body


class Fake:
    """Stands in for Docker and the chain: records calls, answers as told."""

    def __init__(self, status: str = "running", restarting: bool = False, exit_code: int = 0, restarts: int = 0,
                 up: bool = True):
        self.c = {"status": status, "restarting": restarting, "exit_code": exit_code, "restarts": restarts}
        self.up = up
        self.calls: list[tuple[str, ...]] = []
        self.loadable = lambda data: True

    def docker(self, *args: str, timeout: int = 90):
        self.calls.append(args)
        if args[0] == "stop":
            self.c.update(status="exited", restarting=False, exit_code=143)
            self.up = False
        if args[0] in ("start", "restart"):
            ok = self.loadable(self.guard.STATE.read_bytes() if self.guard.STATE.exists() else b"")
            self.c.update(status="running" if ok else "restarting", restarting=not ok)
            self.up = ok
        return 0, ""

    def verbs(self) -> list[str]:
        return [a[0] for a in self.calls if a[0] != "inspect"]


@pytest.fixture
def guard(tmp_path, monkeypatch):
    loader = importlib.machinery.SourceFileLoader("uni_chain_guard", str(SCRIPT))
    spec = importlib.util.spec_from_loader("uni_chain_guard", loader)
    mod = importlib.util.module_from_spec(spec)
    loader.exec_module(mod)
    state_dir = tmp_path / "state"
    state_dir.mkdir()
    monkeypatch.setattr(mod, "STATE", state_dir / "anvil-state.json")
    monkeypatch.setattr(mod, "KEEP", tmp_path / "keep")
    monkeypatch.setattr(mod, "START_WAIT_S", 1)
    monkeypatch.setattr(mod, "SNAPSHOT_EVERY_S", 0)
    return mod


def wire(guard, monkeypatch, fake: Fake) -> Fake:
    fake.guard = guard
    monkeypatch.setattr(guard, "docker", fake.docker)
    monkeypatch.setattr(guard, "container_state", lambda: dict(fake.c))
    monkeypatch.setattr(guard, "rpc_block", lambda *a, **k: 7 if fake.up else None)
    return fake


# ── reading the file ─────────────────────────────────────────────────────────────────────────────

def test_a_complete_state_without_history_is_plain(guard):
    kind, core = guard.inspect_state(_state())
    assert kind == "plain" and core == _state()


def test_history_is_left_out_of_the_core(guard):
    kind, core = guard.inspect_state(_state(history=True))
    assert kind == "has-history"
    assert json.loads(core) == json.loads(_state()), "the core is the chain's own members, nothing else"


def test_a_cut_inside_the_history_still_gives_the_whole_chain(guard):
    """30 December: the file stopped in the middle of a string of historical_states."""
    whole = _state(history=True)
    cut = whole[: len(whole) - 37]
    with pytest.raises(ValueError):
        json.loads(cut)
    kind, core = guard.inspect_state(cut)
    assert kind == "has-history" and json.loads(core)["best_block_number"] == 7


def test_a_cut_before_the_history_is_unreadable(guard):
    whole = _state(history=True)
    assert guard.inspect_state(whole[: whole.find(b'"blocks"') + 30]) == ("cut", None)
    assert guard.inspect_state(_state()[:-5]) == ("cut", None)


@pytest.mark.parametrize("data", [None, b"", b"not json", b"[]", b'{"block":{}}', b'{"block":{},"accounts":{},"best_block_number":1}'])
def test_what_is_not_a_state_is_not_taken_for_one(guard, data):
    kind, core = guard.inspect_state(data)
    assert kind in ("missing", "cut") and core is None


def test_a_file_that_changes_while_it_is_read_is_not_used(guard, tmp_path, monkeypatch):
    p = tmp_path / "f.json"
    p.write_bytes(_state())
    real = Path.read_bytes
    def growing(self):
        data = real(self)
        with open(self, "ab") as f:
            f.write(b"x")
        return data
    monkeypatch.setattr(Path, "read_bytes", growing)
    assert guard.read_stable(p, tries=3, pause=0) is None


def test_a_write_replaces_the_file_whole_and_keeps_its_mode(guard, tmp_path):
    p = tmp_path / "s.json"
    p.write_bytes(b"old")
    p.chmod(0o640)
    guard.atomic_write(p, b"new", p.stat())
    assert p.read_bytes() == b"new" and (p.stat().st_mode & 0o777) == 0o640
    assert not list(tmp_path.glob("*.tmp-guard"))


# ── deciding ─────────────────────────────────────────────────────────────────────────────────────

RUNNING = {"status": "running", "restarting": False, "exit_code": 0, "restarts": 0}
LOOPING = {"status": "restarting", "restarting": True, "exit_code": 2, "restarts": 577}
STOPPED = {"status": "exited", "restarting": False, "exit_code": 143, "restarts": 0}
KILLED = {"status": "exited", "restarting": False, "exit_code": 137, "restarts": 0}


@pytest.mark.parametrize("up,c,kind,mb,misses,good,want", [
    (True, RUNNING, "has-history", 10, 0, True, "none"),
    (True, RUNNING, "plain", 500, 0, True, "none"),            # nothing to strip
    (True, RUNNING, "has-history", 49, 0, True, "compact"),
    (True, RUNNING, "busy", 0, 0, True, "none"),
    (False, LOOPING, "has-history", 116, 1, False, "strip"),   # 30 December, at once
    (False, LOOPING, "cut", 5, 1, True, "restore"),
    (False, LOOPING, "missing", 0, 1, True, "restore"),
    (False, LOOPING, "cut", 5, 1, False, "no-good-copy"),
    (False, LOOPING, "plain", 14, 1, True, "wait"),
    (False, LOOPING, "plain", 14, 3, True, "restore"),
    (False, KILLED, "has-history", 14, 1, True, "strip"),
    (False, STOPPED, "has-history", 14, 9, True, "stopped-on-purpose"),
    (False, STOPPED, "plain", 14, 9, True, "stopped-on-purpose"),
    (False, STOPPED, "cut", 14, 1, True, "restore"),
    (False, RUNNING, "plain", 14, 1, True, "wait"),            # loading, give it time
    (False, RUNNING, "plain", 14, 3, True, "restart"),
    (False, RUNNING, "busy", 0, 1, True, "wait"),
    (False, {"status": "absent", "restarting": False, "exit_code": None, "restarts": 0}, "cut", 0, 5, True, "no-container"),
])
def test_plan(guard, up, c, kind, mb, misses, good, want):
    assert guard.plan(up, c, kind, mb, misses, good) == want


# ── whole runs ───────────────────────────────────────────────────────────────────────────────────

def test_a_healthy_chain_gets_a_good_copy_without_its_history(guard, monkeypatch):
    fake = wire(guard, monkeypatch, Fake())
    guard.STATE.write_bytes(_state(history=True))
    assert guard.run() == 0
    assert json.loads((guard.KEEP / "last-good.json").read_bytes()) == json.loads(_state())
    assert fake.verbs() == [], "a healthy chain is not touched"
    status = json.loads((guard.KEEP / "status.json").read_text())
    assert status["ok"] is True and status["good_block"] == 7 and status["plan"] == "none"


def test_the_earlier_copy_is_kept_when_the_state_moves_on(guard, monkeypatch):
    wire(guard, monkeypatch, Fake())
    guard.STATE.write_bytes(_state(block=7))
    guard.run()
    guard.STATE.write_bytes(_state(block=9))
    guard.run()
    assert guard.block_of((guard.KEEP / "last-good.json").read_bytes()) == 9
    assert guard.block_of((guard.KEEP / "last-good.prev.json").read_bytes()) == 7


def test_an_unchanged_state_is_not_copied_again(guard, monkeypatch):
    wire(guard, monkeypatch, Fake())
    guard.STATE.write_bytes(_state())
    guard.run()
    first = (guard.KEEP / "last-good.json").stat().st_mtime_ns
    guard.run()
    assert (guard.KEEP / "last-good.json").stat().st_mtime_ns == first
    assert not (guard.KEEP / "last-good.prev.json").exists()


def test_the_cut_of_30_december_is_repaired_in_one_run_without_a_good_copy(guard, monkeypatch):
    whole = _state(history=True)
    cut = whole[: len(whole) - 41]
    guard.STATE.write_bytes(cut)
    fake = wire(guard, monkeypatch, Fake(status="restarting", restarting=True, exit_code=2, restarts=577, up=False))
    fake.loadable = lambda data: guard.inspect_state(data)[0] == "plain"
    assert guard.run() == 0
    assert json.loads(guard.STATE.read_bytes()) == json.loads(_state()), "the chain's own members, complete"
    assert fake.verbs()[-1] == "start" and "stop" in fake.verbs()
    kept = list(guard.KEEP.glob("unreadable-*.json"))
    assert len(kept) == 1 and kept[0].read_bytes() == cut, "the cut file is kept, not deleted"
    assert (guard.KEEP / "last-good.json").exists(), "the repaired state becomes the good copy"
    status = json.loads((guard.KEEP / "status.json").read_text())
    assert status["last_action"] == "strip" and status["ok"] is True and status["misses"] == 0


def test_an_unreadable_file_is_replaced_by_the_good_copy(guard, monkeypatch):
    wire(guard, monkeypatch, Fake())
    guard.STATE.write_bytes(_state(block=7, history=True))
    guard.run()                                    # takes the good copy
    broken = _state(block=9)[:200]
    guard.STATE.write_bytes(broken)
    fake = wire(guard, monkeypatch, Fake(status="restarting", restarting=True, exit_code=2, restarts=3, up=False))
    assert guard.run() == 0
    assert guard.block_of(guard.STATE.read_bytes()) == 7
    assert [p.read_bytes() for p in guard.KEEP.glob("unreadable-*.json")] == [broken]
    assert fake.verbs() == ["stop", "stop", "start"]


def test_the_restored_file_keeps_the_owner_and_mode_of_the_broken_one(guard, monkeypatch):
    wire(guard, monkeypatch, Fake())
    guard.STATE.write_bytes(_state())
    guard.STATE.chmod(0o600)
    guard.run()
    guard.STATE.write_bytes(b"{")
    guard.STATE.chmod(0o640)
    wire(guard, monkeypatch, Fake(status="restarting", restarting=True, exit_code=2, up=False))
    guard.run()
    assert (guard.STATE.stat().st_mode & 0o777) == 0o640


def test_without_a_good_copy_an_unreadable_file_is_left_for_a_person(guard, monkeypatch):
    guard.STATE.write_bytes(b'{"block":')
    fake = wire(guard, monkeypatch, Fake(status="restarting", restarting=True, exit_code=2, up=False))
    assert guard.run() == 1
    assert guard.STATE.read_bytes() == b'{"block":' and fake.verbs() == []
    assert json.loads((guard.KEEP / "status.json").read_text())["plan"] == "no-good-copy"


def test_a_container_somebody_stopped_is_not_started(guard, monkeypatch):
    wire(guard, monkeypatch, Fake())
    guard.STATE.write_bytes(_state(history=True))
    guard.run()
    fake = wire(guard, monkeypatch, Fake(status="exited", exit_code=143, up=False))
    for _ in range(5):
        assert guard.run() == 1
    assert fake.verbs() == [] and guard.inspect_state(guard.STATE.read_bytes())[0] == "has-history"


def test_a_slow_start_is_given_time_before_anything_is_done(guard, monkeypatch):
    wire(guard, monkeypatch, Fake())
    guard.STATE.write_bytes(_state())
    guard.run()
    fake = wire(guard, monkeypatch, Fake(status="running", up=False))
    assert guard.run() == 1 and guard.run() == 1
    assert fake.verbs() == []
    assert guard.run() == 0, "third miss: restart"
    assert fake.verbs() == ["restart"]


def test_a_large_state_is_written_back_without_its_history(guard, monkeypatch):
    monkeypatch.setattr(guard, "MAX_STATE_MB", 0.0001)
    fake = wire(guard, monkeypatch, Fake())
    guard.STATE.write_bytes(_state(history=True))
    assert guard.run() == 0
    assert guard.inspect_state(guard.STATE.read_bytes())[0] == "plain"
    assert fake.verbs() == ["stop", "stop", "start"]
    assert json.loads((guard.KEEP / "status.json").read_text())["last_action"] == "compact"


def test_compaction_survives_a_stop_that_cuts_the_file(guard, monkeypatch):
    """Stopping anvil can cut its last dump; the state read before the stop is used then."""
    monkeypatch.setattr(guard, "MAX_STATE_MB", 0.0001)
    fake = wire(guard, monkeypatch, Fake())
    good = _state(history=True)
    guard.STATE.write_bytes(good)
    real = fake.docker
    def stop_cuts(*args, timeout=90):
        if args[0] == "stop" and guard.STATE.exists() and guard.STATE.read_bytes() == good:
            guard.STATE.write_bytes(good[:150])
        return real(*args, timeout=timeout)
    monkeypatch.setattr(guard, "docker", stop_cuts)
    assert guard.run() == 0
    assert json.loads(guard.STATE.read_bytes()) == json.loads(_state())


def test_only_the_newest_unreadable_files_are_kept(guard, monkeypatch):
    guard.KEEP.mkdir(parents=True)
    for stamp in ("20261001T000000Z", "20261002T000000Z", "20261003T000000Z"):
        (guard.KEEP / f"unreadable-{stamp}.json").write_bytes(b"x")
    guard.STATE.write_bytes(b"y")
    guard.quarantine("test")
    names = sorted(p.name for p in guard.KEEP.glob("unreadable-*.json"))
    assert len(names) == 2 and "unreadable-20261001T000000Z.json" not in names and "unreadable-20261002T000000Z.json" not in names


def test_a_dry_run_changes_nothing(guard, monkeypatch, capsys):
    whole = _state(history=True)
    guard.STATE.write_bytes(whole[:-30])
    fake = wire(guard, monkeypatch, Fake(status="restarting", restarting=True, exit_code=2, up=False))
    assert guard.run(dry=True) == 0
    assert guard.STATE.read_bytes() == whole[:-30] and fake.verbs() == []
    assert "-> strip" in capsys.readouterr().out
    assert not (guard.KEEP / "status.json").exists()
