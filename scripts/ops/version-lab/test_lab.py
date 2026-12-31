"""A broken line is not an answer about a package: such observations run again, the rest never do."""

from __future__ import annotations

import collections
import importlib.util
import json
import lzma
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ARTIFACTS = HERE.parents[2] / "artifacts"
OK = {"status": "ok", "tools": []}
BROKEN = {"status": "install-failed", "detail": "install timed out"}


@pytest.fixture
def lab(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("version_lab", HERE / "lab.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "RESULTS", tmp_path / "results.jsonl")
    monkeypatch.setattr(mod, "RETRIES", tmp_path / "retries.jsonl")
    monkeypatch.setattr(mod, "SLOTS", 4)
    monkeypatch.setattr(mod, "check", lambda: 0)
    monkeypatch.setattr(mod.time, "sleep", lambda s: None)
    (tmp_path / "pairs.jsonl").write_text("".join(
        json.dumps({"registry": "npm", "name": n, "old": "1", "new": "2"}) + "\n" for n in ("steady", "shaky", "slow")))
    return mod


def lines(path):
    return [json.loads(x) for x in path.read_text().splitlines()] if path.exists() else []


@pytest.mark.parametrize("doc,again", [
    (BROKEN, True),
    ({"status": "install-failed", "detail": "npm error code EIDLETIMEOUT\nnpm error Idle timeout reached for host"}, True),
    ({"status": "install-failed", "detail": "pip._vendor.urllib3.exceptions.ReadTimeoutError: Read timed out."}, True),
    ({"status": "not-found", "detail": "TimeoutError: The read operation timed out"}, True),
    ({"status": "timeout", "detail": "preparing runtime"}, True),
    ({"status": "not-found", "detail": "HTTPError: HTTP Error 404: Not Found"}, False),
    ({"status": "install-failed", "detail": "npm error code E404"}, False),
    ({"status": "install-failed", "detail": "npm error code ERESOLVE"}, False),
    ({"status": "exited", "detail": "connect ECONNREFUSED 127.0.0.1:5432"}, False),
    (OK, False),
])
def test_what_is_run_again(lab, doc, again):
    assert bool(lab.trouble(doc)) is again


def test_a_broken_install_gets_its_answer_later_and_a_hopeless_one_ends(lab, tmp_path, monkeypatch):
    calls = collections.Counter()

    def observe(registry, name, version):
        calls[name] += 1
        return BROKEN if name == "slow" or (name == "shaky" and calls[name] <= 3) else OK

    monkeypatch.setattr(lab, "observe", observe)
    assert lab.run(str(tmp_path / "pairs.jsonl")) == 0
    got = lines(lab.RESULTS)
    assert len(got) == 9 and len({lab.key(r) for r in got}) == 9
    assert all(r["report"]["status"] == "ok" for r in got if r["name"] != "slow")
    assert [r["tries"] for r in got if r["name"] == "slow"] == [3, 3, 3]
    assert calls == {"steady": 3, "shaky": 6, "slow": 9}
    assert len(lines(lab.RETRIES)) == 9 and all(r["why"] for r in lines(lab.RETRIES))      # nothing seen is thrown away
    lab.run(str(tmp_path / "pairs.jsonl"))
    assert sum(calls.values()) == 18                                                       # finished is finished


def test_results_of_the_first_kit_are_picked_up_once(lab, tmp_path, monkeypatch):
    old = [{"registry": "npm", "name": n, "version": v, "take": t, "at": f"{n}{v}{t}", "seconds": 1, "report": BROKEN if n == "shaky" else OK}
           for n in ("steady", "shaky", "slow") for v, t in (("1", 1), ("1", 2), ("2", 1))]
    lab.RESULTS.write_text("".join(json.dumps(r) + "\n" for r in old) + '{"registry": "npm", "na')      # and a cut last line
    seen = []
    monkeypatch.setattr(lab, "observe", lambda r, n, v: seen.append(n) or OK)
    lab.run(str(tmp_path / "pairs.jsonl"))
    assert seen == ["shaky"] * 3 and len(lines(lab.RETRIES)) == 3
    assert len(lines(lab.RESULTS)) == 9 and all(r["report"]["status"] == "ok" for r in lines(lab.RESULTS))


def test_a_stop_while_old_results_are_moved_counts_nothing_twice(lab):
    row = {"registry": "npm", "name": "shaky", "version": "1", "take": 1, "at": "x", "seconds": 1, "report": BROKEN}
    lab.RESULTS.write_text(json.dumps(row) + "\n")
    lab.RETRIES.write_text(json.dumps({**row, "why": "install timed out"}) + "\n")
    done, failed = lab.resume()
    assert not done and failed == {lab.key(row): 1} and lab.RESULTS.read_text() == ""


@pytest.mark.parametrize("folder,broken", [("version-lab-2026-12-27", 0), ("version-lab-laptop-2026-12-28", 281)])
def test_on_both_recorded_runs(lab, folder, broken):
    with lzma.open(ARTIFACTS / folder / "results.jsonl.xz", "rt") as f:
        reports = [json.loads(x)["report"] for x in f]
    assert len(reports) == 900 and sum(bool(lab.trouble(r)) for r in reports) == broken
