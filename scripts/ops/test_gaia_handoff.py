"""Offline checks for the GAIA release driver."""

import importlib.util
from pathlib import Path

import pytest

spec = importlib.util.spec_from_file_location("handoff", Path(__file__).with_name("gaia_handoff.py"))
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)

SITE = (b"# 127.0.0.1:9320\nupstream gaia_backend  { server 127.0.0.1:9320; keepalive 4; }\n"
        b"upstream gaia_frontend { server 127.0.0.1:5185; }\n")


def test_port_roundtrip():
    temporary = h.route(SITE, 9320, 19320)
    assert temporary == SITE.replace(b"server 127.0.0.1:9320;", b"server 127.0.0.1:19320;")
    assert h.route(temporary, 19320, 9320) == SITE
    for bad in (b"", SITE + SITE, temporary, SITE.replace(b"127.0.0.1", b"0.0.0.0")):
        with pytest.raises(RuntimeError):
            h.route(bad, 9320, 19320)


def test_failed_config_test_restores_site(tmp_path, monkeypatch):
    site = tmp_path / "nginx.conf"
    site.write_bytes(SITE)
    events = []

    def fail_once(*cmd):
        events.append(cmd)
        if len(events) == 1:
            raise RuntimeError("nginx -t failed")

    monkeypatch.setattr(h, "run", fail_once)
    with pytest.raises(RuntimeError, match="nginx -t failed"):
        h.reload_site(site, SITE, h.route(SITE, 9320, 19320))
    assert site.read_bytes() == SITE
    assert events == [("nginx", "-t"), ("nginx", "-t"), ("systemctl", "reload", "nginx")]


def test_drift_prevents_write(tmp_path):
    site = tmp_path / "nginx.conf"
    site.write_bytes(SITE + b"# edit")
    with pytest.raises(RuntimeError, match="changed"):
        h.install(site, SITE, h.route(SITE, 9320, 19320))
    assert site.read_bytes() == SITE + b"# edit"


def test_no_start_without_owner(tmp_path, monkeypatch):
    site = tmp_path / "nginx.conf"
    site.write_bytes(SITE)
    monkeypatch.setattr(h, "inspect", lambda *a: {"Running": True, "Status": "created"})
    monkeypatch.setattr(h, "health", lambda port: {"status": "ok", "devices": 1155})
    monkeypatch.setattr(h, "run", lambda *a, **kw: pytest.fail("unexpected start"))
    with pytest.raises(RuntimeError, match="does not own"):
        h.transfer("old", "new", tmp_path, site, SITE, 9320, 19320, 1155)


@pytest.mark.parametrize("fail_at", [None, 1, 2])
def test_two_transfers_and_rollback_preserve_a_single_owner(tmp_path, monkeypatch, fail_at):
    site = tmp_path / "nginx.conf"
    site.write_bytes(SITE)
    active = {"old"}
    turns = []

    def step(old, new, directory, path, original, src, dst, devices, **kw):
        assert active == {old}
        assert path.read_bytes() == original
        turns.append((src, dst))
        path.write_bytes(h.route(original, src, dst))
        active.remove(old)
        active.add(new)
        if len(turns) == fail_at:
            raise RuntimeError("health check failed")
        return {"old_exit": 0}

    def command(*cmd, **kw):
        if cmd[:2] == ("docker", "stop"):
            active.remove(cmd[-1])
        elif cmd[:2] == ("docker", "start"):
            assert not active
            active.add(cmd[-1])

    monkeypatch.setattr(h, "inspect", lambda *a: {"Status": "created"})
    monkeypatch.setattr(h, "transfer", step)
    monkeypatch.setattr(h, "available", lambda *a: True)
    monkeypatch.setattr(h, "running", active.__contains__)
    monkeypatch.setattr(h, "run", command)
    args = ("old", "bridge", "new", tmp_path, site, SITE, 1155)
    if fail_at:
        with pytest.raises(RuntimeError, match="health check failed"):
            h.promote(*args)
        assert active == ({"old"} if fail_at == 1 else {"bridge"})
        assert site.read_bytes() == (SITE if fail_at == 1 else h.route(SITE, 9320, 19320))
    else:
        assert len(h.promote(*args)) == 2
        assert active == {"new"} and site.read_bytes() == SITE
        assert turns == [(9320, 19320), (19320, 9320)]


def test_only_new_worker_marker_proves_routing(monkeypatch):
    marker = "a" * 24
    for headers in ("HTTP/2 200", "x-gaia-standby: other", "X-Gaia-Standby: " + marker + "b"):
        monkeypatch.setattr(h, "run", lambda *args, reply=headers: reply)
        assert not h.routed(marker)
    monkeypatch.setattr(h, "run", lambda *args: "HTTP/2 200\r\nX-Gaia-Standby: " + marker)
    assert h.routed(marker)


def test_standby_is_not_the_volume_owner(monkeypatch):
    baseline = {"status": "ok", "devices": 1155}
    for marker in ("a" * 24, None):
        monkeypatch.setattr(h, "probe", lambda port, value=marker: (baseline, value))
        assert h.serving(9320, baseline) == (marker is None)
        assert h.available(9320, 1155) == (marker is None)


def test_a_release_may_change_only_the_version():
    """1 January 2027: GAIA 0.6.1 -> 0.6.2 was refused although the standby was fine."""
    old = {"status": "ok", "service": "gaia", "version": "0.6.1", "devices": 1239, "sim_control": False}
    assert h.same_fleet({**old, "version": "0.6.2"}, old)
    assert h.same_fleet(dict(old), old)
    for other in ({"devices": 1238}, {"status": "starting"}, {"sim_control": True}, {"extra": 1}):
        assert not h.same_fleet({**old, "version": "0.6.2", **other}, old)
    assert not h.same_fleet({k: v for k, v in old.items() if k != "devices"}, old)
    assert not h.same_fleet(None, old)


@pytest.mark.parametrize("route_ok", [False, True])
def test_stop_requires_tls_marker_and_activation_requires_its_removal(tmp_path, monkeypatch, route_ok):
    site = tmp_path / "nginx.conf"
    site.write_bytes(SITE)
    events = []
    baseline = {"status": "ok", "devices": 1155}
    marker = "a" * 24

    def inspect(ident, *args):
        if ident == "new" and not events:
            return {"Status": "created"}
        if ident == "old" and "stop" in events:
            return {"Status": "exited", "ExitCode": 0, "OOMKilled": False}
        return {"Running": True}

    def command(*cmd, **kwargs):
        assert cmd in (("docker", "start", "new"), ("docker", "stop", "-t", "75", "old"))
        if cmd[1] == "stop":
            assert route_ok and events[-1] == "tls"
        events.append(cmd[1])

    def routed(value):
        assert value == marker and site.read_bytes() == h.route(SITE, 9320, 19320)
        events.append("tls")
        return route_ok

    def probe(port):
        if port == 9320:
            return baseline, None
        if "stop" in events:
            if "pending" in events:
                events.append("owner")
                return baseline, None
            events.append("pending")
        return baseline, marker

    def wait(check, seconds, message):
        h.require(check() or check(), message)

    monkeypatch.setattr(h, "inspect", inspect)
    monkeypatch.setattr(h, "probe", probe)
    monkeypatch.setattr(h, "routed", routed)
    monkeypatch.setattr(h, "wait", wait)
    monkeypatch.setattr(h, "locked", lambda path: True)
    monkeypatch.setattr(h, "run", command)
    monkeypatch.setattr(h, "reload_site", lambda path, before, after: path.write_bytes(after))
    args = ("old", "new", tmp_path, site, SITE, 9320, 19320, 1155)
    if route_ok:
        assert h.transfer(*args)["standby_health"] == 200
        assert events == ["start", "tls", "stop", "pending", "owner"]
    else:
        with pytest.raises(RuntimeError, match="workers"):
            h.transfer(*args)
        assert "stop" not in events and site.read_bytes() == SITE


def test_incumbent_restart_requires_audited_id_count_and_time(tmp_path, monkeypatch):
    ident = "a" * 64
    info = {
        "Id": ident, "RestartCount": 1, "State": {"StartedAt": "verified"},
        "HostConfig": {"PortBindings": {
            "9320/tcp": [{"HostIp": "127.0.0.1", "HostPort": "9320"}]}},
        "Mounts": [{"Source": str(tmp_path), "Destination": "/data", "RW": True}],
        "Config": {"Env": ["ORACLE_DATA_DIR=/data"], "Cmd": ["python", "-m", "gaia.main"]},
    }
    monkeypatch.setattr(h, "run", lambda *args: h.json.dumps([info]))
    for pin in (None, ("b" * 64, 1, "verified"), (ident, 2, "verified"), (ident, 1, "other")):
        with pytest.raises(RuntimeError, match="restarted"):
            h.inspect(ident, tmp_path, 9320, pin)
    assert h.inspect(ident, tmp_path, 9320, (ident, 1, "verified")) == info["State"]
