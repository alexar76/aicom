"""Offline deployment checks for ATLAS."""

import importlib.util
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))
try:
    spec = importlib.util.spec_from_file_location("atlas_handoff", Path(__file__).with_name("atlas_handoff.py"))
    h = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(h)
finally:
    sys.path.pop(0)

SITE = (Path(__file__).resolve().parents[2] / "deploy/nginx/atlas.modelmarket.dev.conf").read_bytes()


@pytest.fixture(autouse=True)
def selector(tmp_path, monkeypatch):
    monkeypatch.setattr(h.Traffic, "flag", tmp_path / "bridge")


def test_only_my_selector_can_be_removed(tmp_path):
    site = tmp_path / "nginx"
    site.write_bytes(SITE)
    route = h.Traffic(site, SITE)
    route.switch(9330, 19330)
    assert route.current() == 19330 and site.read_bytes() == SITE
    with pytest.raises(RuntimeError):
        h.Traffic(site, SITE)
    route.switch(19330, 9330)
    assert not route.flag.exists() and site.read_bytes() == SITE
    route.flag.write_bytes(b"foreign")
    with pytest.raises(RuntimeError):
        route.switch(19330, 9330)
    assert route.flag.read_bytes() == b"foreign"


def test_reject_incomplete_configuration(tmp_path):
    site = tmp_path / "nginx"
    for bad in (b"", SITE + SITE, SITE.replace(b"127.0.0.1", b"0.0.0.0"),
                SITE.replace(b"$atlas_backend;", b"atlas_app;", 1)):
        site.write_bytes(bad)
        with pytest.raises(RuntimeError):
            h.Traffic(site, bad)


def test_no_route_on_health_alone_or_missing_inventory(monkeypatch):
    state = {"ok": True, "service": "atlas", "status": "ok", "stale": False, "poll_count": 1, "stations": 2}
    snap = {"status": "ok", "stale": False, "layers": {"gnss": {}, "drought": {}},
            "stations": [dict(id=key, has_reading=True, online=True, hotspot_count=4, inventory_total=4)
                         for key in ("gnss-ga-01", "usdm-01")]}
    marker = "a" * 24
    monkeypatch.setattr(h, "get", lambda port, path: (state if path == "/ready" else snap, marker))
    expected = h.inventory(snap)
    assert h.warmed(19330, expected) == marker
    state["stale"] = True
    assert not h.warmed(19330, expected)
    state["stale"] = False
    snap["stations"][0]["inventory_total"] = 22
    assert not h.warmed(19330, expected)
    snap["stations"].pop()
    with pytest.raises(RuntimeError, match="inventory changed"):
        h.warmed(19330, expected)


@pytest.mark.parametrize("restart", [False, True])
@pytest.mark.parametrize("fail", [None, 9330, 19330])
def test_transfer_failure_keeps_last_healthy_listener(tmp_path, monkeypatch, fail, restart):
    monkeypatch.setattr(h.Traffic, "verify_mount", lambda: None)
    site = tmp_path / "nginx"
    site.write_bytes(SITE)
    active = {"old"}
    turns = []

    def step(source, target, directory, traffic, src, dst, stations, legacy=False):
        assert active == {source} and traffic.current() == src
        turns.append((src, dst, legacy))
        active.add(target)
        traffic.switch(src, dst)
        if fail == src:
            raise RuntimeError("routing probe failed")
        active.remove(source)
        return src

    monkeypatch.setattr(h, "transfer", step)
    monkeypatch.setattr(h, "inspect", lambda *args: {"Status": "exited" if restart else "created"})
    monkeypatch.setattr(h, "stop", active.remove)
    monkeypatch.setattr(h, "running", active.__contains__)
    monkeypatch.setattr(h, "available", lambda port, stations: len(active) == 1)
    final = "old" if restart else "new"
    args = ("old", "bridge", final, tmp_path, site, SITE, 1162)
    if fail:
        with pytest.raises(RuntimeError, match="routing probe failed"):
            h.promote(*args, legacy=True, restart=restart)
        assert active == ({"old"} if fail == 9330 else {"bridge"})
        assert site.read_bytes() == SITE and h.Traffic.flag.exists() == (fail == 19330)
    else:
        assert h.promote(*args, legacy=True, restart=restart) == [9330, 19330]
        assert turns == [(9330, 19330, True), (19330, 9330, False)]
        assert active == {final} and site.read_bytes() == SITE


def test_stopped_proxy_fails_before_start(monkeypatch):
    monkeypatch.setattr(h, "run", lambda *args: "0")
    with pytest.raises(RuntimeError, match="nginx-pq"):
        h.Traffic.verify_mount()
