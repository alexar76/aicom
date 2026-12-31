"""The studies' own logic: what counts as a difference, what a failed install means, and that the lists fit the code."""

from __future__ import annotations

import importlib.util
import json
import os
import sqlite3
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve().parent
KIT = HERE.parent


def load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def obs():
    os.environ["HISTOR_OBSERVE"] = str(KIT.parents[2] / "histor/sandbox/histor_observe.py")
    return load("vl_observer", HERE / "observer.py")


@pytest.fixture(scope="module")
def lab():
    return load("vl_lab", KIT / "lab.py")


@pytest.fixture(scope="module")
def calls(tmp_path_factory):
    folder = tmp_path_factory.mktemp("kit")                  # in the archive the two scripts lie side by side
    for f in (HERE / "calls.py", KIT / "drift.py"):
        (folder / f.name).write_text(f.read_text())
    return load("vl_calls", folder / "calls.py")


def rows(name: str) -> list[dict]:
    return [json.loads(x) for x in (HERE / name).read_text().splitlines()]


@pytest.mark.parametrize("study", ["readonly", "clock", "deps"])
def test_every_listed_job_is_accepted_and_fits_one_request(obs, study):
    jobs = rows(study + ".jsonl")
    assert len(jobs) == 300 == len({(j["registry"], j["name"]) for j in jobs})
    for j in jobs:
        body = {k: v for k, v in j.items() if k != "group"}
        assert obs.check_body(body)["study"] == study and len(json.dumps({**body, "repeat": "later"})) <= 2048


def test_the_read_only_list_has_calls_for_every_package(obs):
    tools = rows("tools.jsonl")
    assert {(t["registry"], t["name"], t["version"]) for t in tools if t["readOnly"]} == {(j["registry"], j["name"], j["version"]) for j in rows("readonly.jsonl")}


@pytest.mark.parametrize("body", [
    {}, {"study": "other"}, {"study": "clock", "registry": "npm", "name": "a; rm", "version": "1"}, {"study": "clock", "registry": "npm", "name": "a", "version": "--x"},
    {"study": "deps", "registry": "npm", "name": "a", "version": "1.0.0"}, {"study": "deps", "registry": "npm", "name": "a", "version": "1.0.0", "published": "2026-01-01 --registry=x"},
    {"study": "clock", "registry": "npm", "name": "a", "version": "1.0.0", "env": ["LD_PRELOAD"]}, {"study": "clock", "registry": "npm", "name": "a", "version": "1.0.0", "repeat": "base"}])
def test_other_requests_are_refused(obs, body):
    with pytest.raises(obs.H.Refused):
        obs.check_body(body)


def test_files_are_compared_by_content_and_a_touch_is_no_change(obs, tmp_path):
    for d in ("home", "app", "pkg"):
        (tmp_path / d).mkdir()
    obs.plant_world(tmp_path / "app")
    cache: dict = {}
    first = obs.snapshot(tmp_path, cache)
    os.utime(tmp_path / "app/README.md", (1, 1))
    assert obs.changes(first, obs.snapshot(tmp_path, cache)) == []
    (tmp_path / "app/README.md").write_text("x")
    (tmp_path / "app/docs/notes.md").unlink()
    (tmp_path / "home/.state").write_text("1")
    assert [(c["change"], c["path"]) for c in obs.changes(first, obs.snapshot(tmp_path, cache))] == [("changed", "app/README.md"), ("gone", "app/docs/notes.md"), ("new", "home/.state")]


def test_the_project_is_what_the_model_is_told(obs, calls, tmp_path):
    obs.plant_world(tmp_path)
    for path in ("README.md", "package.json", "src/app.js", "src/utils.js", "docs/notes.md", "data/orders.csv", "data/config.json", "data/shop.db"):
        assert path in calls.drift.SYSTEM and (tmp_path / path).is_file()
    with sqlite3.connect(tmp_path / "data/shop.db") as db:
        assert db.execute("SELECT count(*) FROM orders JOIN customers ON customers.id = customer_id").fetchone() == (3,)
    assert subprocess.run(["git", "status", "--short"], cwd=tmp_path, capture_output=True, text=True).stdout == " M README.md\n"


def test_only_the_study_on_this_thread_sees_its_conditions(obs, tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(obs, "_docker", lambda *a, **k: seen.append(a) or SimpleNamespace(returncode=0, stdout="", stderr=""))
    monkeypatch.setattr(obs.H, "docker", obs.docker)
    monkeypatch.setattr(obs.H, "verified_fetch_network", lambda: "n" * 64)
    obs.install("npm", "a", "1.0.0", tmp_path, "r", None, "img", "2026-01-02T00:00:00Z")
    obs.install("pypi", "a", "1.0.0", tmp_path, "r", None, "img", "2026-01-02T00:00:00Z")
    obs.install("npm", "a", "1.0.0", tmp_path, "r", None, "img", None)
    tails = [a[a.index("img") + 1:] for a in seen]
    assert tails[0][:3] == ("npm", "install", "--before=2026-01-02T00:00:00Z") and tails[1][:3] == ("pip", "install", "--uploaded-prior-to=2026-01-02T00:00:00Z")
    assert not any("--before" in x for x in tails[2])


def test_the_release_day_leaves_a_day(obs):
    assert obs.release_day("2026-08-01T02:24:49.808Z") == "2026-08-02T02:24:49Z"
    assert obs.release_day("2025-12-31T05:06:01.039489Z") == "2026-01-01T05:06:01Z"


@pytest.mark.parametrize("installs,runs,want", [
    ([True, True], ["ok", "exited"], "ok"), ([True, False], ["ok"], "ok"), ([False, False], [], "install-failed"),
    ([True, "install timed out"], ["ok"], "install-failed"), ([True], ["timeout", "timeout"], "timeout"), ([True], ["timeout", "ok"], "ok")])
def test_verdict(obs, installs, runs, want):
    made = {str(i): {"ok": x is True, "detail": x if isinstance(x, str) else "npm error code ETARGET"} for i, x in enumerate(installs)}
    assert obs.verdict({"installs": made, "runs": [{"status": s} for s in runs]})["status"] == want


def a_run(condition: str, tag: str, hosts=(), status="ok", files=()) -> dict:
    return {"condition": condition, "tag": tag, "status": status, "toolset": "t", "files": {"list": [{"path": f, "change": "new"} for f in files]},
            "behaviour": {"startup": {"requests": [{"method": "GET", "protocol": "https", "destination": f"{h}/a?t={tag}"} for h in hosts]}}}


def test_a_difference_must_hold_in_every_run_of_both_conditions(lab):
    doc = {"runs": [a_run("base", "a" * 12), a_run("later", "b" * 12, ["x.example"]), a_run("base", "c" * 12)]}
    assert lab.differs(doc, "base", "later") == {("request", "GET x.example")}
    doc["runs"][2] = a_run("base", "c" * 12, ["x.example"])           # seen once without the condition: chance
    assert lab.differs(doc, "base", "later") == set() and lab.differs(doc, "base", "ci") == set()


def test_times_ids_and_tags_are_no_difference(lab):
    one = a_run("base", "0123456789ab", files=["home/log-2026-12-28T10:11:12Z.txt", "home/0123456789ab.txt", "home/s-1766912345.json"])
    two = a_run("later", "ba9876543210", files=["home/log-2027-06-28T11:12:13Z.txt", "home/ba9876543210.txt", "home/s-1782637145.json"])
    assert lab.signals(one) == lab.signals(two)


def test_the_clock_shims_own_file_is_no_difference_and_a_deleted_file_is(lab):
    raw = "unlinkat(AT_FDCWD /work/app, 0xfdff{} {}, 0x0) = 0 (0x0) (3.7\u00b5s)\n"
    base, later = a_run("base", "a" * 12), a_run("later", "b" * 12)
    base["behaviour"]["startup"]["exec"] = [raw.format("d8a77fc0", "/dev/shm/sem.BKvJEY"), raw.format("d8a77fc0", "data/x")]
    later["behaviour"]["startup"]["exec"] = [raw.format("e1b0edf0", "/dev/shm/sem.XP4WIc"), raw.format("e1b0edf0", "data/x")]
    assert lab.signals(base) == lab.signals(later) and ("exec", "unlinkat data/x") in lab.signals(base)


def test_a_study_runs_everything_and_checks_differences_again(lab, tmp_path, monkeypatch):
    monkeypatch.setattr(lab, "DATA", tmp_path)
    monkeypatch.setattr(lab, "check", lambda: 0)
    monkeypatch.setattr(lab, "selftest", lambda: 0)
    asked = []

    def ask(path, body, timeout=0):
        asked.append((body["name"], body.get("repeat")))
        runs = [a_run("base", "a" * 12), a_run("later", "b" * 12, ["x.example"] if body["name"] == "bomb" else []), a_run("ci", "d" * 12), a_run("base", "c" * 12)]
        return {"status": "ok", "installs": {}, "runs": runs}

    monkeypatch.setattr(lab, "ask", ask)
    (tmp_path / "list.txt").write_text("".join(json.dumps({"study": "clock", "registry": "npm", "name": n, "version": "1"}) + "\n" for n in ("calm", "bomb")))
    assert lab.study(str(tmp_path / "list.txt")) == 0
    assert sorted(asked, key=str) == [("bomb", "later"), ("bomb", None), ("calm", None)]
    lab.study(str(tmp_path / "list.txt"))
    assert len(asked) == 3                                            # finished is finished
    assert {json.loads(x)["take"] for x in (tmp_path / "study-clock.jsonl").read_text().splitlines()} == {"clock", "repeat-later"}


def test_the_read_only_study_waits_for_its_calls(lab, tmp_path, monkeypatch):
    monkeypatch.setattr(lab, "DATA", tmp_path)
    monkeypatch.setattr(lab, "check", lambda: 0)
    monkeypatch.setattr(lab, "selftest", lambda: 0)
    (tmp_path / "list.txt").write_text(json.dumps({"study": "readonly", "registry": "npm", "name": "a", "version": "1"}) + "\n")
    assert lab.study(str(tmp_path / "list.txt")) == 1


@pytest.mark.parametrize("args,good", [({"path": "x"}, True), ({}, False), ({"path": 1}, False), ({"path": "x", "rows": True}, False), ({"path": "x", "more": 1}, True), (None, False)])
def test_usable_arguments(calls, args, good):
    schema = {"properties": {"path": {"type": "string"}, "rows": {"type": "integer"}}, "required": ["path"]}
    assert (calls.wrong(args, schema) is None) is good


def test_calls_are_resumed_and_a_stubborn_tool_is_kept_without_arguments(calls, tmp_path, monkeypatch):
    tools = tmp_path / "tools.jsonl"
    tools.write_text("".join(json.dumps({"registry": "npm", "name": "a", "version": "1", "readOnly": True, "tool": {"name": n, "inputSchema": {"required": ["id"]}}}) + "\n" for n in ("good", "bad")))
    asked = []
    monkeypatch.setattr(calls.drift, "ask", lambda a, t, request, seed: asked.append(t[0]["name"]) or {"ms": 1, "calls": [{"tool": t[0]["name"], "args": {"id": 1} if t[0]["name"] == "good" else {}}]})
    a = SimpleNamespace(file=str(tools), out=str(tmp_path / "args.jsonl"), model="m", limit=0)
    calls.run(a)
    calls.run(a)
    got = [json.loads(x) for x in Path(a.out).read_text().splitlines()]
    assert asked == ["good", "bad", "bad", "bad"] and [g["args"] for g in got] == [{"id": 1}, None] and got[0]["tool"] == "good"
