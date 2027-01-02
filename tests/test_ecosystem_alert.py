"""The alerter's only job is to be believed, so its silence has to be as trustworthy as
its noise.

Every case here is a way an alerter earns a mute: paging on a single blip during a deploy,
repeating the same failure every ten minutes, never saying anything again after a recovery
it failed to notice, or going quiet because it died. A muted alerter is worse than none —
it looks alive.

The state machine is pure, so all of this runs without a network.
"""
from __future__ import annotations

import json
import re
import socket
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Event

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import ecosystem_alert as alert  # noqa: E402


def C(name: str, ok: bool, detail: str = "", critical: bool = True) -> alert.Check:
    return alert.Check(name, ok, detail, critical)


def fresh_state() -> dict:
    return {"checks": {}, "last_heartbeat": "", "last_alert": ""}


NOW = 1_787_000_000.0  # a fixed clock: a test that depends on the wall clock is a flake


@pytest.fixture(autouse=True)
def _neutral_environment(monkeypatch):
    """The mechanics tests run with every domain in scope and English wording; the tests
    for scope and for the Russian page set their own. E-mail stays off unless a test wires
    it, and no POST ever leaves the machine."""
    monkeypatch.setenv("AICOM_ALERT_SCOPE", "*")
    monkeypatch.setenv("AICOM_ALERT_LANG", "en")
    for var in ("AICOM_ALERT_EMAIL_TO", "AICOM_ALERT_SMTP_HOST", "AICOM_ALERT_SMTP_USER",
                "AICOM_ALERT_SMTP_PASSWORD", "AICOM_ALERT_SMTP_PORT", "AICOM_ALERT_EMAIL_FROM"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setattr(alert, "_post", lambda *a, **k: (0, None, "offline in tests"))
    # Nor does anything else. collect() runs every probe a test leaves unstubbed, and the
    # TLS-expiry list defaults to the whole public estate, so one collect() opened some twenty
    # TLS connections to production and this file took over a minute (2026-10-21).
    real_getaddrinfo = socket.getaddrinfo

    def _loopback_only(host, *args, **kwargs):
        if host in ("127.0.0.1", "::1", "localhost"):
            return real_getaddrinfo(host, *args, **kwargs)
        raise socket.gaierror(socket.EAI_NONAME, f"no network in tests: {host}")

    monkeypatch.setattr(socket, "getaddrinfo", _loopback_only)


# ── flap protection ──────────────────────────────────────────────────────────────────────

def test_single_failure_does_not_page():
    """A deploy restarts the hub. One bad poll is not an incident."""
    state = fresh_state()
    state["last_heartbeat"] = alert._iso(NOW - 3600)  # the digest is not what is under test
    broke, fixed, hb = alert.decide([C("hub_manifest", False, "timeout")], state,
                                    flap=2, heartbeat_hours=24, now=NOW)
    assert broke == [] and fixed == [] and hb is False
    assert state["checks"]["hub_manifest"]["failures"] == 1
    assert state["checks"]["hub_manifest"]["alerted"] is False


def test_second_consecutive_failure_pages():
    state = fresh_state()
    alert.decide([C("hub_manifest", False, "timeout")], state,
                 flap=2, heartbeat_hours=24, now=NOW)
    broke, _, _ = alert.decide([C("hub_manifest", False, "timeout")], state,
                               flap=2, heartbeat_hours=24, now=NOW + 600)
    assert broke == ["hub_manifest"]
    assert state["checks"]["hub_manifest"]["alerted"] is True


def test_a_recovery_resets_the_failure_run():
    """Alternating fail/ok must never accumulate its way to a page."""
    state = fresh_state()
    for i in range(6):
        checks = [C("signer_ready", i % 2 == 1, "flapping")]
        broke, _, _ = alert.decide(checks, state, flap=2, heartbeat_hours=24,
                                   now=NOW + i * 600)
        assert broke == []


def test_failure_is_announced_once_not_every_poll():
    state = fresh_state()
    sent = 0
    for i in range(10):
        broke, _, _ = alert.decide([C("signer_not_halted", False, "HALTED: ledger")],
                                   state, flap=2, heartbeat_hours=24, now=NOW + i * 600)
        sent += len(broke)
    assert sent == 1


# ── recovery ─────────────────────────────────────────────────────────────────────────────

def test_recovery_is_reported_immediately():
    state = fresh_state()
    for i in range(2):
        alert.decide([C("hub_manifest", False, "500")], state, flap=2,
                     heartbeat_hours=24, now=NOW + i * 600)
    broke, fixed, _ = alert.decide([C("hub_manifest", True, "200")], state, flap=2,
                                   heartbeat_hours=24, now=NOW + 1200)
    assert broke == [] and fixed == ["hub_manifest"]
    assert state["checks"]["hub_manifest"]["alerted"] is False


def test_recovery_is_reported_only_once():
    state = fresh_state()
    for i in range(2):
        alert.decide([C("hub_manifest", False)], state, flap=2, heartbeat_hours=24,
                     now=NOW + i * 600)
    alert.decide([C("hub_manifest", True)], state, flap=2, heartbeat_hours=24, now=NOW + 1200)
    _, fixed, _ = alert.decide([C("hub_manifest", True)], state, flap=2,
                               heartbeat_hours=24, now=NOW + 1800)
    assert fixed == []


def test_recovery_is_not_claimed_for_something_never_announced():
    """It failed once, below the flap threshold, then came back. Nobody was told it broke,
    so nobody may be told it recovered."""
    state = fresh_state()
    alert.decide([C("hub_manifest", False)], state, flap=2, heartbeat_hours=24, now=NOW)
    _, fixed, _ = alert.decide([C("hub_manifest", True)], state, flap=2,
                               heartbeat_hours=24, now=NOW + 600)
    assert fixed == []


# ── severity ─────────────────────────────────────────────────────────────────────────────

def test_non_critical_failures_never_page():
    state = fresh_state()
    for i in range(5):
        broke, _, _ = alert.decide([C("hub_stats_live", False, "502", critical=False)],
                                   state, flap=2, heartbeat_hours=24, now=NOW + i * 600)
        assert broke == []


def test_non_critical_failure_still_suppresses_nothing_else():
    """A warning must not block the heartbeat: the digest is how a warning gets seen."""
    state = fresh_state()
    checks = [C("hub_manifest", True), C("hub_stats_live", False, "502", critical=False)]
    _, _, hb = alert.decide(checks, state, flap=2, heartbeat_hours=24, now=NOW)
    assert hb is True


# ── heartbeat: silence must mean healthy, never dead ─────────────────────────────────────

def test_first_quiet_run_sends_a_heartbeat():
    state = fresh_state()
    _, _, hb = alert.decide([C("hub_manifest", True)], state, flap=2,
                            heartbeat_hours=24, now=NOW)
    assert hb is True
    assert state["last_heartbeat"]


def test_heartbeat_waits_out_its_interval():
    state = fresh_state()
    alert.decide([C("hub_manifest", True)], state, flap=2, heartbeat_hours=24, now=NOW)
    _, _, hb = alert.decide([C("hub_manifest", True)], state, flap=2,
                            heartbeat_hours=24, now=NOW + 3600)
    assert hb is False
    _, _, hb = alert.decide([C("hub_manifest", True)], state, flap=2,
                            heartbeat_hours=24, now=NOW + 24 * 3600 + 60)
    assert hb is True


def test_the_digest_keeps_coming_while_something_critical_is_down():
    """It used to be withheld during an outage, so an incident that stayed open made the
    alerter go quiet for its whole length — eight days, once, in which silence meant
    "still broken" and "dead" alike. The digest now comes on its clock regardless; what it
    must never do is call an outage green."""
    state = fresh_state()
    sent = []
    for i in range(4):
        checks = [C("hub_manifest", False, "down")]
        broke, fixed, hb = alert.decide(checks, state, flap=2, heartbeat_hours=0,
                                        now=NOW + i * 600)
        if hb:
            sent.append(alert.format_message(checks, broke, fixed, hb, host="h",
                                             hub="https://x", when="t", state=state,
                                             now=NOW + i * 600))
    assert sent, "no digest during an outage"
    for text in sent:
        assert "all good" not in text
        assert "is not serving its catalogue" in text and "open for" in text


def test_a_run_that_pages_does_not_also_send_the_digest():
    state = fresh_state()
    alert.decide([C("hub_manifest", False)], state, flap=2, heartbeat_hours=0, now=NOW)
    broke, _, hb = alert.decide([C("hub_manifest", False)], state, flap=2,
                                heartbeat_hours=0, now=NOW + 600)
    assert broke == ["hub_manifest"] and hb is False


# ── bookkeeping ──────────────────────────────────────────────────────────────────────────

def test_checks_that_disappear_are_forgotten():
    """A full run retires a check that has disappeared from the complete set."""
    state = fresh_state()
    for i in range(2):
        alert.decide([C("hub_manifest", True), C("priced_capability_gated[x]", False)],
                     state, flap=2, heartbeat_hours=24, now=NOW + i * 600)
    assert "priced_capability_gated[x]" in state["checks"]
    alert.decide([C("hub_manifest", True)], state, flap=2, heartbeat_hours=24,
                 now=NOW + 1200)
    assert "priced_capability_gated[x]" not in state["checks"]


def test_quick_runs_preserve_full_only_failure_and_recovery(monkeypatch, tmp_path):
    check = "priced_capability_gated[x]"
    ok = False

    def collect(mode, **kwargs):
        shared = [C("hub_manifest", True)]
        return shared + [C(check, ok, "expected 402")] if mode == "full" else shared

    sent = []
    monkeypatch.setattr(alert, "collect", collect)
    monkeypatch.setattr(alert, "channels_from_env",
                        lambda *_: [("test", lambda message: (sent.append(message) or True, "sent"))])
    monkeypatch.setenv("AICOM_ALERT_FLAP", "2")
    monkeypatch.setenv("AICOM_ALERT_HEARTBEAT_HOURS", "0")
    monkeypatch.setenv("AICOM_ALERT_LANG", "en")
    base = ["--state", str(tmp_path / "state.json")]
    assert alert.main([*base, "--mode", "full"]) == 1
    assert alert.main([*base, "--mode", "quick"]) == 0
    assert "all good" not in sent[-1] and "last observed" in sent[-1]
    assert alert.main([*base, "--mode", "full"]) == 1
    assert alert.load_state(base[-1])["checks"][check]["alerted"]
    assert alert.main([*base, "--mode", "quick"]) == 0
    ok = True
    assert alert.main([*base, "--mode", "full"]) == 0
    assert not alert.load_state(base[-1])["checks"][check]["alerted"]
    assert sum("1 broken" in message.splitlines()[0] for message in sent) == 1
    assert "✔" in sent[-1]


def test_quick_and_full_take_turns_updating_shared_state(monkeypatch, tmp_path):
    full_probing = Event()
    full_can_finish = Event()
    quick_lock_attempt = Event()
    quick_probing = Event()
    real_flock = alert.fcntl.flock
    lock_attempts = []

    def observe_flock(lock, op):
        lock_attempts.append(op)
        if len(lock_attempts) == 2:
            quick_lock_attempt.set()
        real_flock(lock, op)

    def collect(mode, **kwargs):
        if mode == "full":
            full_probing.set()
            assert full_can_finish.wait(5)
        else:
            quick_probing.set()
        return [C(f"{mode}_only", False)]

    monkeypatch.setattr(alert.fcntl, "flock", observe_flock)
    monkeypatch.setattr(alert, "collect", collect)
    monkeypatch.setattr(alert, "channels_from_env", lambda *_: [])
    monkeypatch.setenv("AICOM_ALERT_FLAP", "2")
    monkeypatch.setenv("AICOM_ALERT_HEARTBEAT_HOURS", "24")
    path = str(tmp_path / "state.json")
    state = fresh_state()
    state["last_heartbeat"] = alert._iso(time.time())
    alert.save_state(path, state)
    with ThreadPoolExecutor(max_workers=2) as pool:
        full = pool.submit(alert.main, ["--state", path, "--mode", "full"])
        try:
            assert full_probing.wait(5)
            quick = pool.submit(alert.main, ["--state", path, "--mode", "quick"])
            assert quick_lock_attempt.wait(5)
            assert not quick_probing.wait(0.05)
        finally:
            full_can_finish.set()
        assert full.result(5) == quick.result(5) == 1
    assert set(alert.load_state(path)["checks"]) == {"full_only", "quick_only"}


def test_state_survives_a_round_trip(tmp_path):
    path = tmp_path / "sub" / "state.json"
    state = fresh_state()
    alert.decide([C("hub_manifest", False)], state, flap=2, heartbeat_hours=24, now=NOW)
    alert.save_state(str(path), state)
    again = alert.load_state(str(path))
    assert again["checks"]["hub_manifest"]["failures"] == 1


def test_unreadable_state_starts_clean_instead_of_crashing(tmp_path):
    path = tmp_path / "state.json"
    path.write_text("{ this is not json", encoding="utf-8")
    state = alert.load_state(str(path))
    assert state == {"checks": {}, "last_heartbeat": "", "last_alert": ""}


# ── probe parsing ────────────────────────────────────────────────────────────────────────

def test_signer_halt_is_a_critical_check(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (
        200, {"ready": True, "ledger": {"halted": "clock went backwards"}}, ""))
    checks = {c.name: c for c in alert.probe_signer("http://127.0.0.1:9500")}
    assert checks["signer_not_halted"].ok is False
    assert checks["signer_not_halted"].critical is True
    assert "clock went backwards" in checks["signer_not_halted"].detail


def test_unreachable_signer_reports_one_failure_not_an_exception(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (0, None, "TimeoutError: timed out"))
    checks = alert.probe_signer("http://127.0.0.1:9500")
    assert [c.name for c in checks] == ["signer_reachable"]
    assert checks[0].ok is False


def test_an_empty_catalogue_is_a_failure(monkeypatch):
    """Every peer unreachable looks exactly like a hub with nothing to sell."""
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (
        200, {"total_capabilities": 0}, ""))
    checks = {c.name: c for c in alert.probe_hub("https://modelmarket.dev")}
    assert checks["hub_catalogue_not_empty"].ok is False


def test_stale_status_page_means_the_daily_canary_died(monkeypatch):
    old = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 50 * 3600))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (
        200, {"checked_at": old, "checks": [{"name": "x", "ok": True, "critical": True}]}, ""))
    checks = {c.name: c for c in alert.probe_status_page("https://verify/status.json",
                                                        now=NOW)}
    assert checks["canary_status_fresh"].ok is False
    assert "STALE" in checks["canary_status_fresh"].detail


def test_a_failing_canary_is_surfaced_by_name(monkeypatch):
    recent = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 3600))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {
        "checked_at": recent,
        "checks": [
            {"name": "priced_capability_gated[atlas]", "ok": False, "critical": True},
            {"name": "peer_alive[x]", "ok": False, "critical": False},
        ],
    }, ""))
    checks = {c.name: c for c in alert.probe_status_page("https://verify/status.json",
                                                        now=NOW)}
    assert checks["canary_verdict_ok"].ok is False
    assert "atlas" in checks["canary_verdict_ok"].detail
    # A non-critical canary check must not be the thing that pages someone.
    assert "peer_alive" not in checks["canary_verdict_ok"].detail


def test_missing_canary_is_reported_rather_than_skipped(monkeypatch):
    """`--mode full` delegates to payment_canary.py. If that file is not deployed next to
    this one, the run must say so — a probe that silently does nothing reads as green."""
    monkeypatch.setitem(sys.modules, "payment_canary", None)
    checks = alert.probe_paywall("https://modelmarket.dev", 5.0)
    assert len(checks) == 1 and checks[0].ok is False


# ── the message ──────────────────────────────────────────────────────────────────────────

def test_failure_message_names_the_check_and_the_evidence():
    checks = [C("signer_not_halted", False, "HALTED: ledger unavailable"),
              C("hub_manifest", True, "manifest served, 85 capabilities")]
    text = alert.format_message(checks, ["signer_not_halted"], [], False,
                                host="oracles", hub="https://modelmarket.dev",
                                when="2026-08-25 07:00 UTC")
    assert "The escrow signer halted itself" in text          # what, in words
    assert "Impact: it stopped on purpose" in text               # why it matters
    assert "Evidence: HALTED: ledger unavailable" in text        # the proof
    assert "oracles" in text and "2026-08-25 07:00 UTC" in text
    assert "--dry-run" in text  # actionable at 3am, not just informative


def test_recovery_message_says_recovered():
    text = alert.format_message([C("hub_manifest", True)], [], ["hub_manifest"], False,
                                host="h", hub="https://x", when="t")
    assert "recovered" in text.lower()
    assert "Hub x is serving its catalogue again" in text


def test_heartbeat_message_carries_the_warnings_nobody_was_paged_for():
    checks = [C("hub_manifest", True), C("hub_stats_live", False, "502", critical=False)]
    text = alert.format_message(checks, [], [], True, host="h", hub="https://x", when="t")
    assert "1 of 2 checks OK" in text
    assert "Live stats of hub x are not answering" in text


def test_message_fits_a_phone_screen():
    checks = [C(f"check_{i}", False, "x" * 300) for i in range(12)]
    text = alert.format_message(checks, [c.name for c in checks], [], False,
                                host="h", hub="https://x", when="t")
    assert len(text) < 4000  # Telegram's limit, and roughly one screen of scrolling


# ── delivery ─────────────────────────────────────────────────────────────────────────────

def test_a_failed_send_does_not_mark_the_failure_as_announced(monkeypatch, tmp_path):
    """If Telegram is unreachable, the next run must try again — the human was not told."""
    state = fresh_state()
    for i in range(2):
        broke, _, _ = alert.decide([C("hub_manifest", False, "down")], state, flap=2,
                                   heartbeat_hours=24, now=NOW + i * 600)
    assert broke == ["hub_manifest"]
    # main() reverts the flag on send failure; assert the shape it relies on.
    state["checks"]["hub_manifest"]["alerted"] = False
    broke2, _, _ = alert.decide([C("hub_manifest", False, "down")], state, flap=2,
                                heartbeat_hours=24, now=NOW + 1200)
    assert broke2 == ["hub_manifest"]


def test_send_never_raises_when_telegram_is_down(monkeypatch):
    def boom(*a, **k):
        raise OSError("network unreachable")
    monkeypatch.setattr(alert.urllib.request, "urlopen", boom)
    monkeypatch.setattr(alert.time, "sleep", lambda *_: None)
    ok, info = alert.send_telegram("123:abc", "42", "hello")
    assert ok is False
    assert "OSError" in info


def test_the_token_is_never_a_command_line_argument():
    """`ps` is world-readable on these hosts, so a token in argv is a token published."""
    src = (ROOT / "scripts" / "ecosystem_alert.py").read_text(encoding="utf-8")
    assert "--token" not in src
    assert "--chat" not in src


def test_dry_run_sends_nothing(monkeypatch, tmp_path):
    monkeypatch.setattr(alert, "collect", lambda *a, **k: [C("hub_manifest", True, "ok")])
    def forbidden(*a, **k):
        raise AssertionError("--dry-run must not send")
    monkeypatch.setattr(alert, "send_telegram", forbidden)
    monkeypatch.setenv("AICOM_ALERT_TELEGRAM_TOKEN", "123:abc")
    monkeypatch.setenv("AICOM_ALERT_TELEGRAM_CHAT", "42")
    state = tmp_path / "state.json"
    rc = alert.main(["--dry-run", "--state", str(state)])
    assert rc == 0
    assert not state.exists()  # a dry run must not move the state machine either


def test_a_real_run_sends_and_persists(monkeypatch, tmp_path):
    monkeypatch.setattr(alert, "collect", lambda *a, **k: [C("hub_manifest", True, "ok")])
    sent = []
    monkeypatch.setattr(alert, "send_telegram",
                        lambda token, chat, text, **k: (sent.append(text) or (True, "1")))
    monkeypatch.setenv("AICOM_ALERT_TELEGRAM_TOKEN", "123:abc")
    monkeypatch.setenv("AICOM_ALERT_TELEGRAM_CHAT", "42")
    state = tmp_path / "state.json"
    rc = alert.main(["--state", str(state)])
    assert rc == 0
    assert len(sent) == 1 and "daily digest — all good" in sent[0]
    assert json.loads(state.read_text())["last_heartbeat"]


def test_a_critical_failure_exits_non_zero(monkeypatch, tmp_path):
    monkeypatch.setattr(alert, "collect", lambda *a, **k: [C("hub_manifest", False, "down")])
    monkeypatch.setattr(alert, "send_telegram", lambda *a, **k: (True, "1"))
    monkeypatch.setenv("AICOM_ALERT_TELEGRAM_TOKEN", "123:abc")
    monkeypatch.setenv("AICOM_ALERT_TELEGRAM_CHAT", "42")
    rc = alert.main(["--state", str(tmp_path / "s.json")])
    assert rc == 1


def test_missing_credentials_are_an_error_not_a_silent_skip(monkeypatch, tmp_path):
    monkeypatch.setattr(alert, "collect", lambda *a, **k: [C("hub_manifest", False, "down")])
    monkeypatch.delenv("AICOM_ALERT_TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.delenv("AICOM_ALERT_TELEGRAM_CHAT", raising=False)
    monkeypatch.delenv("TELEGRAM_CHAT_ID", raising=False)
    state = tmp_path / "s.json"
    # Two runs, because the first is below the flap threshold and sends nothing anyway.
    alert.main(["--state", str(state)])
    assert alert.main(["--state", str(state)]) == 2


def test_an_instance_without_the_signer_can_opt_out(monkeypatch):
    """The signer listens on loopback of one host. An alerter elsewhere must be able to
    stop probing it, or that check fails forever and poisons every message."""
    monkeypatch.setattr(alert, "probe_hub", lambda *a, **k: [C("hub_manifest", True)])
    monkeypatch.setattr(alert, "probe_status_page", lambda *a, **k: [])
    monkeypatch.setattr(alert, "probe_settlement", lambda *a, **k: [])
    called = []
    monkeypatch.setattr(alert, "probe_signer",
                        lambda *a, **k: called.append(1) or [C("signer_reachable", True)])
    names = [c.name for c in alert.collect("quick", hub="https://x", signer="",
                                           status_url="https://y",
                                           settlement_url="https://z", timeout=5)]
    assert called == [] and "signer_reachable" not in names
    names = [c.name for c in alert.collect("quick", hub="https://x",
                                           signer="http://127.0.0.1:9500",
                                           status_url="https://y",
                                           settlement_url="https://z", timeout=5)]
    assert called == [1] and "signer_reachable" in names


# ── split-brain DNS: the failure a single-connection health check cannot see ──────────────

def test_one_bad_a_record_fails_the_check(monkeypatch):
    """modelmarket.dev really was in this state on 2026-08-25: two A records, one of them
    a stranger's host presenting a certificate for emberlinedesk.com. Every ordinary
    health check passed because the good address usually answered first."""
    # RFC 5737 placeholders — never commit live fleet IPs into the public tree.
    good, bad = "203.0.113.10", "203.0.113.40"
    monkeypatch.setattr(alert.socket, "getaddrinfo", lambda *a, **k: [
        (2, 1, 6, "", (good, 443)),
        (2, 1, 6, "", (bad, 443)),
    ])
    monkeypatch.setattr(alert, "_tls_failure", lambda host, ip, t:
                        "" if ip == good else "cert for emberlinedesk.com")
    check = alert.probe_dns("https://modelmarket.dev")[0]
    assert check.name == "hub_dns_all_addresses_valid"
    assert check.ok is False and check.critical is True
    assert "1/2" in check.detail
    assert bad in check.detail
    assert "emberlinedesk.com" in check.detail  # names the impostor, not just "TLS failed"


def test_all_good_a_records_pass(monkeypatch):
    monkeypatch.setattr(alert.socket, "getaddrinfo", lambda *a, **k: [
        (2, 1, 6, "", ("203.0.113.10", 443)), (2, 1, 6, "", ("203.0.113.10", 443))])
    monkeypatch.setattr(alert, "_tls_failure", lambda *a: "")
    check = alert.probe_dns("https://modelmarket.dev")[0]
    assert check.ok is True
    assert "1 address" in check.detail  # deduplicated


def test_dns_failure_is_reported_not_raised(monkeypatch):
    def boom(*a, **k):
        raise OSError("Name or service not known")
    monkeypatch.setattr(alert.socket, "getaddrinfo", boom)
    check = alert.probe_dns("https://modelmarket.dev")[0]
    assert check.name == "hub_dns_resolves" and check.ok is False


def test_the_hub_url_is_parsed_into_a_hostname(monkeypatch):
    seen = []
    monkeypatch.setattr(alert.socket, "getaddrinfo",
                        lambda host, *a, **k: seen.append(host) or [(2, 1, 6, "", ("1.2.3.4", 443))])
    monkeypatch.setattr(alert, "_tls_failure", lambda *a: "")
    alert.probe_dns("https://modelmarket.dev:443/ai-market/v2/manifest")
    assert seen == ["modelmarket.dev"]


def test_a_failed_heartbeat_is_not_recorded_as_delivered(monkeypatch, tmp_path):
    """The heartbeat stamp is set before the send. If a failed send kept it, the alerter
    would go quiet for a full interval *because* it could not reach anyone — the exact
    condition the heartbeat exists to expose. Found live: the bot had never been started,
    so Telegram answered "chat not found" while the state file recorded a heartbeat."""
    monkeypatch.setattr(alert, "collect", lambda *a, **k: [C("hub_manifest", True, "ok")])
    monkeypatch.setattr(alert, "send_telegram", lambda *a, **k: (False, "400 chat not found"))
    monkeypatch.setenv("AICOM_ALERT_TELEGRAM_TOKEN", "123:abc")
    monkeypatch.setenv("AICOM_ALERT_TELEGRAM_CHAT", "42")
    state = tmp_path / "state.json"
    assert alert.main(["--state", str(state)]) == 1
    assert json.loads(state.read_text())["last_heartbeat"] == "", \
        "a heartbeat nobody received was recorded as sent"
    # ...and the next run must try again rather than wait out the interval.
    sent = []
    monkeypatch.setattr(alert, "send_telegram",
                        lambda t, c, text, **k: (sent.append(text) or (True, "1")))
    assert alert.main(["--state", str(state)]) == 0
    assert len(sent) == 1


# ── the collector must be watched too ────────────────────────────────────────────────────

def test_a_dead_settlement_timer_pages(monkeypatch):
    """Automating a manual step without watching it just moves the silence: submission
    used to wait for a human, now it waits for a timer that can die just as quietly."""
    old = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 5 * 3600))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (
        200, {"checked_at": old, "ok": True, "pending_usd_after": 0.0}, ""))
    checks = {c.name: c for c in alert.probe_settlement("https://v/settlement.json", now=NOW)}
    assert checks["settlement_sweep_fresh"].ok is False
    assert checks["settlement_sweep_fresh"].critical is True
    assert "STALE" in checks["settlement_sweep_fresh"].detail


def test_another_hubs_collector_is_watched_under_its_own_name(monkeypatch):
    """Owner 2026-10-12: watch the Independent hub's settlement sweep, and only that, of a
    node that otherwise stays outside the scope. Its checks carry @label, so a stale
    Independent sweep never reads as (or recovers) the apex one."""
    old = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 5 * 3600))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (
        200, {"checked_at": old, "ok": True, "pending_usd_after": 0.0}, ""))
    checks = {c.name: c for c in alert.probe_settlement("https://i/settlement.json", now=NOW,
                                                        label="independent")}
    assert set(checks) == {"settlement_sweep_fresh@independent", "settlement_nothing_stuck@independent"}
    assert checks["settlement_sweep_fresh@independent"].ok is False
    fail, back, _ = alert._describe("settlement_sweep_fresh@independent", "https://modelmarket.dev")
    assert "independent" in fail and "independent" in back
    fail_ru, _, _ = alert._describe("settlement_sweep_fresh@independent", "https://modelmarket.dev", "ru")
    assert "independent" in fail_ru
    # The apex collector keeps its unlabelled names and now says whose it is.
    assert "modelmarket.dev" in alert._describe("settlement_sweep_fresh", "https://modelmarket.dev")[0]


def test_extra_settlements_are_named_https_reports_only():
    assert alert.extra_settlements_from_env(
        "independent=https://independentai.network/settlement.json, bad label=https://x/s.json,"
        "plain=http://insecure/s.json") == [("independent", "https://independentai.network/settlement.json")]
    assert alert.extra_settlements_from_env("") == []


def test_a_named_collector_is_watched_outside_the_scope(monkeypatch):
    seen = []
    monkeypatch.setattr(alert, "probe_settlement",
                        lambda url, timeout=20.0, now=None, label="": seen.append((label, url)) or [])
    for name in ("probe_credit_rail", "probe_dns", "probe_tls_expiry", "probe_hub", "probe_federation",
                 "probe_status_page", "probe_security_posture"):
        monkeypatch.setattr(alert, name, lambda *a, **k: [])
    alert.collect("quick", hub="https://modelmarket.dev", signer="", status_url="", settlement_url="https://v/s.json",
                  timeout=5, sellers=[], federation_hubs=[], scope=alert.Scope(("modelmarket.dev",)),
                  extra_settlements=[("independent", "https://independentai.network/settlement.json")])
    assert ("independent", "https://independentai.network/settlement.json") in seen


def test_money_left_unsubmitted_pages(monkeypatch):
    recent = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 600))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {
        "checked_at": recent, "ok": False, "pending_usd_after": 0.03,
        "errors": ["submit failed (exit 1): signer refused"]}, ""))
    checks = {c.name: c for c in alert.probe_settlement("https://v/settlement.json", now=NOW)}
    assert checks["settlement_sweep_fresh"].ok is True
    assert checks["settlement_nothing_stuck"].ok is False
    assert "0.030000" in checks["settlement_nothing_stuck"].detail
    assert "signer refused" in checks["settlement_nothing_stuck"].detail


def test_missing_settlement_measurement_is_reported_as_unknown(monkeypatch):
    recent = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 300))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {"checked_at": recent, "ok": True}, ""))
    checks = {c.name: c for c in alert.probe_settlement("https://v/settlement.json", now=NOW)}
    assert not checks["settlement_nothing_stuck"].ok
    assert "unknown" in checks["settlement_nothing_stuck"].detail


def test_a_healthy_sweep_is_quiet(monkeypatch):
    recent = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 300))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (
        200, {"checked_at": recent, "ok": True, "pending_usd_after": 0.0}, ""))
    assert all(c.ok for c in alert.probe_settlement("https://v/settlement.json", now=NOW))


def test_a_hub_that_has_never_swept_does_not_page(monkeypatch):
    """Before the first sweep the file does not exist. That is a warning, not a 3am call —
    it is also the state of every hub in the ecosystem that does not collect at all."""
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (404, None, "HTTP 404"))
    checks = alert.probe_settlement("https://v/settlement.json", now=NOW)
    assert len(checks) == 1
    assert checks[0].ok is False and checks[0].critical is False


def test_uncollected_money_is_a_nudge_not_a_page(monkeypatch):
    """`expireChannel` is permissionless and pays the hub the same amount, so revenue
    parked in an expired channel cannot be lost — it is a chore, not an incident."""
    recent = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 300))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {
        "checked_at": recent, "ok": True, "pending_usd_after": 0.0,
        "uncollected": {"expired_usd": 0.04, "expired_uncollected": 3,
                        "collectable_usd": 0.07}}, ""))
    checks = {c.name: c for c in alert.probe_settlement("https://v/settlement.json", now=NOW)}
    nudge = checks["settlement_nothing_expired_uncollected"]
    assert nudge.ok is False
    assert nudge.critical is False          # never a 3am call
    assert "0.040000" in nudge.detail and "expireChannel" in nudge.detail
    assert checks["settlement_nothing_stuck"].ok is True


def test_no_uncollected_money_means_no_extra_check(monkeypatch):
    recent = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 300))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {
        "checked_at": recent, "ok": True, "pending_usd_after": 0.0,
        "uncollected": {"expired_usd": 0.0, "collectable_usd": 0.01}}, ""))
    names = [c.name for c in alert.probe_settlement("https://v/settlement.json", now=NOW)]
    assert "settlement_nothing_expired_uncollected" not in names


# ── Federation: the partial freeze ──────────────────────────────────────────────
#
# A rejected key pin does not empty the catalogue, so hub_catalogue_not_empty stays
# green while a paid capability quietly disappears. Two hubs sat like that for five
# days with a bar on a dashboard as the only symptom.


def _peers_response(peers: list[dict]):
    return lambda *a, **k: (200, {"peers": peers}, "")


def _peer(name: str, *, status: str = "active", crawled_h_ago: float = 0.5,
          url: str = "") -> dict:
    stamp = time.strftime(
        "%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - crawled_h_ago * 3600)
    )
    return {"name": name, "url": url or f"https://{name}.example", "status": status,
            "last_crawl": stamp}


def _by_name(checks: list) -> dict:
    return {c.name: c for c in checks}


def test_a_healthy_federation_passes_both_federation_checks(monkeypatch):
    monkeypatch.setattr(alert, "_get", _peers_response([_peer("atlas"), _peer("gaia")]))
    checks = _by_name(alert.probe_federation("https://hub.example"))
    assert checks["hub_federation_peers"].ok
    assert checks["hub_federation_pins_accepted"].ok
    assert checks["hub_federation_crawl_fresh"].ok


def test_a_rejected_key_pin_fails_and_names_the_peer(monkeypatch):
    monkeypatch.setattr(alert, "_get", _peers_response([
        _peer("atlas", status="key_mismatch"), _peer("gaia"),
    ]))
    checks = _by_name(alert.probe_federation("https://hub.example"))
    rejected = checks["hub_federation_pins_accepted"]
    assert not rejected.ok
    # Naming the peer is the whole head start: the reason field was empty in the real
    # incident, so "one peer is rejected" would have sent someone hunting.
    assert "atlas" in rejected.detail
    assert "repin" in rejected.detail
    # A rejected pin leaves the catalogue non-empty, which is why this check exists.
    assert checks["hub_federation_peers"].ok


def test_a_peer_frozen_for_days_fails_the_freshness_check(monkeypatch):
    monkeypatch.setattr(alert, "_get", _peers_response([
        _peer("gaia", crawled_h_ago=0.2),
        _peer("atlas", crawled_h_ago=5 * 24),
    ]))
    checks = _by_name(alert.probe_federation("https://hub.example"))
    stale = checks["hub_federation_crawl_fresh"]
    assert not stale.ok
    assert "atlas" in stale.detail


def test_a_recent_crawl_on_every_peer_is_fresh(monkeypatch):
    monkeypatch.setattr(alert, "_get", _peers_response([
        _peer("gaia", crawled_h_ago=1), _peer("atlas", crawled_h_ago=20),
    ]))
    checks = _by_name(alert.probe_federation("https://hub.example"))
    assert checks["hub_federation_crawl_fresh"].ok


def test_the_stale_threshold_is_configurable(monkeypatch):
    monkeypatch.setenv("AICOM_ALERT_PEER_STALE_HOURS", "2")
    monkeypatch.setattr(alert, "_get", _peers_response([_peer("atlas", crawled_h_ago=6)]))
    checks = _by_name(alert.probe_federation("https://hub.example"))
    assert not checks["hub_federation_crawl_fresh"].ok


def test_no_parseable_crawl_stamp_is_a_finding_not_a_pass(monkeypatch):
    monkeypatch.setattr(alert, "_get", _peers_response([
        {"name": "odd", "url": "https://odd.example", "status": "active",
         "last_crawl": "never"},
    ]))
    checks = _by_name(alert.probe_federation("https://hub.example"))
    assert not checks["hub_federation_crawl_fresh"].ok


def test_an_unreachable_peers_endpoint_is_one_failure_not_an_exception(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (0, None, "TimeoutError: timed out"))
    checks = alert.probe_federation("https://hub.example")
    assert len(checks) == 1 and not checks[0].ok
    assert checks[0].name == "hub_federation_peers"


def test_a_peer_list_of_the_wrong_shape_does_not_crash(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {"peers": "nope"}, ""))
    checks = alert.probe_federation("https://hub.example")
    assert len(checks) == 1 and not checks[0].ok


def test_federation_checks_are_part_of_a_normal_collect(monkeypatch):
    monkeypatch.setattr(alert, "probe_dns", lambda *a, **k: [])
    monkeypatch.setattr(alert, "probe_hub", lambda *a, **k: [])
    monkeypatch.setattr(alert, "probe_status_page", lambda *a, **k: [])
    monkeypatch.setattr(alert, "probe_settlement", lambda *a, **k: [])
    monkeypatch.setattr(alert, "_get", _peers_response([_peer("atlas")]))
    names = {c.name for c in alert.collect(
        "quick", hub="https://hub.example", signer="", status_url="https://s.example",
        settlement_url="https://t.example", timeout=5.0,
    )}
    assert "hub_federation_pins_accepted" in names
    assert "hub_federation_crawl_fresh" in names


# ── Multi-hub federation watching ───────────────────────────────────────────
#
# Each hub keeps its own peer index. Signal Hunt sat with two peers un-recrawled
# for 21 days while the apex hub's index was perfectly fresh, and nothing watched
# it, so the freeze was found only by looking on purpose.


def test_federation_label_is_the_host():
    assert alert._federation_label("https://hunt.modelmarket.dev") == "hunt.modelmarket.dev"
    assert alert._federation_label("https://hunt.modelmarket.dev/") == "hunt.modelmarket.dev"
    assert alert._federation_label("hunt.modelmarket.dev") == "hunt.modelmarket.dev"
    assert alert._federation_label("http://108.165.32.182:9083") == "108.165.32.182:9083"


def test_primary_hub_check_names_are_unchanged(monkeypatch):
    """The state history is keyed on these names; renaming them would orphan it."""
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {"peers": [
        {"name": "GAIA", "status": "active", "last_crawl": "2026-09-01T10:00:00Z"},
    ]}, ""))
    names = {c.name for c in alert.probe_federation("https://hub.example")}
    assert names == {
        "hub_federation_peers",
        "hub_federation_pins_accepted",
        "hub_federation_crawl_fresh",
    }


def test_a_labelled_hub_gets_its_own_check_names(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {"peers": [
        {"name": "GAIA", "status": "active", "last_crawl": "2026-09-01T10:00:00Z"},
    ]}, ""))
    names = {c.name for c in alert.probe_federation(
        "https://hunt.example", label="hunt.example")}
    assert names == {
        "hub_federation_peers@hunt.example",
        "hub_federation_pins_accepted@hunt.example",
        "hub_federation_crawl_fresh@hunt.example",
    }


def test_a_labelled_hub_reports_its_own_frozen_peer(monkeypatch):
    """The 21-day freeze, as the check would have seen it."""
    monkeypatch.setattr(alert, "_get", _peers_response([
        _peer("AIMarket Hub", crawled_h_ago=21 * 24),
    ]))
    checks = {c.name: c for c in alert.probe_federation(
        "https://hunt.example", label="hunt.example")}
    frozen = checks["hub_federation_crawl_fresh@hunt.example"]
    assert not frozen.ok
    assert "AIMarket Hub" in frozen.detail
    # Named per hub, so a stale secondary cannot be mistaken for the apex going stale.
    assert "hub_federation_crawl_fresh" not in checks


def test_extra_hubs_parse_from_env(monkeypatch):
    monkeypatch.delenv("AICOM_ALERT_FEDERATION_HUBS", raising=False)
    assert alert.federation_hubs_from_env("https://modelmarket.dev") == []
    assert alert.federation_hubs_from_env(
        "https://modelmarket.dev", "https://hunt.modelmarket.dev, uni.modelmarket.dev",
    ) == ["https://hunt.modelmarket.dev", "https://uni.modelmarket.dev"]


def test_the_primary_hub_is_never_watched_twice(monkeypatch):
    """A duplicate would emit a second check with the same name and silently
    overwrite the first one's failure count."""
    assert alert.federation_hubs_from_env(
        "https://modelmarket.dev", "https://modelmarket.dev/, https://hunt.modelmarket.dev",
    ) == ["https://hunt.modelmarket.dev"]
    assert alert.federation_hubs_from_env(
        "https://modelmarket.dev", "https://hunt.modelmarket.dev, http://hunt.modelmarket.dev",
    ) == ["https://hunt.modelmarket.dev"]


def test_collect_emits_one_federation_block_per_hub(monkeypatch):
    monkeypatch.setattr(alert, "probe_dns", lambda *a, **k: [])
    monkeypatch.setattr(alert, "probe_hub", lambda *a, **k: [])
    monkeypatch.setattr(alert, "probe_signer", lambda *a, **k: [])
    monkeypatch.setattr(alert, "probe_status_page", lambda *a, **k: [])
    monkeypatch.setattr(alert, "probe_settlement", lambda *a, **k: [])
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {"peers": [
        {"name": "GAIA", "status": "active", "last_crawl": "2026-09-01T10:00:00Z"},
    ]}, ""))
    checks = alert.collect(
        "quick", hub="https://modelmarket.dev", signer="", status_url="",
        settlement_url="", timeout=5.0,
        federation_hubs=["https://hunt.modelmarket.dev"],
    )
    names = {c.name for c in checks}
    assert "hub_federation_peers" in names
    assert "hub_federation_peers@hunt.modelmarket.dev" in names
    assert len(names) == len(checks)  # no duplicate state keys


# ── Discovery, and naming an independent node ───────────────────────────────
#
# A hand-kept watch list has the failure mode it is meant to fix: two hubs kept their
# own peer indexes, both went 21 days without re-crawling a peer, and nobody knew
# because nobody had listed them. An earlier version of this file patched that with a
# completeness check plus an "ignore" list for hubs judged not ours to watch. The
# federation is open — hubs join without asking — so "ours" is not a property this
# alerter can read, and the hub that got classified as somebody else's had a rejected
# key pin at that very moment. The alerter still classifies nothing; since 2026-09-24 the
# owner declares the scope (a list of domains), and what it leaves out is named in the
# digest rather than dropped.


def _federation_map(mapping):
    """_get stub: url prefix -> peer list, for the primary hub and each probed peer."""
    def _stub(url, timeout=0, *a, **k):
        for prefix, peers in mapping.items():
            if url.startswith(prefix.rstrip("/")):
                return 200, {"peers": peers}, ""
        return 404, None, "not found"
    return _stub


def test_discovery_finds_hubs_and_skips_satellites(monkeypatch):
    monkeypatch.setattr(alert, "_get", _federation_map({
        "https://apex.example": [
            {"url": "https://hunt.example", "name": "Signal Hunt"},
            {"url": "https://atlas.example", "name": "ATLAS"},
        ],
        "https://hunt.example": [{"url": "https://apex.example", "name": "Apex"}],
        "https://atlas.example": [],          # a satellite keeps no peer index
    }))
    assert alert.discover_federation_hubs("https://apex.example") == ["https://hunt.example"]


def test_discovery_survives_an_unreadable_primary(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (0, None, "timed out"))
    assert alert.discover_federation_hubs("https://apex.example") == []


def test_a_discovered_hub_is_watched_in_full_mode(monkeypatch):
    for probe in ("probe_dns", "probe_hub", "probe_signer", "probe_status_page",
                  "probe_settlement", "probe_paywall"):
        monkeypatch.setattr(alert, probe, lambda *a, **k: [])
    monkeypatch.setattr(alert, "discover_federation_hubs",
                        lambda *a, **k: ["https://stranger.example/hub"])
    monkeypatch.setattr(alert, "_get", _federation_map({
        "https://": [{"url": "https://x.example", "name": "X",
                      "status": "active", "last_crawl": "2026-09-01T10:00:00Z"}],
    }))
    quick = {c.name for c in alert.collect("quick", hub="https://apex.example", signer="",
                                           status_url="", settlement_url="", timeout=5.0,
                                           federation_hubs=[])}
    full = {c.name for c in alert.collect("full", hub="https://apex.example", signer="",
                                          status_url="", settlement_url="", timeout=5.0,
                                          federation_hubs=[])}
    # Discovery costs a request per peer, so it is the hourly mode that does it.
    assert not any("stranger.example" in n for n in quick)
    assert "hub_federation_crawl_fresh@stranger.example" in full


def test_a_discovered_hub_already_configured_is_not_probed_twice(monkeypatch):
    for probe in ("probe_dns", "probe_hub", "probe_signer", "probe_status_page",
                  "probe_settlement", "probe_paywall"):
        monkeypatch.setattr(alert, probe, lambda *a, **k: [])
    monkeypatch.setattr(alert, "discover_federation_hubs",
                        lambda *a, **k: ["https://hunt.example"])
    monkeypatch.setattr(alert, "_get", _federation_map({
        "https://": [{"url": "https://x.example", "name": "X",
                      "status": "active", "last_crawl": "2026-09-01T10:00:00Z"}],
    }))
    checks = alert.collect("full", hub="https://apex.example", signer="", status_url="",
                           settlement_url="", timeout=5.0,
                           federation_hubs=["https://hunt.example"])
    names = [c.name for c in checks]
    assert len(names) == len(set(names))
    assert names.count("hub_federation_peers@hunt.example") == 1


# An independent node of an open federation is a standard hub on someone else's server.
# It is watched like any other; the alias is so a page says which one it is.

def test_an_alias_names_the_hub_on_the_page():
    assert alert._split_hub_entry("independent=https://independentai.network/hub") == (
        "independent", "https://independentai.network/hub")
    assert alert._split_hub_entry("independent=independentai.network/hub") == (
        "independent", "https://independentai.network/hub")


def test_a_bare_url_falls_back_to_its_host():
    assert alert._split_hub_entry("https://hunt.modelmarket.dev") == (
        "hunt.modelmarket.dev", "https://hunt.modelmarket.dev")
    assert alert._split_hub_entry("http://108.165.32.182:9083") == (
        "108.165.32.182:9083", "http://108.165.32.182:9083")


def test_an_aliased_hub_reports_under_its_alias(monkeypatch):
    monkeypatch.setattr(alert, "_get", _peers_response([
        _peer("AIMarket Hub", crawled_h_ago=21 * 24),
    ]))
    checks = {c.name: c for c in alert.probe_federation(
        "https://independentai.network/hub", label="independent")}
    frozen = checks["hub_federation_crawl_fresh@independent"]
    assert not frozen.ok and "AIMarket Hub" in frozen.detail


def test_aliases_are_deduped_by_host_not_by_label():
    """Two aliases for one hub would be probed twice under two names."""
    assert alert.federation_hubs_from_env(
        "https://apex.example",
        "independent=https://independentai.network/hub, "
        "indie=https://independentai.network/hub",
    ) == ["independent=https://independentai.network/hub"]


def test_nothing_is_silenced_silently():
    """There is no ignore list — the concept is gone from the module. What the owner's
    scope leaves out is not hidden: every digest names it."""
    assert not hasattr(alert, "probe_federation_watchlist")
    assert "FEDERATION_HUBS_IGNORE" not in Path(alert.__file__).read_text()
    scope = alert.Scope(("modelmarket.dev",))
    assert not scope.allows("https://independentai.network/hub")
    text = alert.format_message([C("hub_manifest", True)], [], [], True, host="h",
                                hub="https://modelmarket.dev", when="t", lang="ru",
                                state=fresh_state(), scope=scope, now=NOW)
    assert "independentai.network" in text and "Не наблюдаю" in text


# ── the credit rail: a seller that cannot be paid ────────────────────────────────────────
# Publishing capabilities and opening accounts work with a lesser credential than
# crediting one, so a wrong Hub admin token looks healthy until the first payment.
# These pin that the canary reads the verdict, and that every way of not knowing
# is reported as a failure rather than as silence.


def _seller(rail):
    import json as _json

    class Response:
        status = 200
        def read(self):
            return _json.dumps({"status": "ok", "credit_rail": rail}).encode()
        def __enter__(self):
            return self
        def __exit__(self, *a):
            return False

    return Response()


def _patch_get(monkeypatch, response):
    def fake(url, timeout, headers=None):
        if isinstance(response, Exception):
            return 0, None, type(response).__name__
        return 200, response, ""
    monkeypatch.setattr(alert, "_get", fake)


def test_credit_rail_passes_when_the_seller_can_credit(monkeypatch):
    _patch_get(monkeypatch, {"status": "ok", "credit_rail": {
        "enabled": True, "hub_credit_admin": "ok", "detail": "hub answered 400",
        "checked_at": "2026-09-02T06:40:00Z"}})
    checks = alert.probe_credit_rail(["https://seller.example/aegis"])
    by_name = {c.name: c for c in checks}
    assert any(name.startswith("credit_rail_can_credit") for name in by_name)
    assert all(c.ok for c in checks)


def test_credit_rail_pages_when_the_hub_refuses_the_token(monkeypatch):
    _patch_get(monkeypatch, {"status": "ok", "credit_rail": {
        "enabled": True, "hub_credit_admin": "denied",
        "detail": "hub refused the admin token",
        "checked_at": "2026-09-02T06:40:00Z"}})
    checks = alert.probe_credit_rail(["https://seller.example/aegis"])
    failed = [c for c in checks if not c.ok]
    assert len(failed) == 1
    assert failed[0].critical is True
    assert "denied" in failed[0].detail


def test_credit_rail_unreachable_hub_is_not_critical_but_is_not_a_pass(monkeypatch):
    _patch_get(monkeypatch, {"status": "ok", "credit_rail": {
        "enabled": True, "hub_credit_admin": "unreachable",
        "detail": "hub unreachable: ConnectError",
        "checked_at": "2026-09-02T06:40:00Z"}})
    checks = alert.probe_credit_rail(["https://seller.example/aegis"])
    rail = next(c for c in checks if c.name.startswith("credit_rail_can_credit"))
    assert rail.ok is False
    # A network blip must not page; only a refusal is a decision.
    assert rail.critical is False


def test_an_old_build_that_publishes_no_verdict_is_a_failure_not_silence(monkeypatch):
    _patch_get(monkeypatch, {"status": "ok"})
    checks = alert.probe_credit_rail(["https://seller.example/aegis"])
    assert [c.name for c in checks if not c.ok] == ["credit_rail_published[seller.example/aegis]"]


def test_a_seller_with_selling_switched_off_is_quiet(monkeypatch):
    _patch_get(monkeypatch, {"status": "ok", "credit_rail": {
        "enabled": False, "hub_credit_admin": "unconfigured"}})
    checks = alert.probe_credit_rail(["https://seller.example/aegis"])
    assert all(c.ok for c in checks)
    assert all(not c.critical for c in checks)


def test_no_sellers_configured_adds_no_checks():
    assert alert.probe_credit_rail([]) == []
    assert alert.probe_credit_rail(["", "  "]) == []


def test_an_unreachable_seller_is_reported(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda url, timeout, headers=None: (0, None, "ConnectError"))
    checks = alert.probe_credit_rail(["https://seller.example/aegis"])
    assert len(checks) == 1
    assert checks[0].ok is False
    assert "ConnectError" in checks[0].detail


def test_two_sellers_on_one_domain_get_distinct_check_names(monkeypatch):
    _patch_get(monkeypatch, {"status": "ok", "credit_rail": {
        "enabled": True, "hub_credit_admin": "ok", "checked_at": "2026-09-02T06:40:00Z"}})
    checks = alert.probe_credit_rail(
        ["https://independentai.network/aegis", "https://independentai.network/kova"])
    names = [c.name for c in checks]
    assert len(set(names)) == len(names)
    assert "credit_rail_can_credit[independentai.network/aegis]" in names
    assert "credit_rail_can_credit[independentai.network/kova]" in names


class TestTlsExpiryIsWatchedBeforeItBecomesAnOutage:
    """`probe_dns` refuses an expired certificate — on the day the outage starts.

    Renewal runs 30 days before expiry, so a certificate with under three weeks left has
    already missed an attempt and will miss the next one for the same reason. That is the
    window where a message is still useful. Found worth adding on 2026-09-07, when
    `my-vps` — thirteen lineages including modelmarket.dev and both hubs — turned out to
    have no deploy hook at all, meaning a renewed certificate might never have been loaded
    and nothing would have said so until it expired.
    """

    def _probe(self, monkeypatch, days_left, *, raises=None):
        import datetime as real_datetime

        not_after = (real_datetime.datetime.utcnow()
                     + real_datetime.timedelta(days=days_left))

        class FakeTLS:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def getpeercert(self):
                return {"notAfter": not_after.strftime("%b %d %H:%M:%S %Y GMT")}

        class FakeCtx:
            def wrap_socket(self, raw, server_hostname=None):
                if raises:
                    raise raises
                return FakeTLS()

        class FakeSock:
            def __enter__(self): return self
            def __exit__(self, *a): return False

        monkeypatch.setattr(alert.socket, "create_connection",
                            lambda *a, **k: FakeSock())
        monkeypatch.setattr(alert.ssl, "create_default_context", lambda: FakeCtx())
        return alert.probe_tls_expiry(["example.test"])[0]

    def test_a_healthy_certificate_is_quiet(self, monkeypatch):
        check = self._probe(monkeypatch, 60)
        assert check.ok and "60d left" in check.detail

    def test_a_certificate_that_missed_its_renewal_window_is_flagged(self, monkeypatch):
        check = self._probe(monkeypatch, 12)
        assert not check.ok
        assert "12d" in check.detail and "not running" in check.detail

    def test_the_boundary_belongs_to_the_healthy_side(self, monkeypatch):
        assert self._probe(monkeypatch, 21).ok
        assert not self._probe(monkeypatch, 20).ok

    def test_it_never_pages_anyone(self, monkeypatch):
        """A certificate with 20 days left is a note, not an incident."""
        assert self._probe(monkeypatch, 5).critical is False
        assert self._probe(monkeypatch, 90).critical is False

    def test_unreachable_is_not_reported_as_expiring(self, monkeypatch):
        """"Could not measure" and "about to expire" are different claims — and the first
        one is `probe_dns`'s to shout about, not this probe's."""
        check = self._probe(monkeypatch, 60, raises=OSError("connection refused"))
        assert check.ok and "not measured" in check.detail

    def test_the_watched_list_covers_the_estate_and_can_be_overridden(self, monkeypatch):
        monkeypatch.delenv("AICOM_ALERT_TLS_NAMES", raising=False)
        names = alert.tls_names_from_env("https://modelmarket.dev")
        for expected in ("modelmarket.dev", "uni.modelmarket.dev", "hub.modelmarket.dev",
                         "magic-ai-factory.com"):
            assert expected in names, expected
        # Other ecosystems renew their own certificates (the owner's scope, 2026-09-24).
        for foreign in ("hub.attestedmemory.net", "memory.attestedmemory.net",
                        "independentai.network"):
            assert foreign not in names, foreign

        monkeypatch.setenv("AICOM_ALERT_TLS_NAMES", "one.test, two.test")
        assert alert.tls_names_from_env("https://modelmarket.dev") == ["one.test", "two.test"]

        # Empty switches the check off rather than falling back to the defaults, so an
        # operator who does not want it does not have to fight it.
        monkeypatch.setenv("AICOM_ALERT_TLS_NAMES", "")
        assert alert.tls_names_from_env("https://modelmarket.dev") == []

    def test_the_hub_being_watched_is_always_included(self, monkeypatch):
        monkeypatch.delenv("AICOM_ALERT_TLS_NAMES", raising=False)
        names = alert.tls_names_from_env("https://some-other-hub.example/hub")
        assert "some-other-hub.example" in names


class TestTlsExpiryIsWatchedBeforeItBecomesAnOutage:
    """`probe_dns` refuses an expired certificate — on the day the outage starts.

    Renewal runs 30 days before expiry, so a certificate with under three weeks left has
    already missed an attempt and will miss the next one for the same reason. That is the
    window where a message is still useful. Found worth adding on 2026-09-07, when
    `my-vps` — thirteen lineages including modelmarket.dev and both hubs — turned out to
    have no deploy hook at all, meaning a renewed certificate might never have been loaded
    into nginx and nothing would have said so until it expired.
    """

    def _probe(self, monkeypatch, days_left, *, raises=None):
        import datetime as real_datetime

        # A minute of slack, because the probe truncates the remainder: without it the
        # microseconds spent reaching the assertion turn "60 days" into 59. Truncation is
        # the safe direction for the probe — it under-reports the time left — so the test
        # accommodates it rather than the other way round.
        not_after = (real_datetime.datetime.utcnow()
                     + real_datetime.timedelta(days=days_left, minutes=1))

        class FakeTLS:
            def __enter__(self): return self
            def __exit__(self, *a): return False
            def getpeercert(self):
                return {"notAfter": not_after.strftime("%b %d %H:%M:%S %Y GMT")}

        class FakeCtx:
            def wrap_socket(self, raw, server_hostname=None):
                if raises:
                    raise raises
                return FakeTLS()

        class FakeSock:
            def __enter__(self): return self
            def __exit__(self, *a): return False

        monkeypatch.setattr(alert.socket, "create_connection", lambda *a, **k: FakeSock())
        monkeypatch.setattr(alert.ssl, "create_default_context", lambda: FakeCtx())
        return alert.probe_tls_expiry(["example.test"])[0]

    def test_a_healthy_certificate_is_quiet(self, monkeypatch):
        check = self._probe(monkeypatch, 60)
        assert check.ok and "60d left" in check.detail

    def test_a_certificate_that_missed_its_renewal_window_is_flagged(self, monkeypatch):
        check = self._probe(monkeypatch, 12)
        assert not check.ok
        assert "12d" in check.detail and "not running" in check.detail

    def test_the_boundary_belongs_to_the_healthy_side(self, monkeypatch):
        assert self._probe(monkeypatch, 21).ok
        assert not self._probe(monkeypatch, 20).ok

    def test_it_never_pages_anyone(self, monkeypatch):
        """A certificate with 20 days left is a note, not an incident."""
        assert self._probe(monkeypatch, 5).critical is False
        assert self._probe(monkeypatch, 90).critical is False

    def test_unreachable_is_not_reported_as_expiring(self, monkeypatch):
        """"Could not measure" and "about to expire" are different claims — and the first
        is `probe_dns`'s to shout about, not this probe's."""
        check = self._probe(monkeypatch, 60, raises=OSError("connection refused"))
        assert check.ok and "not measured" in check.detail

    def test_the_watched_list_covers_the_estate_and_can_be_overridden(self, monkeypatch):
        monkeypatch.delenv("AICOM_ALERT_TLS_NAMES", raising=False)
        names = alert.tls_names_from_env("https://modelmarket.dev")
        for expected in ("modelmarket.dev", "uni.modelmarket.dev", "hub.modelmarket.dev",
                         "magic-ai-factory.com"):
            assert expected in names, expected
        # Other ecosystems renew their own certificates (the owner's scope, 2026-09-24).
        for foreign in ("hub.attestedmemory.net", "memory.attestedmemory.net",
                        "independentai.network"):
            assert foreign not in names, foreign

        monkeypatch.setenv("AICOM_ALERT_TLS_NAMES", "one.test, two.test")
        assert alert.tls_names_from_env("https://modelmarket.dev") == ["one.test", "two.test"]

        # Empty switches the check off rather than falling back to the defaults, so an
        # operator who does not want it does not have to fight it.
        monkeypatch.setenv("AICOM_ALERT_TLS_NAMES", "")
        assert alert.tls_names_from_env("https://modelmarket.dev") == []

    def test_the_hub_being_watched_is_always_included(self, monkeypatch):
        monkeypatch.delenv("AICOM_ALERT_TLS_NAMES", raising=False)
        names = alert.tls_names_from_env("https://some-other-hub.example/hub")
        assert "some-other-hub.example" in names


# ── scope: the alexar76 ecosystem, as the owner declared it on 2026-09-24 ─────────────────


class TestScope:
    def test_the_default_is_the_alexar76_ecosystem(self, monkeypatch):
        monkeypatch.delenv("AICOM_ALERT_SCOPE", raising=False)
        scope = alert.Scope.from_env()
        for ours in ("https://modelmarket.dev", "https://uni.modelmarket.dev/sat/khronos",
                     "hub.modelmarket.dev", "https://magic-ai-factory.com", "local",
                     "http://127.0.0.1:9500"):
            assert scope.allows(ours), ours
        for theirs in ("https://independentai.network/hub", "https://charon.independentai.network",
                       "https://hub.attestedmemory.net", "https://emberlinedesk.com",
                       "https://pingblip.com", "http://108.165.32.182:9083",
                       "https://notmodelmarket.dev"):
            assert not scope.allows(theirs), theirs
        assert "independentai.network" in scope.excluded
        assert "notmodelmarket.dev" in scope.excluded  # a suffix is not a subdomain

    def test_star_watches_everything_and_a_list_overrides(self, monkeypatch):
        monkeypatch.setenv("AICOM_ALERT_SCOPE", "*")
        assert alert.Scope.from_env().allows("https://anything.example")
        monkeypatch.setenv("AICOM_ALERT_SCOPE", "Example.org, .other.test")
        scope = alert.Scope.from_env()
        assert scope.allows("https://a.example.org") and scope.allows("https://other.test")
        assert not scope.allows("https://modelmarket.dev")

    def test_a_foreign_peer_does_not_turn_our_hub_red(self, monkeypatch):
        """Our hub not re-crawling somebody else's node is that node's operator's business."""
        monkeypatch.setattr(alert, "_get", _peers_response([
            _peer("GAIA", crawled_h_ago=1, url="https://iot.modelmarket.dev"),
            _peer("Attested Hub", crawled_h_ago=21 * 24, url="https://hub.attestedmemory.net",
                  status="key_mismatch"),
        ]))
        scope = alert.Scope(("modelmarket.dev",))
        checks = {c.name: c for c in alert.probe_federation(
            "https://modelmarket.dev", scope=scope)}
        assert checks["hub_federation_crawl_fresh"].ok
        assert checks["hub_federation_pins_accepted"].ok
        assert "1 outside the watched scope" in checks["hub_federation_peers"].detail
        assert "hub.attestedmemory.net" in scope.excluded

    def test_our_own_frozen_peer_still_fails_under_the_scope(self, monkeypatch):
        monkeypatch.setattr(alert, "_get", _peers_response([
            _peer("KHRONOS", crawled_h_ago=198, url="https://uni.modelmarket.dev/sat/khronos"),
        ]))
        checks = {c.name: c for c in alert.probe_federation(
            "https://uni.modelmarket.dev", label="uni.modelmarket.dev",
            scope=alert.Scope(("modelmarket.dev",)))}
        assert not checks["hub_federation_crawl_fresh@uni.modelmarket.dev"].ok

    def test_collect_neither_probes_nor_discovers_other_ecosystems(self, monkeypatch):
        for probe in ("probe_dns", "probe_hub", "probe_signer", "probe_status_page",
                      "probe_settlement", "probe_paywall", "probe_tls_expiry"):
            monkeypatch.setattr(alert, probe, lambda *a, **k: [])
        probed: list[str] = []
        monkeypatch.setattr(alert, "probe_hub_identity",
                            lambda hub, *a, **k: probed.append(hub) or [])
        monkeypatch.setattr(alert, "_get", _federation_map({
            "https://modelmarket.dev": [
                {"url": "https://hunt.modelmarket.dev", "name": "Hunt"},
                {"url": "https://hub.attestedmemory.net", "name": "Attested"},
            ],
            "https://hunt.modelmarket.dev": [{"url": "https://modelmarket.dev", "name": "Apex",
                                              "last_crawl": "2026-09-01T10:00:00Z"}],
            "https://hub.attestedmemory.net": [{"url": "https://x", "name": "X"}],
            "https://independentai.network/hub": [{"url": "https://x", "name": "X"}],
        }))
        scope = alert.Scope(("modelmarket.dev",))
        names = {c.name for c in alert.collect(
            "full", hub="https://modelmarket.dev", signer="", status_url="", settlement_url="",
            timeout=5.0, federation_hubs=["independent=https://independentai.network/hub"],
            scope=scope)}
        assert "hub_federation_peers@hunt.modelmarket.dev" in names
        assert not any("independent" in n or "attestedmemory" in n for n in names)
        assert "https://hub.attestedmemory.net" not in probed
        assert "https://hunt.modelmarket.dev" in probed

    def test_foreign_canary_failures_do_not_count(self, monkeypatch):
        monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {
            "checked_at": alert._iso(NOW - 3600),
            "checks": [
                {"name": "priced_capability_gated[https://independentai.network/hub]",
                 "ok": False, "critical": True},
                {"name": "peer_alive[https://hub.attestedmemory.net]", "ok": False,
                 "critical": True},
            ]}, ""))
        scope = alert.Scope(("modelmarket.dev",))
        checks = {c.name: c for c in alert.probe_status_page("https://v/s.json", now=NOW,
                                                             scope=scope)}
        assert checks["canary_verdict_ok"].ok
        # ...while one of ours still does.
        monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {
            "checked_at": alert._iso(NOW - 3600),
            "checks": [{"name": "peer_alive[https://iot.modelmarket.dev]", "ok": False,
                        "critical": True}]}, ""))
        checks = {c.name: c for c in alert.probe_status_page("https://v/s.json", now=NOW,
                                                             scope=scope)}
        assert not checks["canary_verdict_ok"].ok

    def test_the_paywall_is_judged_over_our_providers_only(self, monkeypatch):
        import payment_canary
        monkeypatch.setattr(payment_canary, "observe", lambda hub, timeout, **k: {
            "manifest": {"name": "m", "payment_configured": True, "payment_testnet": False,
                         "_priced_providers": ["local", "https://iot.modelmarket.dev",
                                               "https://independentai.network/hub"]},
            "probes": [
                {"status": 402, "body": {}, "capability_id": "a", "source_hub": "local"},
                {"status": 402, "body": {}, "capability_id": "b",
                 "source_hub": "https://iot.modelmarket.dev"},
                {"status": 200, "body": {}, "capability_id": "c",
                 "source_hub": "https://independentai.network/hub"},
            ],
            "mcp_info": {"service": "aimarket-hub-mcp", "trial": "per-caller"},
            "peers": [{"url": "https://hub.attestedmemory.net", "alive": False, "sells": True}],
        })
        checks = {c.name: c for c in alert.probe_paywall(
            "https://modelmarket.dev", 5.0, scope=alert.Scope(("modelmarket.dev",)))}
        assert checks["every_priced_provider_probed"].ok
        assert not any("independentai" in n or "attestedmemory" in n for n in checks)
        assert all(c.ok for c in checks.values() if c.critical)


# ── a redeploy must not be able to undo a fix unnoticed ─────────────────────────────────


def _identity_stub(monkeypatch, *, well_known, credit_status, credit_body=None):
    monkeypatch.setattr(alert, "_get", lambda url, *a, **k: (200, well_known, ""))
    calls = []
    def post(url, payload, timeout, headers=None):
        calls.append((url, payload, headers))
        return credit_status, credit_body, ""
    monkeypatch.setattr(alert, "_post", post)
    return calls


class TestHubIdentity:
    GOOD = {"hub_url": "https://uni.modelmarket.dev",
            "manifest_url": "https://uni.modelmarket.dev/ai-market/v2/manifest",
            "mcp_endpoint": "https://uni.modelmarket.dev/ai-market/mcp"}

    def test_a_healthy_hub_passes_both(self, monkeypatch):
        _identity_stub(monkeypatch, well_known=self.GOOD, credit_status=403)
        checks = {c.name: c for c in alert.probe_hub_identity("https://uni.modelmarket.dev",
                                                              label="uni")}
        assert checks["hub_advertises_public_url@uni"].ok
        assert checks["hub_refuses_published_admin_tokens@uni"].ok
        assert f"all {len(alert.PUBLISHED_ADMIN_TOKENS)}" in \
            checks["hub_refuses_published_admin_tokens@uni"].detail

    def test_advertising_loopback_is_the_uni_regression(self, monkeypatch):
        """What UNI advertised for eight days after the stale script was re-run."""
        _identity_stub(monkeypatch, well_known=dict(
            self.GOOD, manifest_url="http://127.0.0.1:9183/ai-market/v2/manifest"),
            credit_status=403)
        check = {c.name: c for c in alert.probe_hub_identity("https://uni.modelmarket.dev")}[
            "hub_advertises_public_url"]
        assert not check.ok and check.critical and "127.0.0.1" in check.detail

    def test_private_and_plaintext_addresses_are_not_public(self):
        for bad in ("http://modelmarket.dev/x", "https://10.0.0.5/x", "https://localhost/x",
                    "https://[::1]/x", "https://172.17.0.1:9083"):
            assert not alert._publicly_reachable(bad), bad
        assert alert._publicly_reachable("https://uni.modelmarket.dev/ai-market/mcp")

    def test_an_accepted_published_token_pages(self, monkeypatch):
        """Past the token, the amount is not a number: the hub answers 400 and writes nothing."""
        calls = _identity_stub(monkeypatch, well_known=self.GOOD, credit_status=400,
                               credit_body={"detail": "amount_usd must be a number"})
        check = {c.name: c for c in alert.probe_hub_identity("https://uni.modelmarket.dev")}[
            "hub_refuses_published_admin_tokens"]
        assert not check.ok and check.critical and "OPENS" in check.detail
        # The probe itself must be unable to move a cent.
        for url, payload, headers in calls:
            assert url.endswith("/accounts/acct_0000000000000000/credit")
            with pytest.raises(ValueError):
                float(payload["amount_usd"])

    def test_admin_switched_off_is_a_closed_door(self, monkeypatch):
        _identity_stub(monkeypatch, well_known=self.GOOD, credit_status=503, credit_body={
            "detail": "Admin endpoints disabled: AIMARKET_ADMIN_TOKEN not configured"})
        check = {c.name: c for c in alert.probe_hub_identity("https://x.modelmarket.dev")}[
            "hub_refuses_published_admin_tokens"]
        assert check.ok

    def test_a_503_after_the_token_is_an_open_door(self, monkeypatch):
        _identity_stub(monkeypatch, well_known=self.GOOD, credit_status=503,
                       credit_body={"detail": "credit accounts are off on this hub"})
        check = {c.name: c for c in alert.probe_hub_identity("https://x.modelmarket.dev")}[
            "hub_refuses_published_admin_tokens"]
        assert not check.ok

    def test_no_route_is_not_measured_rather_than_passed_or_paged(self, monkeypatch):
        _identity_stub(monkeypatch, well_known=self.GOOD, credit_status=404)
        check = {c.name: c for c in alert.probe_hub_identity("https://x.modelmarket.dev")}[
            "hub_refuses_published_admin_tokens"]
        assert check.ok and not check.critical and "not measured" in check.detail

    def test_the_uni_constant_is_on_the_list(self):
        assert "uni-admin-token-not-a-secret-in-a-bubble" in alert.PUBLISHED_ADMIN_TOKENS
        docs = (ROOT / "docs" / "uni-realm.md").read_text(encoding="utf-8")
        assert "uni-admin-token-not-a-secret-in-a-bubble" in docs  # that is why it is listed


# ── the page a human reads ───────────────────────────────────────────────────────────────


class TestRussianPage:
    def test_a_failure_says_what_broke_why_it_matters_and_the_evidence(self):
        checks = [C("hub_federation_crawl_fresh@uni.modelmarket.dev", False,
                    "stalest peer crawl: KHRONOS Time Series 198.5h ago (threshold 26h)"),
                  C("hub_manifest", True)]
        text = alert.format_message(checks, [checks[0].name], [], False, host="not-my-vps",
                                    hub="https://modelmarket.dev", when="2026-09-24 11:00 UTC",
                                    lang="ru", state=fresh_state(), now=NOW)
        assert "Хаб uni.modelmarket.dev перестал обновлять данные пиров" in text
        assert "Чем грозит:" in text and "Факт: stalest peer crawl: KHRONOS" in text
        assert "not-my-vps" in text and "--dry-run" in text

    def test_a_digest_during_an_outage_says_how_long_it_has_been_open(self):
        state = fresh_state()
        state["checks"]["hub_federation_crawl_fresh@uni"] = {
            "failures": 400, "alerted": True, "since": alert._iso(NOW - 8 * 86400 - 7 * 3600)}
        checks = [C("hub_federation_crawl_fresh@uni", False, "stale"), C("hub_manifest", True)]
        text = alert.format_message(checks, [], [], True, host="h", hub="https://modelmarket.dev",
                                    when="t", lang="ru", state=state,
                                    scope=alert.Scope(("modelmarket.dev",)), now=NOW)
        assert "открыто проблем: 1" in text
        assert "уже 8 сут 7 ч" in text
        assert "всё в порядке" not in text
        assert "Следующая сводка" in text and "Наблюдаю: modelmarket.dev" in text

    def test_a_recovery_says_how_long_it_lasted(self):
        state = fresh_state()
        for i in range(2):
            alert.decide([C("hub_manifest", False, "down")], state, flap=2, heartbeat_hours=24,
                         now=NOW + i * 600)
        _, fixed, _ = alert.decide([C("hub_manifest", True)], state, flap=2, heartbeat_hours=24,
                                   now=NOW + 3 * 3600)
        text = alert.format_message([C("hub_manifest", True)], [], fixed, False, host="h",
                                    hub="https://modelmarket.dev", when="t", lang="ru",
                                    state=state, now=NOW + 3 * 3600)
        assert "починилось" in text and "Хаб modelmarket.dev снова отдаёт каталог" in text
        assert "было сломано 3 ч" in text

    def test_every_check_this_file_can_emit_has_words(self):
        """A new probe without wording would reach the owner as a bare identifier."""
        src = Path(alert.__file__).read_text(encoding="utf-8")
        emitted = set(re.findall(r'Check\(\s*f?"([a-z_]+)', src))
        import payment_canary
        emitted |= set(re.findall(r'(?:Check\(\s*|name = )f?"([a-z_]+)',
                                  Path(payment_canary.__file__).read_text(encoding="utf-8")))
        emitted.discard("x")
        for lang, table in alert._WORDING.items():
            missing = sorted(n for n in emitted if n not in table)
            assert not missing, (lang, missing)
        assert set(alert._PHRASES["en"]) == set(alert._PHRASES["ru"])

    def test_a_failing_channel_is_reported_by_the_one_that_works(self):
        delivery = {"telegram": {"ok": True, "at": "2026-09-24T10:00:00Z"},
                    "email": {"ok": False, "at": "2026-09-24T10:00:00Z",
                              "error": "SMTPAuthenticationError: 535",
                              "failing_since": "2026-09-23T08:00:00Z"}}
        checks = [C("hub_manifest", False, "down")]
        text = alert.format_message(checks, ["hub_manifest"], [], False, host="h",
                                    hub="https://modelmarket.dev", when="t", lang="ru",
                                    state=fresh_state(), delivery=delivery, now=NOW)
        assert "почта ✗" in text and "535" in text and "2026-09-23" in text

    def test_the_russian_page_fits_telegram(self):
        checks = [C(f"peer_alive[https://s{i}.modelmarket.dev]", False, "x" * 300)
                  for i in range(40)]
        text = alert.format_message(checks, [c.name for c in checks], [], False, host="h",
                                    hub="https://x", when="t", lang="ru", state=fresh_state(),
                                    now=NOW)
        assert len(text) < 4000


# ── e-mail ───────────────────────────────────────────────────────────────────────────────


class FakeSMTP:
    instances: list["FakeSMTP"] = []

    def __init__(self, host, port, timeout=None, context=None):
        self.host, self.port, self.events, self.sent = host, port, [], []
        FakeSMTP.instances.append(self)

    def starttls(self, context=None):
        self.events.append("starttls")

    def login(self, user, password):
        self.events.append(("login", user))

    def send_message(self, msg):
        self.sent.append(msg)
        return {}

    def quit(self):
        self.events.append("quit")

    def close(self):
        self.events.append("close")


class TestEmail:
    CFG = {"host": "smtp.example", "port": 587, "user": "bot@example.org",
           "password": "pw", "from": "bot@example.org", "to": ["owner@example.org"]}

    def test_starttls_comes_before_the_password(self, monkeypatch):
        FakeSMTP.instances.clear()
        monkeypatch.setattr(alert.smtplib, "SMTP", FakeSMTP)
        ok, info = alert.send_email(self.CFG, "🔴 alexar76: сломалось — 1\nтело")
        assert ok, info
        server = FakeSMTP.instances[0]
        assert server.events[:2] == ["starttls", ("login", "bot@example.org")]
        msg = server.sent[0]
        assert msg["Subject"] == "🔴 alexar76: сломалось — 1"
        assert msg["To"] == "owner@example.org"
        assert "тело" in msg.get_content()

    def test_port_465_is_implicit_tls(self, monkeypatch):
        FakeSMTP.instances.clear()
        monkeypatch.setattr(alert.smtplib, "SMTP_SSL", FakeSMTP)
        def forbidden(*a, **k):
            raise AssertionError("plain SMTP must not be used on 465")
        monkeypatch.setattr(alert.smtplib, "SMTP", forbidden)
        ok, _ = alert.send_email(dict(self.CFG, port=465), "subject\nbody")
        assert ok and "starttls" not in FakeSMTP.instances[0].events

    def test_a_refused_starttls_sends_nothing_and_never_raises(self, monkeypatch):
        class NoTLS(FakeSMTP):
            def starttls(self, context=None):
                raise alert.smtplib.SMTPNotSupportedError("STARTTLS extension not supported")
        FakeSMTP.instances.clear()
        monkeypatch.setattr(alert.smtplib, "SMTP", NoTLS)
        ok, info = alert.send_email(self.CFG, "s\nb")
        assert not ok and "STARTTLS" in info
        assert not FakeSMTP.instances[0].sent
        assert ("login", "bot@example.org") not in FakeSMTP.instances[0].events

    def test_email_is_off_until_both_recipient_and_server_are_set(self, monkeypatch):
        assert alert.email_config_from_env() is None
        monkeypatch.setenv("AICOM_ALERT_EMAIL_TO", "owner@example.org")
        assert alert.email_config_from_env() is None
        monkeypatch.setenv("AICOM_ALERT_SMTP_HOST", "smtp.example")
        monkeypatch.setenv("AICOM_ALERT_SMTP_USER", "bot@example.org")
        cfg = alert.email_config_from_env()
        assert cfg["port"] == 587 and cfg["from"] == "bot@example.org"

    def test_the_password_is_never_a_command_line_argument(self):
        src = (ROOT / "scripts" / "ecosystem_alert.py").read_text(encoding="utf-8")
        assert "--password" not in src and "--smtp" not in src


class TestDelivery:
    def _run(self, monkeypatch, tmp_path, *, telegram_ok, email_ok, checks=None):
        monkeypatch.setattr(alert, "collect",
                            lambda *a, **k: checks or [C("hub_manifest", True, "ok")])
        sent = {"telegram": [], "email": []}
        monkeypatch.setattr(alert, "send_telegram", lambda t, c, text, **k: (
            sent["telegram"].append(text) or (telegram_ok, "1" if telegram_ok else "HTTP 502")))
        monkeypatch.setattr(alert, "send_email", lambda cfg, text, **k: (
            sent["email"].append(text) or (email_ok, "sent" if email_ok else "SMTP 535")))
        monkeypatch.setenv("AICOM_ALERT_TELEGRAM_TOKEN", "123:abc")
        monkeypatch.setenv("AICOM_ALERT_TELEGRAM_CHAT", "42")
        monkeypatch.setenv("AICOM_ALERT_EMAIL_TO", "owner@example.org")
        monkeypatch.setenv("AICOM_ALERT_SMTP_HOST", "smtp.example")
        state = tmp_path / "state.json"
        rc = alert.main(["--state", str(state)])
        return rc, sent, json.loads(state.read_text())

    def test_both_channels_get_the_same_message(self, monkeypatch, tmp_path):
        rc, sent, state = self._run(monkeypatch, tmp_path, telegram_ok=True, email_ok=True)
        assert rc == 0 and len(sent["telegram"]) == 1 and sent["telegram"] == sent["email"]
        assert state["delivery"]["email"]["ok"] and state["delivery"]["telegram"]["ok"]

    def test_one_channel_down_still_counts_as_told_and_is_remembered(self, monkeypatch, tmp_path):
        rc, _, state = self._run(monkeypatch, tmp_path, telegram_ok=True, email_ok=False)
        assert state["last_heartbeat"]  # the human was reached, the digest is done
        assert state["delivery"]["email"]["ok"] is False
        assert state["delivery"]["email"]["error"] == "SMTP 535"

    def test_every_channel_down_means_nobody_was_told(self, monkeypatch, tmp_path):
        rc, _, state = self._run(monkeypatch, tmp_path, telegram_ok=False, email_ok=False)
        assert rc == 1
        assert state["last_heartbeat"] == ""  # so the next run tries again

    def test_failing_since_survives_repeated_failures(self):
        state = fresh_state()
        chans = [("email", lambda text: (False, "down"))]
        alert.deliver(chans, "x", state, NOW)
        alert.deliver(chans, "x", state, NOW + 3600)
        assert state["delivery"]["email"]["failing_since"] == alert._iso(NOW)
        alert.deliver([("email", lambda text: (True, "sent"))], "x", state, NOW + 7200)
        assert state["delivery"]["email"] == {"ok": True, "at": alert._iso(NOW + 7200)}


def test_the_canary_contacts_nothing_outside_the_scope(monkeypatch):
    """Discarding a result is not the same as not asking: every hourly probe of somebody
    else's service landed in their logs."""
    import payment_canary
    asked: list[str] = []
    def fake_get(url, timeout):
        asked.append(url)
        if url.endswith("/ai-market/v2/prices"):
            return 200, {"prices": [
                {"price_usd": 0.01, "capability_id": "a", "product_id": "p",
                 "source_hub": "https://iot.modelmarket.dev"},
                {"price_usd": 0.01, "capability_id": "b", "product_id": "p",
                 "source_hub": "https://independentai.network/hub"},
            ]}
        if url.endswith("/federation/peers"):
            return 200, {"peers": [{"url": "https://iot.modelmarket.dev"},
                                   {"url": "https://hub.attestedmemory.net"}]}
        return 200, {}
    posted: list[dict] = []
    monkeypatch.setattr(payment_canary, "_get", fake_get)
    monkeypatch.setattr(payment_canary, "_post",
                        lambda url, body, timeout: posted.append(body) or (402, {}))
    peered: list[str] = []
    monkeypatch.setattr(payment_canary, "probe_peer",
                        lambda entry, *a, **k: peered.append(entry["url"]) or dict(entry, alive=True))
    scope = alert.Scope(("modelmarket.dev",))
    seen = payment_canary.observe("https://modelmarket.dev", 5.0, allow=scope.allows)
    assert [b.get("source_hub") for b in posted] == ["https://iot.modelmarket.dev"]
    assert peered == ["https://iot.modelmarket.dev"]
    assert seen["manifest"] is None or "independentai" not in str(
        seen["manifest"].get("_priced_providers"))



class TestEnglishPageIsTheDefault:
    """The owner asked for English (2026-09-24); the plain-language shape is the same."""

    def test_default_language_is_english(self, monkeypatch, tmp_path):
        monkeypatch.delenv("AICOM_ALERT_LANG", raising=False)
        monkeypatch.setattr(alert, "collect", lambda *a, **k: [C("hub_manifest", True, "ok")])
        sent = []
        monkeypatch.setattr(alert, "send_telegram",
                            lambda token, chat, text, **k: (sent.append(text) or (True, "1")))
        monkeypatch.setenv("AICOM_ALERT_TELEGRAM_TOKEN", "123:abc")
        monkeypatch.setenv("AICOM_ALERT_TELEGRAM_CHAT", "42")
        alert.main(["--state", str(tmp_path / "s.json")])
        assert sent and "daily digest — all good" in sent[0] and "Next digest in" in sent[0]

    def test_a_failure_in_english(self):
        checks = [C("hub_federation_crawl_fresh@uni.modelmarket.dev", False,
                    "stalest peer crawl: KHRONOS Time Series 198.5h ago (threshold 26h)")]
        text = alert.format_message(checks, [checks[0].name], [], False, host="not-my-vps",
                                    hub="https://modelmarket.dev", when="t",
                                    state=fresh_state(), now=NOW)
        assert text.startswith("\U0001F534 alexar76: 1 broken")
        assert "✖ Hub uni.modelmarket.dev stopped refreshing its peers" in text
        assert "Impact: its catalogue shows stale capabilities and prices" in text
        assert "Evidence: stalest peer crawl: KHRONOS" in text

    def test_an_english_digest_during_an_outage(self):
        state = fresh_state()
        state["checks"]["hub_federation_crawl_fresh@uni"] = {
            "failures": 400, "alerted": True, "since": alert._iso(NOW - 8 * 86400 - 7 * 3600)}
        scope = alert.Scope(("modelmarket.dev",))
        scope.allows("https://hub.attestedmemory.net")
        checks = [C("hub_federation_crawl_fresh@uni", False, "stale"), C("hub_manifest", True)]
        text = alert.format_message(checks, [], [], True, host="h", hub="https://modelmarket.dev",
                                    when="t", state=state, scope=scope, now=NOW)
        assert "daily digest — 1 open" in text and "open for 8d 7h" in text
        assert "Not watched (other ecosystems, owner's decision): hub.attestedmemory.net" in text
        assert "Delivery: Telegram — no sends yet · e-mail — not configured" in text

    def test_an_english_recovery_says_how_long_it_lasted(self):
        state = fresh_state()
        for i in range(2):
            alert.decide([C("signer_ready", False)], state, flap=2, heartbeat_hours=24,
                         now=NOW + i * 600)
        _, fixed, _ = alert.decide([C("signer_ready", True)], state, flap=2,
                                   heartbeat_hours=24, now=NOW + 26 * 3600)
        text = alert.format_message([C("signer_ready", True)], [], fixed, False, host="h",
                                    hub="https://x", when="t", state=state, now=NOW + 26 * 3600)
        assert "✔ The escrow signer is ready again (was broken for 26h)" in text

    def test_an_unknown_language_falls_back_to_english(self):
        text = alert.format_message([C("hub_manifest", True)], [], [], True, host="h",
                                    hub="https://x", when="t", lang="de", now=NOW)
        assert "all good" in text


def _journey(age_h: float, failed: tuple[str, ...] = ()) -> dict:
    ts = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - age_h * 3600))
    names = ("well_known_contracts", "offer_found", "invoke_paid", "debit_on_chain", "refund_on_settle")
    return {"checked_at": ts, "ok": not failed,
            "checks": [{"name": n, "ok": n not in failed, "critical": True} for n in names]}


def test_a_fresh_green_journey_is_quiet(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _journey(1), ""))
    assert all(c.ok for c in alert.probe_journey("https://x/uni-journey.json"))


def test_a_broken_step_names_itself(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _journey(1, ("well_known_contracts",)), ""))
    bad = [c for c in alert.probe_journey("https://x/uni-journey.json") if not c.ok]
    assert [c.name for c in bad] == ["uni_journey_ok"] and "well_known_contracts" in bad[0].detail


def test_a_journey_that_stopped_running_is_stale(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _journey(20), ""))
    assert not {c.name: c.ok for c in alert.probe_journey("https://x/uni-journey.json")}["uni_journey_fresh"]


def test_the_daily_record_of_websites_is_watched(monkeypatch):
    now = 1_798_300_000.0
    ended = lambda h: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - h * 3600))  # noqa: E731
    for hours, read, ok in ((3, 700, True), (31, 640, True), (33, 700, False), (3, 600, False), (3, 0, False)):
        body = {"day": {"date": "2026-12-26", "endedAt": ended(hours), "listed": 700, "read": read}}
        monkeypatch.setattr(alert, "_get", lambda *a, _b=body, **k: (200, _b, ""))
        assert [c.ok for c in alert.probe_histor_web("https://x", now=now)] == [ok], (hours, read)
    for answer in ((404, None, ""), (200, {}, ""), (200, {"day": {"endedAt": ended(1)}}, ""), (0, None, "timeout")):
        monkeypatch.setattr(alert, "_get", lambda *a, _a=answer, **k: _a)
        assert [c.ok for c in alert.probe_histor_web("https://x", now=now)] == [False]


def test_histor_answers_keep_the_scraperwatch_record(monkeypatch):
    record = {"provider": "ScraperWatch", "sourceSha256": alert.HISTOR_EVIDENCE_SOURCE, "total": 1}
    asked = []

    def answer(body):
        def post(url, payload, timeout, **_):
            asked.append(payload)
            return body
        return post

    monkeypatch.setattr(alert, "_post", answer((200, {"verdict": "unknown", "externalEvidence": record}, "")))
    assert [c.ok for c in alert.probe_histor_evidence("https://x")] == [True]
    assert asked[-1] == alert.HISTOR_EVIDENCE_QUESTION
    for bad in ((200, {"verdict": "unknown"}, ""),  # route back on the main process: 200, no record
                (200, {"externalEvidence": {**record, "sourceSha256": "0" * 64}}, ""),
                (200, {"externalEvidence": {**record, "total": 0}}, ""),
                (200, {"externalEvidence": {**record, "total": "1"}}, ""),
                (200, {"externalEvidence": {**record, "provider": "other"}}, ""),
                (502, None, "HTTP 502"), (0, None, "timeout"), (200, None, "")):
        monkeypatch.setattr(alert, "_post", answer(bad))
        checks = alert.probe_histor_evidence("https://x")
        assert [(c.name, c.ok) for c in checks] == [("histor_external_evidence", False)], bad
    assert "histor_external_evidence" in alert._EN and "histor_external_evidence" in alert._RU


def _uni_health(ready: bool, lottery: str = "0xdc64a140aa3e981100a9beca4e685f962f0cf6c9") -> dict:
    return {"status": "ok", "mode": "universe", "blockchain_ready": ready,
            "contracts": {"evm_lottery": lottery}}


def test_a_live_uni_demo_chain_is_quiet(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _uni_health(True), ""))
    assert all(c.ok for c in alert.probe_uni_demo_chain("https://x/api/health"))


@pytest.mark.parametrize("body", [_uni_health(False), _uni_health(True, lottery="")])
def test_a_dead_uni_demo_chain_pages(monkeypatch, body):
    """2026-10-03: down 14 hours behind 42 green checks — nothing read it."""
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, body, ""))
    assert [c.name for c in alert.probe_uni_demo_chain("https://x/api/health") if not c.ok] == ["uni_demo_chain_up"]


def test_an_unreachable_uni_monitor_pages(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (502, None, "bad gateway"))
    assert not alert.probe_uni_demo_chain("https://x/api/health")[0].ok


def test_the_uni_demo_chain_check_has_both_languages():
    assert "uni_demo_chain_up" in alert._EN and "uni_demo_chain_up" in alert._RU
    assert "uni_lottery_rounds" in alert._EN and "uni_lottery_rounds" in alert._RU


def test_a_lottery_address_that_is_another_contract_pages(monkeypatch):
    """2026-11-14: the saved lottery was the NFT; "lottery set" stayed green for two weeks."""
    body = _uni_health(True, lottery="0x9fe46736679d2d9a65f0992f2272de9f3c7fa6e0")
    body["contracts"]["evm_nft"] = "0x9FE46736679D2D9A65F0992F2272DE9F3C7FA6E0"
    body["lottery_feed"] = {"fresh": True, "age_s": 3.0, "round": 5}
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, body, ""))
    bad = {c.name: c.detail for c in alert.probe_uni_demo_chain("https://x/api/health") if not c.ok}
    assert list(bad) == ["uni_lottery_rounds"] and "evm_nft" in bad["uni_lottery_rounds"]


@pytest.mark.parametrize("feed,ok", [
    ({"fresh": True, "age_s": 4.2, "round": 13}, True),
    ({"fresh": False, "age_s": 600.0, "round": 13}, True),        # a restart, not a stop
    ({"fresh": False, "age_s": 3 * 3600.0, "round": 13}, False),  # rounds stopped
    ({"fresh": False, "age_s": None, "round": None}, False),      # nothing since the monitor started
])
def test_lottery_rounds_follow_the_relayer_feed(monkeypatch, feed, ok):
    body = _uni_health(True)
    body["lottery_feed"] = feed
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, body, ""))
    got = {c.name: c.ok for c in alert.probe_uni_demo_chain("https://x/api/health")}
    assert got == {"uni_demo_chain_up": True, "uni_lottery_rounds": ok}


def test_a_monitor_without_the_feed_field_adds_no_lottery_check(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _uni_health(True), ""))
    assert [c.name for c in alert.probe_uni_demo_chain("https://x/api/health")] == ["uni_demo_chain_up"]



def _wk_with_watch(watch: dict) -> dict:
    return {"payment_rails": {"credits": {"topup": {"enabled": True, "deposit_watch": watch}}}}


def test_a_watched_top_up_wallet_with_nothing_waiting_is_quiet(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _wk_with_watch(
        {"enabled": True, "wallet": "0xdb74", "interval_s": 60, "unattributed_deposits": 0}), ""))
    assert all(c.ok for c in alert.probe_deposit_watch(["https://hub.x"]))


def test_money_nobody_claims_pages(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _wk_with_watch(
        {"enabled": True, "wallet": "0xdb74", "interval_s": 60, "unattributed_deposits": 2}), ""))
    bad = [c.name for c in alert.probe_deposit_watch(["https://hub.x"]) if not c.ok]
    assert bad == ["deposits_unattributed[https://hub.x]"]


def test_a_hub_that_stopped_watching_pages(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _wk_with_watch(
        {"enabled": False, "reason": "plain transfers are not watched"}), ""))
    bad = [c.name for c in alert.probe_deposit_watch(["https://hub.x"]) if not c.ok]
    assert bad == ["deposit_watch_on[https://hub.x]"]


def test_the_deposit_checks_have_both_languages():
    for key in ("deposit_watch_on", "deposits_unattributed"):
        assert key in alert._EN and key in alert._RU


def test_a_watcher_that_stopped_reading_its_wallet_pages(monkeypatch):
    """3.15.11's watcher could wedge while its well-known still said enabled: the probe now reads
    when the wallet was last scanned."""
    now = 1_800_000_000.0
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _wk_with_watch(
        {"enabled": True, "wallet": "0xdb74", "interval_s": 60, "unattributed_deposits": 0,
         "last_scan_at": now - 3600}), ""))
    checks = {c.name: c for c in alert.probe_deposit_watch(["https://hub.x"], now=now)}
    assert not checks["deposit_watch_on[https://hub.x]"].ok
    assert "60 min ago" in checks["deposit_watch_on[https://hub.x]"].detail


def test_a_scope_still_filters_the_probe_when_one_is_passed(monkeypatch):
    """Independent and Attested are separate ecosystems (the owner, 2026-09-24 and 2026-10-04)."""
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (_ for _ in ()).throw(AssertionError("probed")))
    scope = alert.Scope(("modelmarket.dev",))
    assert alert.probe_deposit_watch(["https://independentai.network/hub"], scope=scope) == []
    assert "independentai.network" in scope.excluded


def test_deposit_hubs_named_by_the_owner_are_watched_outside_the_scope(monkeypatch):
    """2026-10-08..21 the Independent node's watcher read nothing while the scope kept this probe away
    from it; on 2026-10-22 the owner named Attested and Independent in AICOM_ALERT_DEPOSIT_HUBS."""
    seen = []
    monkeypatch.setattr(alert, "probe_deposit_watch",
                        lambda hubs, timeout=20.0, scope=None, now=None: seen.append((list(hubs), scope)) or [])
    for name in ("probe_credit_rail", "probe_dns", "probe_tls_expiry", "probe_hub", "probe_federation",
                 "probe_status_page", "probe_security_posture", "probe_settlement"):
        monkeypatch.setattr(alert, name, lambda *a, **k: [])
    hubs = ["https://hub.attestedmemory.net", "https://independentai.network/hub"]
    alert.collect("quick", hub="https://modelmarket.dev", signer="", status_url="", settlement_url="",
                  timeout=5, sellers=[], federation_hubs=[], extra_settlements=[], uptime=[],
                  scope=alert.Scope(("modelmarket.dev",)), deposit_hubs=hubs)
    assert seen == [(hubs, None)]


def test_no_hub_is_declared_watching_by_default():
    assert alert.DEFAULT_DEPOSIT_HUBS == ""


def test_a_deposit_page_names_the_hub_it_is_about():
    assert alert._check_target("deposit_watch_on[https://hub.example.net/hub]") == "https://hub.example.net/hub"


# ── off-host backups ─────────────────────────────────────────────────────────────────────

def _backup_status(now: float, **over) -> dict:
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    doc = {"generated_at": iso(now - 300), "free_gb": 80.0,
           "repos": {"factory-vps": {"last_commit": iso(now - 6 * 3600), "size_mb": 800},
                     "indep": {"last_commit": iso(now - 7 * 3600), "size_mb": 100}},
           "own": {"label": "pingblip", "finished_at": iso(now - 5 * 3600), "ok": True, "errors": []}}
    doc.update(over)
    return doc


def test_fresh_backups_everywhere_are_quiet(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _backup_status(NOW), ""))
    checks = alert.probe_backups("https://r/status.json", now=NOW)
    assert all(c.ok for c in checks)
    assert {c.name for c in checks} == {"backup_status_published", "backup_fresh[factory-vps]",
                                        "backup_fresh[indep]", "backup_fresh[pingblip]",
                                        "backup_last_run[pingblip]", "backup_receiver_disk"}


def test_a_backup_that_stopped_arriving_pages_by_name(monkeypatch):
    doc = _backup_status(NOW)
    doc["repos"]["indep"]["last_commit"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 50 * 3600))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, doc, ""))
    bad = {c.name: c for c in alert.probe_backups("https://r", now=NOW) if not c.ok}
    assert list(bad) == ["backup_fresh[indep]"] and bad["backup_fresh[indep]"].critical
    assert "50.0h" in bad["backup_fresh[indep]"].detail


def test_a_host_whose_repository_vanished_is_not_silently_skipped(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _backup_status(NOW), ""))
    bad = [c.name for c in alert.probe_backups("https://r", ["factory-vps", "attested"], now=NOW)
           if not c.ok]
    assert bad == ["backup_fresh[attested]"]


def test_a_repository_that_never_received_a_backup_pages(monkeypatch):
    doc = _backup_status(NOW)
    doc["repos"]["indep"]["last_commit"] = None
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, doc, ""))
    bad = {c.name: c.detail for c in alert.probe_backups("https://r", now=NOW) if not c.ok}
    assert bad == {"backup_fresh[indep]": "never"}


def test_the_receivers_own_failed_backup_says_why(monkeypatch):
    doc = _backup_status(NOW)
    doc["own"] = {"label": "pingblip", "finished_at": doc["generated_at"], "ok": False,
                  "errors": ["pg_dumpall in pingblip-postgres-1 failed"]}
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, doc, ""))
    bad = {c.name: c.detail for c in alert.probe_backups("https://r", now=NOW) if not c.ok}
    assert "pg_dumpall" in bad["backup_fresh[pingblip]"]


def test_a_failed_run_pages_at_once_while_an_older_commit_is_still_fresh(monkeypatch):
    """2026-12-05: HISTOR's backup failed at 03:43 (receiver quota); its last commit on attested was 24 h old,
    so backup_fresh stayed green for six more hours. The host's own report says the latest run failed."""
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    receiver = _backup_status(NOW)
    receiver["repos"]["histor-vps"] = {"last_commit": iso(NOW - 24 * 3600), "size_mb": 42000}
    host = {"generated_at": iso(NOW - 120), "free_gb": 30.0, "repos": {},
            "own": {"label": "histor-vps", "finished_at": iso(NOW - 6 * 3600), "ok": False,
                    "errors": ["Borg archive failed (rc 2): The storage quota (45.00 GB) has been exceeded"]}}
    monkeypatch.setattr(alert, "_get", lambda url, *a, **k: (200, receiver if "attested" in url else host, ""))
    checks = {c.name: c for c in alert.probe_backups("https://attested/s.json,https://histor/s.json", now=NOW)}
    assert checks["backup_fresh[histor-vps]"].ok          # the commit is still inside the 30 h window
    bad = checks["backup_last_run[histor-vps]"]
    assert not bad.ok and bad.critical and "storage quota" in bad.detail
    # A later night that succeeds closes it, whichever receiver reports the commit.
    receiver["repos"]["histor-vps"]["last_commit"] = iso(NOW - 3600)
    checks = {c.name: c for c in alert.probe_backups("https://attested/s.json,https://histor/s.json", now=NOW)}
    assert checks["backup_last_run[histor-vps]"].ok and "newer backup" in checks["backup_last_run[histor-vps]"].detail


def test_backup_last_run_has_words_in_both_languages():
    fail, back, impact = alert._describe("backup_last_run[histor-vps]", "https://modelmarket.dev")
    assert fail == "the last backup run of histor-vps failed" and impact
    assert alert._describe("backup_last_run[histor-vps]", "https://modelmarket.dev", "ru")[0] == "последний бэкап histor-vps упал"


def test_a_dead_status_timer_is_one_failure_not_a_wall_of_stale_hosts(monkeypatch):
    doc = _backup_status(NOW, generated_at=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 3 * 3600)))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, doc, ""))
    checks = alert.probe_backups("https://r", now=NOW)
    assert [(c.name, c.ok) for c in checks] == [("backup_status_published", False)]


def test_an_unreachable_receiver_is_reported(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (403, None, "HTTP 403"))
    checks = alert.probe_backups("https://r", now=NOW)
    assert [(c.name, c.ok) for c in checks] == [("backup_status_published", False)]


def test_a_full_receiver_pages(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _backup_status(NOW, free_gb=4.2), ""))
    bad = [c.name for c in alert.probe_backups("https://r", now=NOW) if not c.ok]
    assert bad == ["backup_receiver_disk"]


def _two_receivers(monkeypatch, second):
    """PingBlip keeps most repositories; competing-lab keeps admin-vps (since 2026-11-10)."""
    def get(url, *a, **k):
        if "competing" in url:
            return second
        return (200, _backup_status(NOW), "")
    monkeypatch.setattr(alert, "_get", get)


def test_a_backup_kept_on_a_second_receiver_counts_as_fresh(monkeypatch):
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    second = _backup_status(NOW, repos={"admin-vps": {"last_commit": iso(NOW - 3 * 3600), "size_mb": 35000}},
                            own={"label": "competing-lab", "finished_at": iso(NOW - 4 * 3600), "ok": True, "errors": []})
    _two_receivers(monkeypatch, (200, second, ""))
    checks = alert.probe_backups("https://pingblip/s.json,https://competing-lab.example/s.json",
                                 ["factory-vps", "indep", "admin-vps", "competing-lab"], now=NOW)
    assert all(c.ok for c in checks), [c for c in checks if not c.ok]
    names = {c.name for c in checks}
    assert {"backup_status_published", "backup_status_published[competing-lab.example]",
            "backup_receiver_disk", "backup_receiver_disk[competing-lab.example]",
            "backup_fresh[admin-vps]"} <= names


def test_an_unreadable_second_receiver_pages_itself_but_calls_nothing_missing(monkeypatch):
    _two_receivers(monkeypatch, (502, None, "bad gateway"))
    bad = [c.name for c in alert.probe_backups("https://pingblip/s.json,https://competing-lab.example/s.json",
                                               ["factory-vps", "admin-vps"], now=NOW) if not c.ok]
    assert bad == ["backup_status_published[competing-lab.example]"]


def test_the_newest_commit_wins_when_two_receivers_report_a_label(monkeypatch):
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    second = _backup_status(NOW, repos={"indep": {"last_commit": iso(NOW - 60 * 3600), "size_mb": 100}})
    _two_receivers(monkeypatch, (200, second, ""))
    bad = [c.name for c in alert.probe_backups("https://pingblip/s.json,https://competing-lab.example/s.json",
                                               now=NOW) if not c.ok]
    assert bad == []


def test_a_repository_on_two_receivers_while_it_moves_is_checked_once(monkeypatch):
    iso = lambda t: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
    second = _backup_status(NOW, repos={"factory-vps": {"last_commit": iso(NOW - 3600), "size_mb": 90,
                                                        "size_mb_peak_7d": 90}})
    _two_receivers(monkeypatch, (200, second, ""))
    first = _backup_status(NOW)
    first["repos"]["factory-vps"]["size_mb_peak_7d"] = 800
    monkeypatch.setattr(alert, "_get", lambda url, *a, **k: (200, second, "") if "competing" in url else (200, first, ""))
    names = [c.name for c in alert.probe_backups("https://pingblip/s.json,https://competing-lab.example/s.json", now=NOW)]
    assert names.count("backup_not_shrunk[factory-vps]") == 1


def test_the_backup_checks_have_both_languages():
    for key in ("backup_status_published", "backup_fresh", "backup_receiver_disk"):
        assert key in alert._EN and key in alert._RU
    assert alert._describe("backup_fresh[factory-vps]", "https://x", "ru")[0] == "ночной бэкап factory-vps не пришёл"


def test_backups_are_probed_only_when_a_receiver_is_configured(monkeypatch):
    for name in ("probe_credit_rail", "probe_dns", "probe_tls_expiry", "probe_hub", "probe_federation",
                 "probe_status_page", "probe_settlement"):
        monkeypatch.setattr(alert, name, lambda *a, **k: [])
    called = []
    monkeypatch.setattr(alert, "probe_backups", lambda *a, **k: called.append(a) or [])
    alert.collect("quick", hub="https://x", signer="", status_url="", settlement_url="", timeout=5,
                  sellers=[], federation_hubs=[])
    assert called == []
    alert.collect("quick", hub="https://x", signer="", status_url="", settlement_url="", timeout=5,
                  sellers=[], federation_hubs=[], backup_url="https://r", backup_hosts=["indep"])
    assert called == [("https://r", ["indep"], 5)]


# ── Post-quantum verification: a hub that cannot read hybrid peers ─────────────────────

def _federation_with_health(health: dict):
    def fake_get(url, *a, **k):
        if url.endswith("/ai-market/v2/health"):
            return 200, health, ""
        return 200, {"peers": [_peer("atlas")]}, ""
    return fake_get


def test_a_hub_that_cannot_verify_pq_pages(monkeypatch):
    monkeypatch.setattr(alert, "_get", _federation_with_health(
        {"status": "degraded", "pqc_can_verify": False}))
    check = _by_name(alert.probe_federation("https://hub.example", label="lab"))["hub_pq_verify@lab"]
    assert not check.ok and check.critical
    assert "aimarket-hub[pqc]" in check.detail


def test_a_hub_that_verifies_pq_passes(monkeypatch):
    monkeypatch.setattr(alert, "_get", _federation_with_health({"status": "ok", "pqc_can_verify": True}))
    assert _by_name(alert.probe_federation("https://hub.example"))["hub_pq_verify"].ok


def test_an_older_hub_without_the_field_is_not_judged(monkeypatch):
    monkeypatch.setattr(alert, "_get", _federation_with_health({"status": "ok", "pqc_ready": True}))
    assert "hub_pq_verify" not in _by_name(alert.probe_federation("https://hub.example"))


def test_the_pq_check_is_worded_in_both_languages():
    for lang in ("en", "ru"):
        fail, back, impact = alert._describe("hub_pq_verify@lab", "https://hub.example", lang)
        assert "hub_pq_verify" not in fail and impact


def test_a_received_backup_that_shrank_pages(monkeypatch):
    """Received repos are append-only and no longer compacted automatically: they only
    grow. A drop means segments were compacted away — after a mass delete, the moment the
    loss became final."""
    doc = _backup_status(NOW)
    doc["repos"]["factory-vps"].update(size_mb=300, size_mb_peak_7d=1000)
    doc["repos"]["indep"].update(size_mb=100, size_mb_peak_7d=104)
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, doc, ""))
    bad = [c.name for c in alert.probe_backups("https://r", now=NOW) if not c.ok]
    assert bad == ["backup_not_shrunk[factory-vps]"]


def _fleet_export(now, *, disk=None, age_h=0.5):
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - age_h * 3600))
    quiet = {"server": "factory-vps", "observed_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now - 1800)),
             "findings": [{"severity": "medium", "title": "Memory usage elevated", "detail": "RAM 81% used"}]}
    watched = {"server": "admin-vps", "observed_at": stamp, "findings": disk or []}
    return {"documents": [quiet, watched], "count": 2}


def test_a_filling_disk_pages_by_host_and_says_where(monkeypatch):
    seen = {}

    def get(url, timeout, headers=None):
        seen.update(headers or {})
        return 200, _fleet_export(NOW, disk=[{"severity": "critical", "title": "Disk almost full (/)",
                                              "detail": "/dev/vda1 at 99% on /"}]), ""

    monkeypatch.setattr(alert, "_get", get)
    checks = {c.name: c for c in alert.probe_fleet("https://s/security/export", "tok", now=NOW)}
    assert seen == {"X-Skopos-Export-Token": "tok"}
    assert not checks["host_disk[admin-vps]"].ok and "99% on /" in checks["host_disk[admin-vps]"].detail
    assert checks["host_disk[factory-vps]"].ok, "memory findings are not disk findings"
    assert all(checks[f"host_reporting[{h}]"].ok for h in ("admin-vps", "factory-vps"))


def test_a_host_that_stopped_reporting_pages_and_a_dead_export_is_one_check(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _fleet_export(NOW, age_h=5), ""))
    bad = {c.name: c.detail for c in alert.probe_fleet("https://s", "tok", now=NOW) if not c.ok}
    assert bad == {"host_reporting[admin-vps]": "last report 5.0h ago"}
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (403, None, "HTTP 403"))
    assert [(c.name, c.ok) for c in alert.probe_fleet("https://s", "tok", now=NOW)] == [("fleet_status_published", False)]


def test_expected_host_missing_from_both_fleet_lists_pages(monkeypatch):
    report = _fleet_export(NOW)
    report["agents"] = []
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, report, ""))
    checks = alert.probe_fleet("https://s", "tok", now=NOW,
                               expected_hosts=["admin-vps", "factory-vps", "histor-vps"])
    assert [(c.name, c.detail) for c in checks if not c.ok] == [
        ("host_reporting[histor-vps]", "missing from the SKOPOS export"),
    ]
    report["agents"] = [{"server": "histor-vps", "last_seen_at": alert._iso(NOW - 300)}]
    checks = alert.probe_fleet("https://s", "tok", now=NOW,
                               expected_hosts=["admin-vps", "factory-vps", "histor-vps"])
    assert sum(c.name == "host_reporting[histor-vps]" and c.ok for c in checks) == 1


def test_host_checks_speak_both_languages():
    for key in ("fleet_status_published", "host_disk", "host_reporting", "host_clock"):
        assert key in alert._EN and key in alert._RU



def test_fresh_disk_numbers_page_in_minutes_not_hours(monkeypatch):
    doc = _fleet_export(NOW)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 300))
    doc["documents"][1].update(disks_observed_at=stamp, disks=[
        {"filesystem": "/dev/vda1", "mount": "/", "use_pct": 91.0, "avail": "8.9G"},
        {"filesystem": "/dev/vdb1", "mount": "/data", "use_pct": 40.0, "avail": "60G"}])
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, doc, ""))
    checks = {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW)}
    assert not checks["host_disk[admin-vps]"].ok and checks["host_disk[admin-vps]"].detail == "/ at 91 % (8.9G free)"
    assert checks["host_reporting[admin-vps]"].ok and checks["host_reporting[admin-vps]"].detail == "last report 5 min ago"
    doc["documents"][1]["disks_observed_at"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 3600))
    checks = {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW)}
    assert not checks["host_reporting[admin-vps]"].ok, "an hour without a report is a dead agent once reports are every 5 min"


def test_a_host_whose_clock_is_off_pages(monkeypatch):
    """2026-11-28: the HISTOR host got no NTP answer for 11 days and was 16 s behind while its log
    signed those times. SKOPOS compares every report's stamp with its own clock; the export carries
    the number per agent and this reads it."""
    doc = _fleet_export(NOW)

    def stamp(seconds_ago: int) -> str:
        return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - seconds_ago))

    doc["agents"] = [{"server": "admin-vps", "last_seen_at": stamp(200), "clock_skew_s": 1},
                     {"server": "factory-vps", "last_seen_at": stamp(200), "clock_skew_s": 0},
                     {"server": "histor-vps", "last_seen_at": stamp(200), "clock_skew_s": 16},
                     {"server": "pingblip", "last_seen_at": stamp(200), "clock_skew_s": -7},
                     {"server": "oracle", "last_seen_at": stamp(200), "clock_skew_s": 5},
                     # an older SKOPOS, a host that never reported, and junk: no clock line at all
                     {"server": "attested", "last_seen_at": stamp(200)},
                     {"server": "indep", "last_seen_at": None, "clock_skew_s": None},
                     {"server": "metis", "last_seen_at": stamp(200), "clock_skew_s": "16"},
                     {"server": "factory", "last_seen_at": stamp(200), "clock_skew_s": True}]
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, doc, ""))
    checks = {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW)}
    clock = {n: (c.ok, c.detail) for n, c in checks.items() if n.startswith("host_clock[")}
    assert clock == {
        "host_clock[admin-vps]": (True, "1 s behind SKOPOS's clock"),
        "host_clock[factory-vps]": (True, "same second as SKOPOS's clock"),
        "host_clock[histor-vps]": (False, "16 s behind SKOPOS's clock"),
        "host_clock[pingblip]": (False, "7 s ahead of SKOPOS's clock"),
        "host_clock[oracle]": (True, "5 s behind SKOPOS's clock"),
    }
    # two credentials for one host (a re-enrolment): the one that reported last speaks
    doc["agents"] = [{"server": "histor-vps", "last_seen_at": stamp(86400), "clock_skew_s": 16},
                     {"server": "histor-vps", "last_seen_at": stamp(200), "clock_skew_s": 0}]
    checks = {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW)}
    assert checks["host_clock[histor-vps]"].ok
    doc["agents"].reverse()
    checks = {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW)}
    assert checks["host_clock[histor-vps]"].ok
    # the page names the host in both languages and says where to look
    for wording in (alert._EN, alert._RU):
        broke, fixed, why = wording["host_clock"]
        assert "{t}" in broke and "{t}" in fixed and "timedatectl" in why


def test_an_agent_whose_reports_are_refused_pages_though_it_has_no_document(monkeypatch):
    """2026-10-13: four hosts fell out of SKOPOS's servers.yaml and every report came back 400 for
    two hours. They had no snapshot and no disk row, so only the export's agent list names them."""
    doc = _fleet_export(NOW)
    stamp = lambda s: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - s))
    doc["documents"][1].update(disks_observed_at=stamp(300), disks=[
        {"filesystem": "/dev/vda1", "mount": "/", "use_pct": 40.0, "avail": "60G"}])
    doc["agents"] = [{"server": "admin-vps", "last_seen_at": stamp(7200)},
                     {"server": "factory-vps", "last_seen_at": stamp(7200)},
                     {"server": "pingblip", "last_seen_at": stamp(240)},
                     {"server": "attested", "last_seen_at": None}]
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, doc, ""))
    checks = {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW)}
    assert checks["host_reporting[admin-vps]"].ok, "fresh disks speak for a host that has them"
    # The 10-13 shape: an hour-old snapshot without disks, from before the reports were refused.
    assert not checks["host_reporting[factory-vps]"].ok and checks["host_reporting[factory-vps]"].detail == "last report 120 min ago"
    assert checks["host_reporting[pingblip]"].ok and checks["host_reporting[pingblip]"].detail == "last report 4 min ago"
    assert not checks["host_reporting[attested]"].ok and checks["host_reporting[attested]"].detail == "no report accepted yet"
    assert sum(1 for c in checks if c.startswith("host_reporting[")) == 4


# ── uptime of an owner-named page ────────────────────────────────────────────────────────
# On 2026-10-16 hub.attestedmemory.net was down twice (14:05-14:42Z, 16:11-16:31Z) and every
# check here stayed green: nothing was pointed at it.

def test_uptime_urls_are_named_https_only():
    assert alert.uptime_urls_from_env(
        "attested=https://hub.attestedmemory.net/ai-market/v2/health,"
        "https://unnamed.example/health, bad label=https://x/h, plain=http://insecure/h,"
        "attested=https://second.example/h") == [
        ("attested", "https://hub.attestedmemory.net/ai-market/v2/health")]
    assert alert.uptime_urls_from_env("") == []


def test_uptime_is_off_unless_named(monkeypatch):
    monkeypatch.delenv("AICOM_ALERT_UPTIME_URLS", raising=False)
    assert alert.uptime_urls_from_env() == []


def test_a_2xx_answer_is_up(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {"status": "ok"}, ""))
    [check] = alert.probe_uptime("https://hub.attestedmemory.net/ai-market/v2/health", "attested")
    assert check.name == "hub_up@attested" and check.ok and check.critical


@pytest.mark.parametrize("answer", [(0, None, "TimeoutError: timed out"),
                                    (502, None, "HTTP 502"), (503, None, "HTTP 503")])
def test_a_timeout_or_error_is_down(monkeypatch, answer):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: answer)
    [check] = alert.probe_uptime("https://hub.attestedmemory.net/ai-market/v2/health", "attested")
    assert check.ok is False
    assert (answer[2] or str(answer[0])) in check.detail


def test_uptime_uses_the_short_timeout(monkeypatch):
    seen = []
    monkeypatch.setattr(alert, "_get", lambda url, timeout, *a, **k: seen.append(timeout) or (200, {}, ""))
    for name in ("probe_credit_rail", "probe_dns", "probe_tls_expiry", "probe_hub", "probe_federation",
                 "probe_status_page", "probe_security_posture", "probe_settlement"):
        monkeypatch.setattr(alert, name, lambda *a, **k: [])
    monkeypatch.setenv("AICOM_ALERT_UPTIME_TIMEOUT", "not-a-number")
    monkeypatch.setenv("AICOM_ALERT_HYBRID_NODES", "")
    monkeypatch.setattr(alert, "probe_nodes_admitted", lambda *a, **k: [])
    alert.collect("quick", hub="https://modelmarket.dev", signer="", status_url="", settlement_url="",
                  timeout=20, sellers=[], federation_hubs=[], extra_settlements=[],
                  uptime=[("attested", "https://hub.attestedmemory.net/ai-market/v2/health")])
    assert seen == [alert.DEFAULT_UPTIME_TIMEOUT]


def test_a_named_uptime_page_is_watched_outside_the_scope(monkeypatch):
    seen = []
    monkeypatch.setattr(alert, "probe_uptime",
                        lambda url, label, timeout=5.0: seen.append((label, url)) or [])
    for name in ("probe_credit_rail", "probe_dns", "probe_tls_expiry", "probe_hub", "probe_federation",
                 "probe_status_page", "probe_security_posture", "probe_settlement"):
        monkeypatch.setattr(alert, name, lambda *a, **k: [])
    alert.collect("quick", hub="https://modelmarket.dev", signer="", status_url="", settlement_url="",
                  timeout=5, sellers=[], federation_hubs=[], extra_settlements=[],
                  scope=alert.Scope(("modelmarket.dev",)),
                  uptime=[("attested", "https://hub.attestedmemory.net/ai-market/v2/health")])
    assert seen == [("attested", "https://hub.attestedmemory.net/ai-market/v2/health")]


def test_a_hub_down_pages_on_the_second_run_and_recovers():
    state = fresh_state()
    state["last_heartbeat"] = alert._iso(NOW)
    down = [C("hub_up@attested", False, "timed out")]
    assert alert.decide(down, state, flap=2, heartbeat_hours=24, now=NOW)[0] == []
    assert alert.decide(down, state, flap=2, heartbeat_hours=24, now=NOW + 600)[0] == ["hub_up@attested"]
    _, fixed, _ = alert.decide([C("hub_up@attested", True)], state, flap=2, heartbeat_hours=24,
                               now=NOW + 1200)
    assert fixed == ["hub_up@attested"]


def test_hub_down_reads_as_words_in_both_languages():
    fail, back, impact = alert._describe("hub_up@attested", "https://modelmarket.dev")
    assert "attested" in fail and "attested" in back and impact
    fail_ru, _, impact_ru = alert._describe("hub_up@attested", "https://modelmarket.dev", "ru")
    assert "attested" in fail_ru and impact_ru


@pytest.mark.skipif(not hasattr(time, "tzset"), reason="time.tzset is POSIX-only")
def test_ages_do_not_move_with_the_hosts_summer_time(monkeypatch):
    """`time.mktime(...) + time.timezone` put summer timestamps an hour off on a host with
    summer time; every age is now read as UTC whatever the host's zone."""
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 2 * 3600))   # NOW is in August
    try:
        for zone in ("UTC", "Europe/Berlin", "America/New_York", "Australia/Sydney"):
            monkeypatch.setenv("TZ", zone)
            time.tzset()
            assert alert._hours_since_iso(stamp, NOW) == pytest.approx(2.0)
            assert alert._hours_since_iso(stamp.replace("Z", "+00:00"), NOW) == pytest.approx(2.0)
            assert alert._hours_since_iso(stamp[:19], NOW) == pytest.approx(2.0)
            assert alert._hours_since_iso(stamp[:19] + "+03:00", NOW) == pytest.approx(5.0)  # 3 h earlier in UTC
    finally:
        monkeypatch.undo()
        time.tzset()


def test_a_named_service_is_watched_like_a_hub_but_named_as_a_service(monkeypatch):
    """2026-11-14: themis.modelmarket.dev answered 502 for 3.5 h while its container said
    healthy; only a request from outside sees that."""
    monkeypatch.setenv("AICOM_ALERT_SERVICE_URLS", "themis.modelmarket.dev=https://themis.modelmarket.dev/health")
    assert alert.service_urls_from_env() == [("themis.modelmarket.dev", "https://themis.modelmarket.dev/health")]
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (502, None, "HTTP 502"))
    [check] = alert.probe_service("https://themis.modelmarket.dev/health", "themis.modelmarket.dev")
    assert check.name == "service_up@themis.modelmarket.dev" and not check.ok and check.critical
    fail, back, impact = alert._describe(check.name, "https://modelmarket.dev")
    assert fail == "themis.modelmarket.dev is not answering" and "hub" not in fail and impact
    fail_ru, _, _ = alert._describe(check.name, "https://modelmarket.dev", "ru")
    assert fail_ru.startswith("themis.modelmarket.dev")


def test_services_are_off_unless_named_and_collected_when_named(monkeypatch):
    monkeypatch.delenv("AICOM_ALERT_SERVICE_URLS", raising=False)
    assert alert.service_urls_from_env() == []
    seen = []
    monkeypatch.setattr(alert, "probe_service", lambda url, label, timeout=5.0: seen.append((label, url)) or [])
    for name in ("probe_uptime", "probe_credit_rail", "probe_dns", "probe_tls_expiry", "probe_hub",
                 "probe_federation", "probe_status_page", "probe_security_posture", "probe_settlement"):
        monkeypatch.setattr(alert, name, lambda *a, **k: [])
    alert.collect("quick", hub="https://modelmarket.dev", signer="", status_url="", settlement_url="",
                  timeout=5, sellers=[], federation_hubs=[], extra_settlements=[], uptime=[],
                  scope=alert.Scope(("modelmarket.dev",)),
                  services=[("themis.modelmarket.dev", "https://themis.modelmarket.dev/health")])
    assert seen == [("themis.modelmarket.dev", "https://themis.modelmarket.dev/health")]


def _momus_receipt(age_h: float, *, status: str = "passed", smoke_incomplete: int = 0,
                   smoke_missed: int = 0) -> dict:
    import base64 as _b64
    smoke_ok = not smoke_incomplete and not smoke_missed
    report = {"type": "momus.release-quality/v1", "status": status, "run": "20261114T033000",
              "evaluatedAt": time.time() - age_h * 3600,
              "suites": {"holdout": {"passed": True, "counts": {"missed": 0, "falsePositives": 0, "incomplete": 0}}},
              "behaviour": {"passed": True, "executed": 72, "missed": 0, "falsePositives": 0, "incomplete": 0},
              "behaviourSmoke": {"passed": smoke_ok, "executed": 3, "missed": smoke_missed, "falsePositives": 0,
                                 "incomplete": smoke_incomplete, "observerSha256": "fd969fc1816b3a68" + "0" * 48},
              "discovery": {"status": "complete"}}
    return {"payload": _b64.b64encode(json.dumps(report).encode()).decode(), "signature": "x"}


def test_a_fresh_passed_momus_receipt_is_quiet(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _momus_receipt(3), ""))
    assert all(c.ok for c in alert.probe_momus_quality("https://x/latest.json"))


def test_a_failed_momus_receipt_names_the_part_and_the_observer_pin(monkeypatch):
    """2026-11-14: observer patched on 11-13, MOMUS still pinned the old one; 3 of 3 smoke cases
    incomplete, nothing missed. Nothing read the receipt for 16 hours."""
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (
        200, _momus_receipt(3, status="failed", smoke_incomplete=3), ""))
    bad = [c for c in alert.probe_momus_quality("https://x/latest.json") if not c.ok]
    assert [c.name for c in bad] == ["momus_quality_passed"]
    assert "daily live sandbox check" in bad[0].detail and "incomplete 3 of 3" in bad[0].detail
    assert "observerSha256 fd969fc1816b" in bad[0].detail


def test_a_momus_miss_is_not_blamed_on_the_observer_pin(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (
        200, _momus_receipt(3, status="failed", smoke_missed=1), ""))
    bad = [c for c in alert.probe_momus_quality("https://x/latest.json") if not c.ok]
    assert bad and "observerSha256" not in bad[0].detail and "missed 1" in bad[0].detail


def test_a_momus_receipt_without_a_new_run_is_stale(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _momus_receipt(31), ""))
    assert not {c.name: c.ok for c in alert.probe_momus_quality("https://x/latest.json")}["momus_quality_fresh"]


@pytest.mark.parametrize("answer", [(404, None, "HTTP 404"), (200, {"payload": "%%%"}, ""),
                                    (200, {"payload": "WzFd"}, "")])
def test_an_unreadable_momus_receipt_pages(monkeypatch, answer):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: answer)
    assert [c.name for c in alert.probe_momus_quality("https://x/latest.json")] == ["momus_quality_published"]


@pytest.mark.parametrize("name", ["momus_quality_published", "momus_quality_fresh", "momus_quality_passed"])
def test_momus_checks_are_worded_in_both_languages(name):
    for lang in ("en", "ru"):
        fail, back, impact = alert._describe(name, "https://modelmarket.dev", lang)
        assert fail != name and impact


def test_a_running_momus_cycle_is_quiet_until_it_looks_stuck(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _momus_receipt(0.5, status="running"), ""))
    assert all(c.ok for c in alert.probe_momus_quality("https://x/latest.json"))
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _momus_receipt(3, status="running"), ""))
    bad = [c for c in alert.probe_momus_quality("https://x/latest.json") if not c.ok]
    assert [c.name for c in bad] == ["momus_quality_passed"] and "stuck" in bad[0].detail


# ── Our seller nodes: hybrid signatures and admission (2026-11-15) ─────────────────────────────
#
# esim.* and domains.modelmarket.dev signed Ed25519 only for weeks; every hub of ours accepted it,
# and hub.attestedmemory.net (post-quantum required) kept both pending with nothing red anywhere.

HYBRID = {"algorithm": "ed25519", "public_key": "k", "value": "v",
          "pq_algorithm": "ml-dsa-65", "pq_public_key": "pk", "pq_value": "pv"}
CLASSIC = {"algorithm": "ed25519", "public_key": "k", "value": "v"}


def test_a_node_that_signs_hybrid_passes(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, {"signature": HYBRID}, ""))
    [check] = alert.probe_nodes_sign_hybrid(["https://esim.modelmarket.dev"])
    assert check.ok and check.name == "node_signs_hybrid@esim.modelmarket.dev"


def test_a_node_that_signs_classic_only_is_named_with_the_fix(monkeypatch):
    def get(url, *a, **k):
        return (200, {"signature": HYBRID if url.endswith("ai-market.json") else CLASSIC}, "")
    monkeypatch.setattr(alert, "_get", get)
    [check] = alert.probe_nodes_sign_hybrid(["https://domains.modelmarket.dev"])
    assert not check.ok and check.critical
    assert "/ai-market/v2/manifest: Ed25519 only" in check.detail
    assert "seller_node_front.sh" in check.detail


def test_a_node_pending_at_a_hub_is_reported_with_its_blockers(monkeypatch):
    body = {"peers": [{"url": "https://esim.modelmarket.dev"}],
            "pending": [{"url": "https://domains.modelmarket.dev", "status": "pending",
                         "assay_blockers": [{"id": "manifest_signed",
                                             "detail": "the peer signs classic-only"}]}]}
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, body, ""))
    [check] = alert.probe_nodes_admitted(
        ["https://hub.attestedmemory.net"],
        ["https://esim.modelmarket.dev", "https://domains.modelmarket.dev"])
    assert not check.ok and check.critical is False
    assert check.name == "hub_admits_our_nodes@hub.attestedmemory.net"
    assert "domains.modelmarket.dev (pending: manifest_signed: the peer signs classic-only)" in check.detail
    assert "esim.modelmarket.dev" not in check.detail


def test_all_nodes_active_is_quiet(monkeypatch):
    body = {"peers": [{"url": "https://esim.modelmarket.dev"}, {"url": "https://domains.modelmarket.dev/"}],
            "pending": []}
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, body, ""))
    [check] = alert.probe_nodes_admitted(
        ["https://modelmarket.dev"], ["https://esim.modelmarket.dev", "https://domains.modelmarket.dev"])
    assert check.ok


def test_admission_hubs_are_the_primary_plus_the_named_ones_once_each():
    hubs = alert.admission_hubs_from_env(
        "https://modelmarket.dev/", "hub.attestedmemory.net, https://modelmarket.dev,https://hub.attestedmemory.net/")
    assert hubs == ["https://modelmarket.dev", "https://hub.attestedmemory.net"]


def test_hybrid_nodes_default_to_our_two_sellers_and_can_be_switched_off(monkeypatch):
    monkeypatch.delenv("AICOM_ALERT_HYBRID_NODES", raising=False)
    assert alert.hybrid_nodes_from_env() == ["https://esim.modelmarket.dev", "https://domains.modelmarket.dev"]
    assert alert.hybrid_nodes_from_env("") == []


# --- the MOMUS -> SKOPOS -> AI-Factory fix loop (2026-11-16) ---------------------------------------------------------

def _stats(**kw):
    body = {"total": 16, "breaker_open": False, "fixer_refused_jobs": 0, "fixer_patched_jobs": 3}
    body.update(kw)
    return body


def test_a_fixer_that_writes_patches_is_quiet(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _stats(fixer_refused_jobs=2), ""))
    assert all(c.ok for c in alert.probe_remediation_loop("https://x/remediation/stats"))


def test_a_fixer_that_refuses_every_ticket_pages(monkeypatch):
    """September to 2026-11-16: every ticket refused over the post-quantum Blame, no patch at all, no alert."""
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (
        200, _stats(fixer_refused_jobs=6, fixer_patched_jobs=0), ""))
    bad = [c for c in alert.probe_remediation_loop("https://x/remediation/stats") if not c.ok]
    assert [c.name for c in bad] == ["remediation_fixer_answers"]
    assert "refused 6 job(s)" in bad[0].detail and "remediation-fixer" in bad[0].detail


def test_a_conductor_that_does_not_count_fixer_answers_is_not_read_as_healthy(monkeypatch):
    old = {"total": 16, "breaker_open": False}
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, old, ""))
    bad = [c.name for c in alert.probe_remediation_loop("https://x/remediation/stats") if not c.ok]
    assert bad == ["remediation_fixer_answers"]


def test_an_open_breaker_and_an_unreadable_page_page(monkeypatch):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _stats(breaker_open=True), ""))
    assert [c.name for c in alert.probe_remediation_loop("u") if not c.ok] == ["remediation_breaker_closed"]
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, "<html>", ""))
    assert [c.name for c in alert.probe_remediation_loop("u") if not c.ok] == ["remediation_stats_published"]


# --- aicom-hestia-guard: the hearth's compose folder (found missing 2026-11-19) ---

def _hestia_guard(*, ran_min: float = 2, missing: int = 0, copied_min: float | None = 20,
                  restored_min: float | None = None) -> dict:
    def ago(minutes: float | None) -> str | None:
        return None if minutes is None else time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(time.time() - minutes * 60))
    return {"generated_at": ago(ran_min), "ok": missing == 0, "missing": missing,
            "missing_first": ["hestia/.env", "hestia/docker-compose.yml"][:missing],
            "snapshot_at": ago(copied_min), "restored_at": ago(restored_min)}


def _hestia_bad(monkeypatch, **status) -> list:
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _hestia_guard(**status), ""))
    return [c for c in alert.probe_hestia_guard("https://x/.aicom/hestia-guard.json") if not c.ok]


def test_a_whole_hestia_folder_with_a_live_guard_is_quiet(monkeypatch):
    assert _hestia_bad(monkeypatch) == []
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _hestia_guard(), ""))
    assert [c.name for c in alert.probe_hestia_guard("https://x")] == [
        "hestia_guard_published", "hestia_tree_whole", "hestia_guard_copy_fresh", "hestia_tree_untouched"]


def test_files_the_guard_could_not_put_back_page_and_are_named(monkeypatch):
    bad = _hestia_bad(monkeypatch, missing=2)
    assert [c.name for c in bad] == ["hestia_tree_whole"]
    assert "2 paths missing" in bad[0].detail and "hestia/.env" in bad[0].detail


def test_a_restore_pages_for_an_hour_even_though_the_folder_is_whole_again(monkeypatch):
    """The guard hides the damage within 5 minutes; the deleter is still on the host."""
    assert [c.name for c in _hestia_bad(monkeypatch, restored_min=12)] == ["hestia_tree_untouched"]
    assert _hestia_bad(monkeypatch, restored_min=61) == []


def test_a_guard_that_stopped_running_or_copying_pages(monkeypatch):
    assert [c.name for c in _hestia_bad(monkeypatch, ran_min=45)] == ["hestia_guard_published"]
    assert [c.name for c in _hestia_bad(monkeypatch, copied_min=200)] == ["hestia_guard_copy_fresh"]
    assert [c.name for c in _hestia_bad(monkeypatch, copied_min=None)] == ["hestia_guard_copy_fresh"]


@pytest.mark.parametrize("answer", [(403, None, "HTTP 403"), (200, [1], ""), (200, {"ok": True}, "")])
def test_an_unreadable_hestia_guard_status_pages(monkeypatch, answer):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: answer)
    checks = alert.probe_hestia_guard("https://x/.aicom/hestia-guard.json")
    assert [(c.name, c.ok) for c in checks] == [("hestia_guard_published", False)]


@pytest.mark.parametrize("name", ["hestia_guard_published", "hestia_tree_whole", "hestia_guard_copy_fresh",
                                  "hestia_tree_untouched"])
def test_hestia_guard_checks_are_worded_in_both_languages(name):
    for lang in ("en", "ru"):
        fail, back, impact = alert._describe(name, "https://modelmarket.dev", lang)
        assert fail != name and back != name and impact


def test_the_hestia_guard_script_publishes_what_the_alerter_reads(tmp_path, monkeypatch):
    """The real guard, on a scratch tree: copy, lose two files, repair, and feed its status to the probe."""
    import importlib.machinery
    import importlib.util
    path = Path(__file__).resolve().parent.parent / "scripts/ops/hestia-guard/aicom-hestia-guard"
    tree, keep, out = tmp_path / "tree", tmp_path / "keep", tmp_path / "www/status.json"
    for name, value in (("HESTIA_TREE", tree), ("HESTIA_KEEP", keep), ("HESTIA_GUARD_PUBLISHED", out)):
        monkeypatch.setenv(name, str(value))
    loader = importlib.machinery.SourceFileLoader("aicom_hestia_guard", str(path))
    guard = importlib.util.module_from_spec(importlib.util.spec_from_loader(loader.name, loader))
    loader.exec_module(guard)
    for rel in guard.REQUIRED:
        (tree / rel).parent.mkdir(parents=True, exist_ok=True)
        (tree / rel).write_text("x=1\n")
    assert guard.snapshot() == 0 and guard.repair() == 0

    def probe() -> list[str]:
        monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, json.loads(out.read_text()), ""))
        return [c.name for c in alert.probe_hestia_guard("https://x") if not c.ok]

    assert probe() == []
    (tree / "hestia/.env").unlink()
    (tree / "hestia/docker-compose.yml").unlink()
    assert guard.snapshot() == 1                      # an incomplete folder never overwrites the copy
    assert guard.repair() == 0 and (tree / "hestia/.env").read_text() == "x=1\n"
    assert probe() == ["hestia_tree_untouched"]       # whole again, and a person still hears about it
    (keep / "tree/hestia/.env").unlink()
    (tree / "hestia/.env").unlink()
    assert guard.repair() == 1 and probe() == ["hestia_tree_whole", "hestia_tree_untouched"]


def _disk_doc(pct: float) -> dict:
    doc = _fleet_export(NOW)
    stamp = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(NOW - 300))
    doc["documents"][1].update(disks_observed_at=stamp, disks=[
        {"filesystem": "/dev/vda1", "mount": "/", "use_pct": pct, "avail": "15G"}])
    return doc


def test_a_backup_dump_that_lifts_a_disk_past_85_for_an_hour_does_not_page(monkeypatch):
    """2026-12-05: HISTOR's nightly backup writes a database dump to /var/tmp for ~1.5 h; the host crossed 85 %
    and paged at 03:27 and again at 11:11, both closed by themselves within the hour."""
    history: dict = {}
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _disk_doc(87.0), ""))
    first = {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW, disk_history=history)}
    assert first["host_disk[admin-vps]"].ok and "pages after 3 h or at 95 %" in first["host_disk[admin-vps]"].detail
    later = {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW + 5400, disk_history=history)}
    assert later["host_disk[admin-vps]"].ok
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _disk_doc(73.0), ""))
    after = {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW + 6000, disk_history=history)}
    assert after["host_disk[admin-vps]"].ok and "admin-vps" not in history   # the window starts again next time


def test_a_disk_that_stays_past_85_pages_after_three_hours_and_95_pages_at_once(monkeypatch):
    history: dict = {}
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _disk_doc(88.0), ""))
    alert.probe_fleet("https://s", "tok", now=NOW, disk_history=history)
    held = {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW + 3 * 3600, disk_history=history)}
    assert not held["host_disk[admin-vps]"].ok and held["host_disk[admin-vps]"].detail.endswith("for 3.0 h")
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, _disk_doc(96.0), ""))
    at_once = {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW, disk_history={})}
    assert not at_once["host_disk[admin-vps]"].ok
    # Old-style SKOPOS findings: "Disk almost full" is the 95 % one.
    doc = _fleet_export(NOW, disk=[{"severity": "high", "title": "Disk usage high (/)", "detail": "/ at 86%"}])
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, doc, ""))
    assert {c.name: c for c in alert.probe_fleet("https://s", "tok", now=NOW, disk_history={})}["host_disk[admin-vps]"].ok


# ── Our MCP doors against their signed statements (2026-12-08) ─────────────────────────────────

_DOORS = ("coding-agents", "domains", "emporion", "mcp-security", "symmartys", "weather")
_DECLARED_1_0_4 = "sha256-npl6E5gZuHIabcdefghijklmnopqrstuvwxyz0123456="
_SERVED_SINCE_0516 = "sha256-A1jfWVODweqGUYA3l5iRcXMTdY7zdWt8zO5H8bZqAZY="


def _declared_index(*, differing: str | None = None, missing: str | None = None) -> dict:
    """HISTOR's /api/v1/declared with our six doors and one foreign entry."""
    signed = [{"id": "f" * 16, "name": "com.rtlpdf/arabic-pdf", "endpoint": "https://rtlpdf.com/mcp", "version": "1.0.1",
               "declaredToolSetDigest": "sha256-x", "observedToolSetDigest": "sha256-y", "agrees": False}]
    for door in _DOORS:
        if door == missing:
            continue
        row = {"id": "a" * 16, "name": f"dev.modelmarket/{door}", "endpoint": f"https://modelmarket.dev/tools/mcp/{door}",
               "version": "1.0.4", "checkedAt": "2026-12-07T18:13:33Z", "declaredToolSetDigest": _SERVED_SINCE_0516,
               "observedToolSetDigest": _SERVED_SINCE_0516, "agrees": True}
        if door == differing:
            row.update(declaredToolSetDigest=_DECLARED_1_0_4, agrees=False)
        signed.append(row)
    return {"type": "histor.declared-index/v1", "generatedAt": "2026-12-07T18:50:00Z", "signed": signed, "unsigned": []}


def _doors(monkeypatch, index: dict, *, at: float = NOW, history: dict | None = None) -> dict[str, alert.Check]:
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (200, index, ""))
    names = alert.declared_names_from_env()
    return {c.name: c for c in alert.probe_declared_doors("https://h/api/v1/declared", names, now=at, history=history)}


def test_doors_that_serve_their_declared_tool_sets_are_quiet(monkeypatch):
    checks = _doors(monkeypatch, _declared_index(), history={})
    assert len(checks) == 7 and all(c.ok for c in checks.values())
    assert set(checks) == {"declared_index_published"} | {f"door_matches_statement[dev.modelmarket/{d}]" for d in _DOORS}
    # Somebody else's entry that differs is theirs to mind.
    assert not any("rtlpdf" in name for name in checks)


def test_a_door_rolled_without_a_new_statement_pages_once_a_release_would_be_over(monkeypatch):
    """2026-12-07: the gateway was rolled at 05:16 UTC with a rewritten warden_scan description, the registry
    entry kept the 1.0.4 statement, and HISTOR's page showed mcp-security as differing for about 15 hours."""
    name = "door_matches_statement[dev.modelmarket/mcp-security]"
    history: dict = {}
    index = _declared_index(differing="mcp-security")
    first = _doors(monkeypatch, index, history=history)
    assert first[name].ok and "pages after 2 h" in first[name].detail
    assert all(c.ok for c in _doors(monkeypatch, index, at=NOW + 4500, history=history).values())  # 75 min: a release
    held = _doors(monkeypatch, index, at=NOW + 2 * 3600, history=history)
    assert [n for n, c in held.items() if not c.ok] == [name]
    detail = held[name].detail
    assert "statement 1.0.4 declares sha256-npl6E5gZuHI…" in detail and "HISTOR reads sha256-A1jfWVODweq…" in detail
    assert "https://modelmarket.dev/tools/mcp/mcp-security" in detail and detail.endswith("for 2.0 h")
    assert "publish a new signed statement and a registry version" in detail
    # 1.0.5 published, HISTOR's page agrees: quiet, and the next difference gets its own window.
    after = _doors(monkeypatch, _declared_index(), at=NOW + 3 * 3600, history=history)
    assert after[name].ok and history == {}


def test_a_door_whose_statement_no_longer_verifies_leaves_the_list_and_pages(monkeypatch):
    name = "door_matches_statement[dev.modelmarket/weather]"
    history: dict = {}
    index = _declared_index(missing="weather")
    assert _doors(monkeypatch, index, history=history)[name].ok           # one failed hourly read of the statement
    gone = _doors(monkeypatch, index, at=NOW + 2 * 3600 + 60, history=history)[name]
    assert not gone.ok and "not among the signed statements HISTOR could verify" in gone.detail
    # Without the alert state there is no window to count: it fails at once.
    assert not _doors(monkeypatch, index)[name].ok
    assert not _doors(monkeypatch, _declared_index(differing="weather"))[name].ok


@pytest.mark.parametrize("answer", [(0, None, "TimeoutError: timed out"), (502, None, "HTTP 502"),
                                    (200, {"signed": "nope"}, ""), (200, [1], "")])
def test_an_unreadable_declared_list_is_one_page_not_seven(monkeypatch, answer):
    monkeypatch.setattr(alert, "_get", lambda *a, **k: answer)
    history = {"dev.modelmarket/mcp-security": NOW - 600}
    checks = alert.probe_declared_doors("https://h/api/v1/declared", alert.declared_names_from_env(), now=NOW,
                                        history=history)
    assert [(c.name, c.ok) for c in checks] == [("declared_index_published", False)]
    assert history == {"dev.modelmarket/mcp-security": NOW - 600}        # an open window survives HISTOR's restart


def test_the_door_page_names_the_door_and_the_fix_in_both_languages():
    name = "door_matches_statement[dev.modelmarket/mcp-security]"
    for lang in ("en", "ru"):
        fail, back, impact = alert._describe(name, "https://modelmarket.dev", lang)
        assert "dev.modelmarket/mcp-security" in fail and "dev.modelmarket/mcp-security" in back
        assert "artifacts/addon-declarations-2026-12-07" in impact
        fail, _back, impact = alert._describe("declared_index_published", "https://modelmarket.dev", lang)
        assert fail != "declared_index_published" and impact


def test_the_declared_probe_is_off_without_a_url_and_reads_its_names_from_the_environment(monkeypatch):
    assert alert.declared_names_from_env() == [f"dev.modelmarket/{d}" for d in _DOORS]
    monkeypatch.setenv("AICOM_ALERT_DECLARED_NAMES", "dev.modelmarket/weather, dev.modelmarket/new-door")
    assert alert.declared_names_from_env() == ["dev.modelmarket/weather", "dev.modelmarket/new-door"]
    checks = _doors(monkeypatch, _declared_index())
    assert checks["door_matches_statement[dev.modelmarket/weather]"].ok
    assert not checks["door_matches_statement[dev.modelmarket/new-door]"].ok and len(checks) == 3
    monkeypatch.setattr(alert, "_get", lambda *a, **k: (0, None, "offline in tests"))
    off = alert.collect("quick", hub="https://modelmarket.dev", signer="", status_url="https://x/s.json",
                        settlement_url="https://x/t.json", timeout=1.0, uptime=[], services=[], sellers=[],
                        federation_hubs=[])
    assert not any(c.name.startswith(("declared_", "door_")) for c in off)
    on = alert.collect("quick", hub="https://modelmarket.dev", signer="", status_url="https://x/s.json",
                       settlement_url="https://x/t.json", timeout=1.0, uptime=[], services=[], sellers=[],
                       federation_hubs=[], declared_url="https://h/api/v1/declared")
    assert [c.name for c in on if c.name.startswith(("declared_", "door_"))] == ["declared_index_published"]


def test_a_differing_door_reaches_the_owner_as_one_page_and_one_recovery(monkeypatch):
    """The whole path: the window in the alert state, the two-run rule, the page, the recovery."""
    name = "door_matches_statement[dev.modelmarket/mcp-security]"
    state = fresh_state()
    history = state.setdefault("declared_differs", {})
    pages: list[tuple[list[str], list[str]]] = []
    for minutes, index in ((0, _declared_index(differing="mcp-security")), (110, _declared_index(differing="mcp-security")),
                           (120, _declared_index(differing="mcp-security")), (130, _declared_index(differing="mcp-security")),
                           (140, _declared_index(differing="mcp-security")), (150, _declared_index())):
        at = NOW + minutes * 60
        checks = list(_doors(monkeypatch, index, at=at, history=history).values())
        broke, fixed, _ = alert.decide(checks, state, flap=2, heartbeat_hours=10_000, now=at, prune_missing=False)
        pages.append((broke, fixed))
    assert pages == [([], []), ([], []), ([], []), ([name], []), ([], []), ([], [name])]
    text = alert.format_message([C(name, False, "x")], [name], [], False, host="h", hub="https://modelmarket.dev",
                                when="t", lang="ru", state=state, now=NOW)
    assert "MCP-дверь dev.modelmarket/mcp-security больше не сходится со своим подписанным заявлением" in text


def _backlog(monkeypatch, overdue, scheduled=63787, at=NOW, history=None, answer=None):
    body = {"remotePolling": {"scheduled": scheduled, "overdue": overdue, "lastGapMeanSeconds": 109811.5}}
    monkeypatch.setattr(alert, "_get", lambda url, timeout, headers=None: answer or (200, body, ""))
    checks, note = alert.probe_histor_backlog(alert.DEFAULT_HISTOR_STATS, now=at, history=history)
    return checks[0], note


def test_histor_falling_behind_pages_after_two_hours_and_tells_the_door_checks(monkeypatch):
    """2026-12-13: 46,642 of 63,787 remote reads overdue, and the alerts named our doors instead of HISTOR."""
    history: dict = {}
    first, note = _backlog(monkeypatch, 46642, history=history)
    assert first.ok and "46,642 of 63,787 remote reads overdue (73%)" in first.detail and "pages after 2 h" in first.detail
    assert "may be stale" in note
    held, _ = _backlog(monkeypatch, 46000, at=NOW + 2 * 3600, history=history)
    assert not held.ok and held.detail.endswith("for 2.0 h")
    caught_up, note = _backlog(monkeypatch, 442, at=NOW + 4 * 3600, history=history)
    assert caught_up.ok and note == "" and history == {}
    assert not _backlog(monkeypatch, 20000)[0].ok          # no alert state: at once
    assert _backlog(monkeypatch, 12000)[0].ok               # 19 %: keeping pace
    unreadable, note = _backlog(monkeypatch, 0, answer=(502, None, "HTTP 502"))
    assert not unreadable.ok and note == ""


def test_a_differing_door_says_histor_is_behind_when_it_is(monkeypatch):
    name = "door_matches_statement[dev.modelmarket/mcp-security]"
    index = _declared_index(differing="mcp-security")
    monkeypatch.setattr(alert, "_get", lambda url, timeout, headers=None: (200, index, ""))
    checks = {c.name: c for c in alert.probe_declared_doors(
        alert.DEFAULT_DECLARED, list(alert.DEFAULT_DECLARED_NAMES), now=NOW,
        stale_note="HISTOR is behind: 46,642 remote reads overdue, so this read may be stale")}
    assert not checks[name].ok
    assert checks[name].detail.startswith("HISTOR is behind: 46,642 remote reads overdue, so this read may be stale "
                                          "(check histor_remote_keeps_pace first); statement 1.0.4 declares")


def test_a_new_logs_first_remote_pass_is_not_a_backlog_until_a_day(monkeypatch):
    """HISTOR log v2 on switch day: all 70,754 endpoints due, no gap measured yet (2026-12-20)."""
    def first(overdue, at, history):
        body = {"remotePolling": {"scheduled": 70754, "overdue": overdue, "lastGapMeanSeconds": None}}
        monkeypatch.setattr(alert, "_get", lambda url, timeout, headers=None: (200, body, ""))
        checks, note = alert.probe_histor_backlog(alert.DEFAULT_HISTOR_STATS, now=at, history=history)
        return checks[0], note
    history: dict = {}
    start, note = first(70754, NOW, history)
    assert start.ok and "first remote pass of a new log: 0 of 70,754" in start.detail and "may be stale" in note
    later, _ = first(40000, NOW + 6 * 3600, history)
    assert later.ok and "30,754 of 70,754" in later.detail and "pages after 24 h" in later.detail
    stuck, _ = first(39000, NOW + 25 * 3600, history)
    assert not stuck.ok and "still under way after 25.0 h" in stuck.detail
    # Once gaps are measured, the ordinary rule holds again and the first-pass clock is gone.
    caught_up, note = _backlog(monkeypatch, 442, at=NOW + 26 * 3600, history=history)
    assert caught_up.ok and note == "" and "first_since" not in history
    assert first(70754, NOW, None)[0].ok   # no alert state: still not a backlog
