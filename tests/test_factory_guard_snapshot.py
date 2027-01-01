"""The factory guard's hourly copy: the live database goes in, its rotated copies stay out."""
from __future__ import annotations

import importlib.machinery
import importlib.util
import shutil
import sqlite3
from pathlib import Path

import pytest

GUARD = Path(__file__).resolve().parents[1] / "scripts/ops/factory-guard/aicom-factory-guard"


@pytest.fixture
def guard(tmp_path, monkeypatch):
    if not shutil.which("rsync"):
        pytest.skip("rsync is not installed")
    monkeypatch.setenv("FACTORY_TREE", str(tmp_path / "live"))
    monkeypatch.setenv("FACTORY_KEEP", str(tmp_path / "keep"))
    loader = importlib.machinery.SourceFileLoader("aicom_factory_guard", str(GUARD))
    module = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    for name in module.REQUIRED:
        path = module.TREE / name
        if "." in path.name:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(name)
        else:
            path.mkdir(parents=True, exist_ok=True)
    (module.TREE / "data/secrets/token").write_text("x")
    monkeypatch.setattr(module, "containers", lambda: [])
    return module


def test_snapshot_copies_the_database_and_leaves_its_rotated_copies_out(guard):
    state = guard.TREE / "data/state"
    with sqlite3.connect(state / "pipeline.db") as db:
        db.execute("create table tasks (id text)")
        db.execute("insert into tasks values ('t1')")
    (state / "pipeline.db.bak.1798827329").write_bytes(b"old copy")
    (state / "queue.json").write_text("{}")

    assert guard.snapshot() == 0

    kept = guard.KEEP_TREE / "data/state"
    assert sorted(p.name for p in kept.iterdir()) == ["pipeline.db", "queue.json"]
    assert sqlite3.connect(kept / "pipeline.db").execute("select id from tasks").fetchall() == [("t1",)]
