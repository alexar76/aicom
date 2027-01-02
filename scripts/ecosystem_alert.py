#!/usr/bin/env python3
"""Wake a human when the ecosystem stops earning, and stay quiet otherwise.

`payment_canary.py` already knows how to tell whether the hub still charges. What it
cannot do is get anyone's attention: it writes JSON to a status page and a line to a log,
so the two silent payment regressions it was built for would today be caught by it and
still go unnoticed until someone opened a browser. This is the part that pushes.

Three design choices, all of them about not being ignored:

* **It runs on the OTHER host.** The canary runs on the hub's own machine, which means it
  is blind to exactly the failure that matters most — that machine being gone. This runs
  on the second host, reaches the hub the way a customer does, and checks the local escrow
  signer over loopback while it is there.

* **It alerts on state CHANGE, not on state.** Two consecutive failures before the first
  message (a deploy restarts things; one bad poll is not an incident), one message when it
  breaks, one when it recovers, nothing in between. An alerter that repeats itself every
  ten minutes gets muted, and a muted alerter is worse than none because it looks alive.

* **It sends a digest once a day, green or not.** Without it, silence means either
  "healthy" or "the alerter died", and those must not look the same. It used to be sent
  only while everything was green, so an incident that stayed open made the alerter go
  quiet for as long as it lasted: one page on day one, then eight days in which silence
  meant "still broken" and "dead" alike. Now the digest names what is still open and for
  how long.

    scripts/ecosystem_alert.py --dry-run          # print what would be sent, send nothing
    scripts/ecosystem_alert.py                    # quick probes (no invoke traffic)
    scripts/ecosystem_alert.py --mode full        # + the paywall probes from the canary
    scripts/ecosystem_alert.py --send-test        # one message, to prove the wiring

It watches the alexar76 ecosystem only (see `Scope`), and every digest says what it
deliberately does not watch.

Environment (values never come from argv — argv is world-readable in `ps`):

    AICOM_ALERT_SCOPE            watched domains, comma-separated, subdomains included
                                 (default modelmarket.dev,magic-ai-factory.com; * = all)
    AICOM_ALERT_LANG             message language: en (default) or ru
    AICOM_ALERT_HOST_LABEL       how the watching host is named on a page (default hostname)
    AICOM_ALERT_TELEGRAM_TOKEN   bot token; falls back to TELEGRAM_BOT_TOKEN
    AICOM_ALERT_TELEGRAM_CHAT    chat id;   falls back to TELEGRAM_CHAT_ID
    AICOM_ALERT_EMAIL_TO         comma-separated recipients; e-mail is off while empty
    AICOM_ALERT_SMTP_HOST        SMTP server; port from AICOM_ALERT_SMTP_PORT (587 =
                                 STARTTLS, 465 = implicit TLS; plaintext is never used)
    AICOM_ALERT_SMTP_USER        login, and the From address unless AICOM_ALERT_EMAIL_FROM
    AICOM_ALERT_SMTP_PASSWORD    password (an app password where the provider has them)
    AICOM_ALERT_STATE            state file (default /var/lib/aicom-alert/state.json)
    AICOM_ALERT_SIGNER_URL       escrow signer base URL (default http://127.0.0.1:9500)
    AICOM_ALERT_HUB_URL          hub base URL (default https://modelmarket.dev)
    AICOM_ALERT_SELLER_URLS      comma-separated seller base URLs whose credit rail
                                 is watched, e.g. https://independentai.network/aegis
    AICOM_ALERT_STATUS_URL       the canary's published status.json
    AICOM_ALERT_SETTLEMENT_URL   the settlement sweep's published settlement.json
    AICOM_ALERT_UPTIME_URLS      label=https://… pages that must answer 2xx within
                                 AICOM_ALERT_UPTIME_TIMEOUT seconds (default 5), comma-
                                 separated ("" = off). Named one by one, so NOT filtered
                                 by the scope, e.g. attested=https://hub.attestedmemory.net/ai-market/v2/health
    AICOM_ALERT_JOURNEY_URL      the UNI stranger-journey canary's uni-journey.json ("" = off)
    AICOM_ALERT_UNI_CHAIN_URL    the UNI monitor's /api/health, for its demo chain ("" = off)
    AICOM_ALERT_QUALITY_URL      the signed MOMUS receipt for the live WARDEN build ("" = off)
    AICOM_ALERT_HESTIA_GUARD_URL the status aicom-hestia-guard publishes on the hearth's host ("" = off)
    AICOM_ALERT_REMEDIATION_URL  the SKOPOS fix loop's counts (/remediation/stats on the MOMUS panel, "" = off)
    AICOM_ALERT_DECLARED_URL     HISTOR's list of signed tool-set statements (/api/v1/declared, "" = off)
    AICOM_ALERT_DECLARED_NAMES   registry names of our MCP doors that must be in that list and agree with it,
                                 comma-separated (default: the six dev.modelmarket entries)
    AICOM_ALERT_DEPOSIT_HUBS     hubs whose top-up wallet the hub watches, comma-separated ("" = off).
                                 Named one by one, so NOT filtered by the scope, e.g.
                                 https://hub.attestedmemory.net,https://independentai.network/hub
    AICOM_ALERT_BACKUP_URL       the backup receivers' status.json, comma-separated ("" = off);
                                 a label is fresh when any receiver has it fresh
    AICOM_ALERT_BACKUP_HOSTS     backup labels that must be there, comma-separated
                                 (default: whatever the receivers report)
    AICOM_ALERT_SKOPOS_URL       SKOPOS's read-only findings export, for every host's disk,
                                 its clock and whether it still reports ("" = off)
    AICOM_ALERT_SKOPOS_TOKEN     SKOPOS's export token (X-Skopos-Export-Token; secret)
    AICOM_ALERT_SKOPOS_HOSTS     expected SKOPOS server names, comma-separated. Missing
                                 hosts page even if absent from both export lists.
    AICOM_ALERT_HEARTBEAT_HOURS  digest interval when all is well (default 24)
    AICOM_ALERT_FLAP             consecutive failures before paging (default 2)

Stdlib only: this has to run from a bare systemd timer on a host with no venv, and an
alerter that depends on a package index is an alerter that stops working during an outage.
"""
from __future__ import annotations

import argparse
import base64
import calendar
import datetime
import email.utils
import fcntl
import http.client
import ipaddress
import json
import os
import re
import smtplib
import socket
import ssl
import sys
import time
from email.message import EmailMessage
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

USER_AGENT = "aicom-ecosystem-alert/1.0 (+https://modelmarket.dev)"

DEFAULT_STATE = "/var/lib/aicom-alert/state.json"
DEFAULT_SIGNER = "http://127.0.0.1:9500"
DEFAULT_HUB = "https://modelmarket.dev"
DEFAULT_STATUS = "https://verify.modelmarket.dev/status.json"
DEFAULT_SETTLEMENT = "https://verify.modelmarket.dev/settlement.json"
DEFAULT_JOURNEY = "https://verify.modelmarket.dev/uni-journey.json"
DEFAULT_UNI_CHAIN = "https://monitor-uni.modelmarket.dev/api/health"
DEFAULT_QUALITY = "https://histor.modelmarket.dev/security-quality/latest.json"
DEFAULT_REMEDIATION = "https://momus.modelmarket.dev/remediation/stats"
# Hubs with a dedicated top-up wallet (AIMARKET_TOPUP_PAY_TO), watched by the hub itself.
# Hubs whose deposit watcher MUST be on, by the operator's own declaration — none by default:
# a hub with no dedicated top-up wallet is not watching on purpose, and that is no page. Only
# hubs inside the alerter's scope are probed (Independent and Attested are separate ecosystems).
DEFAULT_DEPOSIT_HUBS = ""
#: A watcher that has not read its wallet for this long is not watching, whatever it says.
DEPOSIT_WATCH_STALE_S = 15 * 60
JOURNEY_STALE_HOURS = 13.0   # runs every 6 h; two misses in a row is a dead timer
# The UNI lottery relayer reports to its monitor several times a minute while rounds run; a
# quarter of an hour of silence is a stopped lottery, not a slow round or a restart.
UNI_LOTTERY_FEED_STALE_S = 15 * 60
# MOMUS runs once a day (03:26–03:30 UTC); its receipt expires after 48 h. A day and a quarter
# without a new run is a dead timer, with most of a day left to fix it before releases stop.
MOMUS_QUALITY_STALE_HOURS = 30.0
# aicom-hestia-guard repairs every 5 minutes and copies the folder every hour.
HESTIA_GUARD_STALE_HOURS = 0.5
HESTIA_GUARD_COPY_STALE_HOURS = 3.0
# A restore is reported for this long after it happened, so a file that vanished and came back
# between two alerter runs is still seen by a person.
HESTIA_GUARD_RESTORE_REPORT_HOURS = 1.0
MOMUS_QUALITY_RUNNING_HOURS = 2.0
DEFAULT_DECLARED = "https://histor.modelmarket.dev/api/v1/declared"
#: The MCP doors whose tool list we sign: one registry entry each (deploy/mcp-registry/*/server.json).
DEFAULT_DECLARED_NAMES = (
    "dev.modelmarket/coding-agents", "dev.modelmarket/domains", "dev.modelmarket/emporion",
    "dev.modelmarket/mcp-security", "dev.modelmarket/symmartys", "dev.modelmarket/weather")
# A release changes the door first and publishes the statement after it, and HISTOR takes the new registry
# version at its next hourly read of the registry: on 2026-12-07 its page agreed 63 minutes after the publish.
# Two hours cover a release; a difference that lasts longer is a door nobody wrote a statement for.
DECLARED_GRACE_S = 2 * 3600
# HISTOR reads each remote MCP server every six hours. On 2026-12-13 it had fallen behind for two days (46,642 of
# 63,787 reads overdue) and our own doors showed as not matching their statements on stale reads: the alerts named
# the doors, not HISTOR. A queue with more than a fifth of its reads overdue for two hours is HISTOR falling behind.
DEFAULT_HISTOR_STATS = "https://histor.modelmarket.dev/api/v1/stats"
# HISTOR for the web (histor/webmcp): one reading of every site a day, begun at 01:00 UTC and signed within hours. A missed
# day cannot be made up later, so the stop is told the same day. A day refused by the log leaves the old one standing.
DEFAULT_HISTOR_WEB = "https://histor.modelmarket.dev/web/latest.json"
HISTOR_WEB_STALE_HOURS = 32
# HISTOR's answers about dated changes carry ScraperWatch's December 2026 report where its own verdict is unknown
# (artifacts/histor-external-evidence-2027-01-01). The record comes from a separate query process that must load the
# reviewed index. A process started without it, or the nginx route sent back to the main process, answers 200 without
# the record and looks healthy, so ask the documented AstroWay question (F7 row 31) and look for the record itself.
DEFAULT_HISTOR_EVIDENCE = "https://histor.modelmarket.dev/api/v1/changes-by-date"
HISTOR_EVIDENCE_QUESTION = {"endpoint": "https://mcp.astroway.info/mcp/human-design", "tool": "astroway_hd_circuitry",
                            "argument": "ayanamsaId", "operation": "type-changed",
                            "since": "2026-12-10", "until": "2026-12-10"}
HISTOR_EVIDENCE_SOURCE = "ef09d22046ef6530285a4292ea9595975a25f1227751616caa8d2d858b16a74b"
HISTOR_BACKLOG_RATIO = 0.2
HISTOR_BACKLOG_GRACE_S = 2 * 3600
# A new log (HISTOR log v2 on switch day, artifacts/histor-v2-takeover-2026-12-20) starts with every endpoint due and
# no gap measured (lastGapMeanSeconds null): that is its first pass, not a backlog. It pages only if the first pass
# is still under way after a day; the old cadence read everything in six hours.
HISTOR_FIRST_PASS_GRACE_S = 24 * 3600
# Every server's nightly backup lands on the PingBlip host, which publishes when each
# repository last took a commit — readable from this host's address only (deploy/backup/).
DEFAULT_BACKUP = "https://pingblip.com/.aicom/backup-status.json"
BACKUP_STALE_HOURS = 30.0         # nightly, with up to 2 h of jitter: one missed night pages
DEFAULT_SKOPOS_EXPORT = "https://skopos.modelmarket.dev/security/export"
#: SKOPOS stores a host's posture snapshot at most hourly; three missed hours is a dead agent.
HOST_REPORT_STALE_HOURS = 3.0
#: SKOPOS's own disk findings (security/audit.py): >= 85 % "Disk usage high", >= 95 % "almost full".
DISK_FINDINGS = ("Disk almost full", "Disk usage high")
#: SKOPOS also keeps each host's disks from every report (~5 min): a host silent for 30 min has
#: stopped reporting, and a disk at 85 % pages while there is still room to act.
DISK_REPORT_STALE_HOURS = 0.5
DISK_FULL_PCT = 85.0
# 85-95 % pages only when it lasts DISK_HIGH_GRACE_S: a nightly backup's temporary database dump lifts the HISTOR
# host past 85 % for about 1.5 h and then removes it (2026-12-05, paged twice in one day). At 95 % it pages at once.
DISK_CRITICAL_PCT = 95.0
DISK_HIGH_GRACE_S = 3 * 3600
#: SKOPOS notes, on every report, how far the host's clock is from its own (whole seconds; a
#: healthy host reads 0 or 1, the second being the report's travel). Five seconds is three days of
#: the drift the HISTOR host had in November 2026 (1.5 s a day, 16 s by the time anyone looked).
CLOCK_SKEW_MAX_S = 5
BACKUP_STATUS_STALE_HOURS = 1.0   # the receiver republishes every 10 minutes
BACKUP_MIN_FREE_GB = 10.0         # below this the receiver's next nights may not fit

# How stale the canary's published status may get before that itself is the incident.
# The cron runs daily, so 36h means one missed run is tolerated and two are not.
STATUS_STALE_HOURS = 36.0

# The sweep runs every 15 minutes. Two hours means eight consecutive misses before anyone
# is woken — long enough to survive a deploy, short enough that a dead collector is caught
# inside the 24h a payment channel lives.
SETTLEMENT_STALE_HOURS = 2.0
# Security posture (per hub, per hour) and hot-wallet outflow thresholds.
SIGNUPS_REFUSED_MAX = int(os.environ.get("AICOM_ALERT_SIGNUPS_REFUSED_MAX", "30") or 30)
BAD_KEYS_MAX = int(os.environ.get("AICOM_ALERT_BAD_KEYS_MAX", "200") or 200)
GRANT_BUDGET_WARN = float(os.environ.get("AICOM_ALERT_GRANT_BUDGET_WARN", "0.8") or 0.8)
# An hour's outflow pages above half the wallet's balance an hour ago, bounded below by dust
# (gas wallets hold ~0.0005 ETH, so an absolute 0.005 would miss a full drain) and above by
# an absolute amount (half of a large balance is far more than anyone should lose quietly).
WALLET_OUTFLOW_FRACTION = float(os.environ.get("AICOM_ALERT_WALLET_OUTFLOW_FRACTION", "0.5") or 0.5)
WALLET_OUTFLOW_ETH = float(os.environ.get("AICOM_ALERT_WALLET_OUTFLOW_ETH", "0.005") or 0.005)
WALLET_OUTFLOW_ETH_DUST = float(os.environ.get("AICOM_ALERT_WALLET_OUTFLOW_ETH_DUST", "0.0001") or 0.0001)
WALLET_OUTFLOW_USDC = float(os.environ.get("AICOM_ALERT_WALLET_OUTFLOW_USDC", "5") or 5)
WALLET_OUTFLOW_USDC_DUST = float(os.environ.get("AICOM_ALERT_WALLET_OUTFLOW_USDC_DUST", "1") or 1)
DEFAULT_BASE_RPC = "https://mainnet.base.org"
USDC_BASE = "0x833589fCD6eDb6E08f4c7C32D4f71b54bdA02913"

TELEGRAM_TIMEOUT = 15.0
EMAIL_TIMEOUT = 20.0

# The owner's call, 2026-09-24: the alexar76 ecosystem and nothing else.
DEFAULT_SCOPE = ("modelmarket.dev", "magic-ai-factory.com")

# Admin tokens printed in this repository — as defaults, examples or bubble constants. A hub
# that accepts one has an operator door anybody who read the source can open. UNI ran on the
# first of these from 2026-09-16 to 2026-09-24, after a stale deploy script was re-run.
PUBLISHED_ADMIN_TOKENS = (
    "uni-admin-token-not-a-secret-in-a-bubble",
    "platon-ecosystem-admin",
    "ci-compose-admin-token-not-a-secret",
    "replace-with-at-least-32-random-bytes",
    "replace-with-a-random-64-hex-secret",
)


# ── probes ───────────────────────────────────────────────────────────────────────────────

class Check:
    """One assertion, its evidence, and whether it is worth waking someone for."""

    def __init__(self, name: str, ok: bool, detail: str, critical: bool = True):
        self.name = name
        self.ok = ok
        self.detail = detail
        self.critical = critical

    def as_dict(self) -> dict[str, Any]:
        return {"name": self.name, "ok": self.ok, "detail": self.detail,
                "critical": self.critical}


def _is_loopback(host: str) -> bool:
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return host == "localhost"


class Scope:
    """Which part of the federation this alerter answers for.

    The owner's call, 2026-09-24: the alexar76 ecosystem and nothing else — not the
    Independent node (independentai.network), not Attested (attestedmemory.net and
    Emberline), not PingBlip. The federation cannot tell whose a hub is: it is open, hubs
    join without asking. This file once tried to guess with an ignore list and guessed
    wrong (see `discover_federation_hubs`). A scope is not a guess — the owner declares
    it, as a list of domains — and whatever it leaves out is named in every digest instead
    of vanishing without a trace.

    A domain covers its subdomains. ``AICOM_ALERT_SCOPE=*`` watches everything.
    """

    def __init__(self, domains: tuple[str, ...] | None):
        self.domains = domains
        self.excluded: set[str] = set()

    @classmethod
    def from_env(cls) -> "Scope":
        raw = os.environ.get("AICOM_ALERT_SCOPE")
        if raw is None or not raw.strip():
            return cls(DEFAULT_SCOPE)
        if raw.strip() == "*":
            return cls(None)
        return cls(tuple(p.strip().lower().strip(".") for p in raw.split(",") if p.strip()))

    def allows(self, url: str) -> bool:
        """True if `url` (or a bare host) is ours to watch. Records what it turns away."""
        if self.domains is None:
            return True
        text = (url or "").strip()
        if not text or text == "local":
            return True  # the hub's own capabilities
        host = (urllib.parse.urlsplit(text if "://" in text else f"https://{text}")
                .hostname or "").lower()
        if _is_loopback(host) or any(host == d or host.endswith("." + d)
                                     for d in self.domains):
            return True
        self.excluded.add(host or text)
        return False


def _get(url: str, timeout: float, headers: dict[str, str] | None = None
         ) -> tuple[int, Any, str]:
    """(status, parsed-or-None, error). Never raises: a probe that crashes is a probe
    that reports nothing, and reporting nothing is the failure mode this file exists to
    remove."""
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT,
                                               "Accept": "application/json",
                                               **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(1_000_000).decode("utf-8", "replace")
            try:
                return resp.status, json.loads(raw), ""
            except ValueError:
                return resp.status, None, ""
    except urllib.error.HTTPError as exc:
        return exc.code, None, f"HTTP {exc.code}"
    except Exception as exc:  # socket, DNS, TLS, timeout
        return 0, None, f"{type(exc).__name__}: {exc}"[:200]


def _post(url: str, payload: dict[str, Any], timeout: float,
          headers: dict[str, str] | None = None) -> tuple[int, Any, str]:
    """`_get`'s twin for a JSON POST; the body of an error answer is kept, because the
    detail is what tells two 503s apart."""
    req = urllib.request.Request(url, data=json.dumps(payload).encode(), method="POST",
                                 headers={"User-Agent": USER_AGENT,
                                          "Content-Type": "application/json",
                                          "Accept": "application/json", **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(200_000).decode("utf-8", "replace")
            status = resp.status
    except urllib.error.HTTPError as exc:
        raw, status = exc.read(200_000).decode("utf-8", "replace"), exc.code
    except Exception as exc:
        return 0, None, f"{type(exc).__name__}: {exc}"[:200]
    try:
        return status, json.loads(raw), ""
    except ValueError:
        return status, None, ""


def _hours_since_iso(ts: str, now: float) -> float | None:
    """Age of an ISO-8601 Z timestamp in hours, or None if it cannot be read.

    `time.strptime` rather than `datetime.fromisoformat`, because the canary writes a
    trailing Z and Python 3.9 (the interpreter on one of these hosts) rejects it.
    """
    try:
        parsed = time.strptime(ts.strip().replace("Z", "+0000"), "%Y-%m-%dT%H:%M:%S%z")
        offset = parsed.tm_gmtoff or 0
    except (ValueError, TypeError):
        try:
            parsed = time.strptime(ts.strip()[:19], "%Y-%m-%dT%H:%M:%S")
        except (ValueError, TypeError):
            return None
        offset = 0
    # calendar.timegm reads the fields as UTC. `time.mktime(...) + time.timezone` read them as
    # local time and ignored summer time, so on a host that has it every summer timestamp came
    # out an hour off (14 tests failed on a CET machine after 2026-10-25).
    return (now - (calendar.timegm(parsed) - offset)) / 3600.0


def probe_signer(base: str, timeout: float = 8.0) -> list[Check]:
    """The signer is the only thing here holding a key that can move money."""
    status, body, err = _get(f"{base.rstrip('/')}/status", timeout)
    if status != 200 or not isinstance(body, dict):
        return [Check("signer_reachable", False,
                      f"{base}/status -> {err or status}")]
    checks = [Check("signer_reachable", True, f"{base}/status -> 200")]
    checks.append(Check("signer_ready", bool(body.get("ready")),
                        f"ready={body.get('ready')}"))
    halted = str(body.get("ledger", {}).get("halted") or "")
    checks.append(Check("signer_not_halted", halted == "",
                        "not halted" if halted == "" else f"HALTED: {halted}"))
    return checks


def _tls_context() -> ssl.SSLContext:
    """Default TLS client context with an explicit TLS 1.2+ floor (CodeQL / hardening)."""
    ctx = ssl.create_default_context()
    ctx.minimum_version = ssl.TLSVersion.TLSv1_2
    return ctx


def _tls_failure(host: str, ip: str, timeout: float) -> str:
    """"" if this address serves a valid certificate for `host`, else why it does not."""
    family = socket.AF_INET6 if ":" in ip else socket.AF_INET
    try:
        with socket.socket(family, socket.SOCK_STREAM) as raw:
            raw.settimeout(timeout)
            raw.connect((ip, 443))
            with _tls_context().wrap_socket(
                    raw, server_hostname=host) as tls:
                tls.getpeercert()
        return ""
    except ssl.SSLCertVerificationError as exc:
        # "Hostname mismatch" and "certificate has expired" call for completely different
        # responses — one is a DNS record that should not exist, the other is our own
        # renewal failing — so the reason has to survive into the message.
        reason = str(getattr(exc, "verify_message", "") or exc.reason
                     or "certificate not valid").strip()
    except Exception as exc:
        return type(exc).__name__

    # Whose host is it? The certificate's subject is not readable from the stdlib once
    # verification is off, but an unverified host will happily say who it thinks it is:
    # ask it over plain HTTP with our Host header and read the redirect it answers with.
    hint = ""
    try:
        conn = http.client.HTTPConnection(ip, 80, timeout=min(timeout, 6.0))
        conn.request("GET", "/", headers={"Host": host, "User-Agent": USER_AGENT})
        resp = conn.getresponse()
        location = resp.getheader("Location") or ""
        conn.close()
        if location:
            hint = f", answers http with a redirect to {location[:80]}"
    except Exception:
        pass
    return f"{reason}{hint}"


def probe_dns(hub: str, timeout: float = 8.0) -> list[Check]:
    """Every address the domain resolves to must serve OUR certificate.

    Found live on 2026-08-25: modelmarket.dev had two A records, and one of them belonged
    to a host that presents a certificate for someone else's domain and redirects
    http://modelmarket.dev/ to it. Half of all requests from a client that does not retry
    across addresses failed TLS — measured 10 of 20 from the second host — while every
    single-request health check kept passing, because whichever address answered first was
    usually the right one. A monitor that probes "the hub" through one connection cannot
    see this: it has to look at each address separately.
    """
    host = hub.split("://", 1)[-1].split("/", 1)[0].split(":")[0]
    try:
        infos = socket.getaddrinfo(host, 443, proto=socket.IPPROTO_TCP)
    except OSError as exc:
        return [Check("hub_dns_resolves", False, f"{host}: {type(exc).__name__}: {exc}"[:180])]
    addresses = sorted({info[4][0] for info in infos})
    if not addresses:
        return [Check("hub_dns_resolves", False, f"{host} resolves to nothing")]

    bad = [f"{ip} ({reason})" for ip, reason in
           ((ip, _tls_failure(host, ip, timeout)) for ip in addresses) if reason]

    detail = f"{len(addresses)} address(es): " + ", ".join(addresses)
    if bad:
        detail = (f"{len(bad)}/{len(addresses)} address(es) do NOT serve a valid "
                  f"{host} certificate: " + "; ".join(bad))
    return [Check("hub_dns_all_addresses_valid", not bad, detail)]


DEFAULT_UPTIME_TIMEOUT = 5.0


def probe_uptime(url: str, label: str, timeout: float = DEFAULT_UPTIME_TIMEOUT) -> list[Check]:
    """Does the page answer 2xx within a few seconds? Nothing more.

    Every other hub probe here asks a question about the business — the catalogue, the
    peers, the paywall — and none of them was pointed at a hub the owner wanted watched
    only for being up: on 2026-10-16 hub.attestedmemory.net was down 14:05-14:42Z and
    16:11-16:31Z and this alerter reported every check green, because it had no check for
    it. The timeout is short on purpose: a hub whose event loop is starved queues requests
    instead of refusing them, so "eventually answers" would read as up.
    """
    started = time.monotonic()
    status, _body, err = _get(url, timeout)
    took = time.monotonic() - started
    ok = 200 <= status < 300
    detail = (f"{url} -> {status} in {took:.1f}s" if ok
              else f"{url} -> {err or status} after {took:.1f}s (limit {timeout:.0f}s)")
    return [Check(f"hub_up@{label}", ok, detail)]


def probe_service(url: str, label: str, timeout: float = DEFAULT_UPTIME_TIMEOUT) -> list[Check]:
    """The same "does it answer 2xx" question for a public service that is not a hub.

    THEMIS (themis.modelmarket.dev) shares the apex hub container's network namespace. On
    2026-11-14 the hub was restarted in place at 05:30Z, THEMIS stayed in the dead namespace
    and its page answered 502 until 09:07Z, while its container reported "healthy" the whole
    time (the healthcheck runs inside that dead namespace) and this alerter had no check for
    it. Only a request from outside sees that failure.
    """
    [check] = probe_uptime(url, label, timeout)
    return [Check(f"service_up@{label}", check.ok, check.detail)]


def probe_hub(hub: str, timeout: float = 20.0) -> list[Check]:
    """What a customer sees: the catalogue, and whether it still says it takes money."""
    base = hub.rstrip("/")
    status, body, err = _get(f"{base}/ai-market/v2/manifest", timeout)
    if status != 200 or not isinstance(body, dict):
        return [Check("hub_manifest", False, f"{base}/ai-market/v2/manifest -> {err or status}")]
    caps = body.get("total_capabilities")
    checks = [Check("hub_manifest", True, f"manifest served, {caps} capabilities")]
    # A catalogue that empties itself is the shape federation failures take: every peer
    # unreachable looks exactly like a hub with nothing to sell.
    checks.append(Check("hub_catalogue_not_empty", bool(caps),
                        f"total_capabilities={caps}"))

    status, body, err = _get(f"{base}/ai-market/v2/stats/live?limit=1", timeout)
    ok = status == 200 and isinstance(body, dict)
    checks.append(Check("hub_stats_live", ok,
                        "stats/live answered" if ok else f"stats/live -> {err or status}",
                        critical=False))
    return checks


def _federation_label(hub: str) -> str:
    """Stable, readable suffix identifying which hub a federation check is about."""
    netloc = urllib.parse.urlsplit(hub if "://" in hub else f"https://{hub}").netloc
    return (netloc or hub.strip()).strip("/")


def _split_hub_entry(entry: str) -> tuple[str, str]:
    """``label=url`` -> (label, url); a bare url -> (host, url).

    An alias is how a hub is named on a page. The Independent AI Hub is a deliberately
    independent node of an open federation, and reading "@independent" on an alert says
    that; reading a bare hostname does not. Naming, not filtering — it is watched exactly
    like every other hub.
    """
    text = (entry or "").strip()
    label, sep, url = text.partition("=")
    label, url = label.strip(), url.strip()
    if not sep or "//" in label or not url:
        return _federation_label(text), text
    if "://" not in url:
        url = f"https://{url}"
    return label, url.rstrip("/")


def probe_federation(hub: str, timeout: float = 20.0, now: float | None = None,
                     stale_hours: float | None = None, label: str = "",
                     scope: Scope | None = None) -> list[Check]:
    """Is every peer still being indexed, or has one quietly frozen?

    ``probe_hub`` catches a catalogue that empties itself. It cannot catch the
    partial version, which is the one that actually happened: ATLAS rotated its
    signing key, the Hub rejected the new one fail-closed as a possible takeover,
    and kept serving its last-indexed ATLAS catalogue — six of seven capabilities,
    the $0.12 SKU simply absent. Nothing went red. Two Hubs stayed that way for
    five days, and the only symptom anywhere was a bar on an analytics dashboard.

    Both signals come off the public peers endpoint, so this works from a host that
    holds no admin token.

    ``label`` suffixes the check names so several hubs can be watched at once. Every
    hub keeps its own peer index, and one hub's index being healthy says nothing about
    another's: Signal Hunt sat with two peers un-recrawled for 21 days while the apex
    hub was fine. The primary hub passes no label, so its check names — and the state
    history keyed on them — stay exactly as they were.

    With a ``scope``, peers outside it do not count towards the pin and freshness verdicts:
    a hub of ours that stops re-crawling somebody else's node is that node's operator's
    business. They are still counted in the detail, so the number never looks smaller
    than the list.
    """
    now = time.time() if now is None else now
    if stale_hours is None:
        stale_hours = float(os.environ.get("AICOM_ALERT_PEER_STALE_HOURS", "26") or 26)
    base = hub.rstrip("/")
    tag = f"@{label}" if label else ""
    status, body, err = _get(f"{base}/ai-market/v2/federation/peers", timeout)
    if status != 200 or not isinstance(body, dict):
        return [Check(f"hub_federation_peers{tag}", False,
                      f"{base}/ai-market/v2/federation/peers -> {err or status}")]
    peers = body.get("peers")
    if not isinstance(peers, list):
        return [Check(f"hub_federation_peers{tag}", False,
                      "peers endpoint returned no peer list")]

    listed = len(peers)
    peers = [p for p in peers if isinstance(p, dict)
             and (scope is None or scope.allows(str(p.get("url") or "")))]
    outside = listed - len(peers)
    checks = [Check(f"hub_federation_peers{tag}", True,
                    f"{listed} peer(s) listed"
                    + (f", {outside} outside the watched scope" if outside else ""))]

    rejected = [
        str(p.get("name") or p.get("url") or "?")
        for p in peers
        if isinstance(p, dict) and str(p.get("status") or "") == "key_mismatch"
    ]
    # Name them: the reason field is not always populated, and an operator who has to
    # go find out which peer is rejected loses the head start this check exists to give.
    checks.append(Check(
        f"hub_federation_pins_accepted{tag}", not rejected,
        "no rejected key pins" if not rejected
        else f"key pin rejected for: {', '.join(sorted(rejected))} "
             f"(re-pin after a legitimate rotation, POST /federation/peers/repin)",
    ))

    stalest_name, stalest_hours = "", None
    for peer in peers:
        if not isinstance(peer, dict):
            continue
        age = _hours_since_iso(str(peer.get("last_crawl") or ""), now)
        if age is None:
            continue
        if stalest_hours is None or age > stalest_hours:
            stalest_hours, stalest_name = age, str(peer.get("name") or peer.get("url") or "?")
    if stalest_hours is None:
        # No parseable crawl stamp anywhere is itself a finding, not a pass: it is what a
        # crawler that has never run looks like.
        checks.append(Check(f"hub_federation_crawl_fresh{tag}", False,
                            "no peer reports a parseable last_crawl"))
    else:
        checks.append(Check(
            f"hub_federation_crawl_fresh{tag}", stalest_hours <= stale_hours,
            f"stalest peer crawl: {stalest_name} {stalest_hours:.1f}h ago "
            f"(threshold {stale_hours:.0f}h)",
        ))

    # A hub that cannot check ML-DSA-65 refuses every hybrid-signing peer — all of ours — and
    # otherwise looks healthy: its own catalogue still serves. Hubs since 3.15.18 report it in
    # /health; an older hub has no such field and is not judged on it.
    status, health, _err = _get(f"{base}/ai-market/v2/health", timeout)
    if status == 200 and isinstance(health, dict) and "pqc_can_verify" in health:
        can = health.get("pqc_can_verify") is True
        checks.append(Check(
            f"hub_pq_verify{tag}", can,
            "can verify post-quantum signatures" if can
            else "cannot verify post-quantum (ML-DSA-65) signatures: every hybrid-signing peer "
                 "is refused; install aimarket-hub[pqc] (dilithium-py) and restart",
        ))
    return checks


def _host(url: str) -> str:
    return (urllib.parse.urlsplit(url if "://" in url else f"https://{url}").hostname or "").lower()


def probe_nodes_sign_hybrid(nodes: list[str], timeout: float = 15.0) -> list[Check]:
    """Do our seller nodes sign Ed25519 + ML-DSA-65, in the well-known AND the manifest?

    2026-11-15: the fronts of esim.modelmarket.dev and domains.modelmarket.dev were started without
    AIMARKET_PQC=1 and signed Ed25519 only. Every hub of ours accepted that, so nothing here was red,
    while hub.attestedmemory.net (which requires a post-quantum signature) kept both pending for
    weeks. A node that falls back to classic after it has signed hybrid is worse: the ratchet on our
    own hubs refuses a peer that withdraws its pinned ML-DSA key. The structure is checked here (a
    `pq_value` under `ml-dsa-65`); the hubs verify the cryptography on every crawl.
    """
    checks: list[Check] = []
    for url in nodes:
        base = url.rstrip("/")
        missing = []
        for path in ("/.well-known/ai-market.json", "/ai-market/v2/manifest"):
            status, body, err = _get(f"{base}{path}", timeout)
            sig = body.get("signature") if isinstance(body, dict) else None
            if status != 200 or not isinstance(sig, dict):
                missing.append(f"{path}: {err or status or 'no signature'}")
            elif not (sig.get("pq_value") and str(sig.get("pq_algorithm") or "").lower() == "ml-dsa-65"):
                missing.append(f"{path}: Ed25519 only")
        checks.append(Check(
            f"node_signs_hybrid@{_host(base)}", not missing,
            "signs Ed25519 + ML-DSA-65" if not missing
            else "; ".join(missing) + " — recreate the front with scripts/seller_node_front.sh",
        ))
    return checks


def probe_nodes_admitted(hubs: list[str], nodes: list[str], timeout: float = 20.0) -> list[Check]:
    """Is each of our seller nodes an active peer of each named hub, not stuck in its pending list?

    Not a page: a node waiting at one hub is a gap in reach, not an outage. The hub's own assay
    blockers are quoted, so the digest says what to fix.
    """
    checks: list[Check] = []
    for hub in hubs:
        base = hub.rstrip("/")
        status, body, err = _get(f"{base}/ai-market/v2/federation/peers", timeout)
        if status != 200 or not isinstance(body, dict):
            checks.append(Check(f"hub_admits_our_nodes@{_host(base)}", False,
                                f"peers endpoint -> {err or status}", critical=False))
            continue
        active = {_host(str(p.get("url") or p.get("hub_url") or ""))
                  for p in body.get("peers") or [] if isinstance(p, dict)}
        pending = {_host(str(p.get("url") or "")): p
                   for p in body.get("pending") or [] if isinstance(p, dict)}
        waiting = []
        for node in nodes:
            host = _host(node)
            if host == _host(base) or host in active:
                continue
            row = pending.get(host) or {}
            why = "; ".join(f"{b.get('id')}: {str(b.get('detail') or '')[:120]}"
                            for b in (row.get("assay_blockers") or [])[:2] if isinstance(b, dict))
            waiting.append(f"{host} ({row.get('status') or 'not listed'}{': ' + why if why else ''})")
        checks.append(Check(
            f"hub_admits_our_nodes@{_host(base)}", not waiting,
            f"all {len(nodes)} of our nodes are active peers" if not waiting
            else "not admitted: " + " | ".join(waiting),
            critical=False,
        ))
    return checks


def hybrid_nodes_from_env(raw: str | None = None) -> list[str]:
    """Our seller nodes that must sign hybrid. ``AICOM_ALERT_HYBRID_NODES`` overrides; empty = off."""
    if raw is None:
        raw = os.environ.get("AICOM_ALERT_HYBRID_NODES",
                             "https://esim.modelmarket.dev,https://domains.modelmarket.dev")
    return [p.strip() for p in raw.replace(";", ",").split(",") if p.strip()]


def admission_hubs_from_env(primary: str, raw: str | None = None) -> list[str]:
    """Hubs whose admission of our nodes is watched: the primary, plus hubs named one by one in
    ``AICOM_ALERT_ADMISSION_HUBS``. Named, so not filtered by the scope — the owner asked on
    2026-11-15 for hub.attestedmemory.net to stop refusing our nodes unnoticed."""
    if raw is None:
        raw = os.environ.get("AICOM_ALERT_ADMISSION_HUBS", "")
    out = [primary.rstrip("/")]
    for part in raw.replace(";", ",").split(","):
        url = part.strip().rstrip("/")
        if url and "://" not in url:
            url = f"https://{url}"
        if url and _host(url) not in {_host(u) for u in out}:
            out.append(url)
    return out


def discover_federation_hubs(hub: str, timeout: float = 20.0,
                             scope: Scope | None = None) -> list[str]:
    """Every hub in this federation that keeps a peer index of its own.

    Derived from the federation, not from a list somebody maintains. A hand-kept list
    has the failure mode it is meant to fix: two hubs kept their own indexes, both went
    21 days without re-crawling a peer, and the only reason nobody knew is that nobody
    had listed them. An earlier version of this file tried to patch that with a check
    that the list was complete, plus an "ignore" list for hubs someone had decided were
    not ours to watch. Both were wrong. The federation is open — hubs join it without
    asking, exactly as intended — so "ours" is not a property this alerter can read, and
    the one hub that got classified as somebody else's turned out to be ours and to have
    a real rejected key pin at that moment.

    So the alerter still classifies nothing. The owner does, through `Scope`: a list of
    domains that are this ecosystem, declared rather than inferred. A new hub under one of
    them is watched the hour it appears, with nobody editing a config; one outside them is
    named in the digest as not watched, never dropped silently.

    Costs one request per peer, so this runs in ``full`` mode. A satellite publishes no
    peer list and so never appears.
    """
    status, body, err = _get(f"{hub.rstrip('/')}/ai-market/v2/federation/peers", timeout)
    if status != 200 or not isinstance(body, dict) or not isinstance(body.get("peers"), list):
        return []
    found: list[str] = []
    for peer in body["peers"]:
        if not isinstance(peer, dict):
            continue
        url = str(peer.get("url") or "").strip().rstrip("/")
        if not url or (scope is not None and not scope.allows(url)):
            continue
        pstatus, pbody, _ = _get(f"{url}/ai-market/v2/federation/peers", min(timeout, 10.0))
        if pstatus != 200 or not isinstance(pbody, dict):
            continue
        peers = pbody.get("peers")
        if isinstance(peers, list) and peers:
            found.append(url)
    return found


def _check_target(name: str) -> str:
    """The URL or host a check is about, if its name carries one (`x[url]`, `x@label`)."""
    match = re.match(r"^[A-Za-z0-9_]+\[(.+)\]$", name)
    if match:
        return match.group(1)
    if name.startswith("tls_expiry:"):
        return name.split(":", 1)[1]
    return name.split("@", 1)[1] if "@" in name else ""


def probe_status_page(url: str, timeout: float = 20.0, now: float | None = None,
                      scope: Scope | None = None) -> list[Check]:
    """Is the daily canary still running at all? Its own silence is invisible otherwise."""
    now = time.time() if now is None else now
    status, body, err = _get(url, timeout)
    if status != 200 or not isinstance(body, dict):
        return [Check("canary_status_published", False, f"{url} -> {err or status}")]
    age = _hours_since_iso(str(body.get("checked_at", "")), now)
    if age is None:
        return [Check("canary_status_published", False,
                      f"unreadable checked_at: {body.get('checked_at')!r}")]
    fresh = age <= STATUS_STALE_HOURS
    checks = [Check("canary_status_fresh", fresh,
                    f"published {age:.1f}h ago" if fresh
                    else f"STALE: published {age:.1f}h ago (cron dead?)")]
    # The canary on the hub's host probes every provider the hub sells, other ecosystems'
    # included; only failures about ours may turn this check red.
    failed = [c.get("name") for c in body.get("checks", [])
              if not c.get("ok") and c.get("critical")
              and (scope is None or not _check_target(str(c.get("name") or ""))
                   or scope.allows(_check_target(str(c.get("name") or ""))))]
    checks.append(Check("canary_verdict_ok", not failed,
                        "all canary checks green" if not failed
                        else "canary failing: " + ", ".join(str(f) for f in failed[:6])))
    return checks


def probe_journey(url: str, timeout: float = 20.0, now: float | None = None) -> list[Check]:
    """Can a stranger still buy? pov-demo/journey.py walks the whole buyer path against the
    UNI bubble using only what the hub publishes. Every end-to-end script before it read its
    addresses from its own constants, so none noticed when the hub stopped publishing what a
    buyer needs (2026-10-03)."""
    now = time.time() if now is None else now
    status, body, err = _get(url, timeout)
    if status != 200 or not isinstance(body, dict):
        return [Check("uni_journey_published", False, f"{url} -> {err or status}")]
    age = _hours_since_iso(str(body.get("checked_at", "")), now)
    if age is None:
        return [Check("uni_journey_published", False, f"unreadable checked_at: {body.get('checked_at')!r}")]
    fresh = age <= JOURNEY_STALE_HOURS
    failed = [str(c.get("name")) for c in body.get("checks", []) if not c.get("ok") and c.get("critical")]
    return [Check("uni_journey_fresh", fresh, f"ran {age:.1f}h ago" if fresh else f"STALE: ran {age:.1f}h ago (timer dead?)"),
            Check("uni_journey_ok", not failed and bool(body.get("checks")),
                  "a stranger can buy end to end" if not failed else "the journey broke at: " + ", ".join(failed[:6]))]


def probe_uni_demo_chain(url: str, timeout: float = 20.0) -> list[Check]:
    """Is the UNI demo chain (charity lottery, ACEX) up? It lives inside the UNI monitor and
    no other check reads it: on 2026-10-03 its anvil could not load a state file cut short,
    and it was down for 14 hours while all 42 checks stayed green."""
    status, body, err = _get(url, timeout)
    if status != 200 or not isinstance(body, dict):
        return [Check("uni_demo_chain_up", False, f"{url} -> {err or status}")]
    contracts = body.get("contracts") if isinstance(body.get("contracts"), dict) else {}
    ready = bool(body.get("blockchain_ready"))
    lottery = str(contracts.get("evm_lottery") or "")
    ok = ready and bool(lottery)
    checks = [Check("uni_demo_chain_up", ok,
                    "demo chain up, lottery " + lottery[:10] if ok else
                    f"blockchain_ready={ready}, lottery={'set' if lottery else 'missing'}")]
    if not ok:
        return checks
    # 2026-11-14: for two weeks or more the lottery address was the NFT's, so no lottery was
    # deployed and every round reverted; this check said "lottery set" the whole time.
    twin = next((k for k, v in contracts.items()
                 if k != "evm_lottery" and str(v or "").lower() == lottery.lower()), "")
    feed = body.get("lottery_feed")
    if twin:
        checks.append(Check("uni_lottery_rounds", False,
                            f"the lottery address {lottery[:10]} is the {twin} contract's: no lottery is deployed"))
    elif isinstance(feed, dict):  # monitors before 2026-11-14 do not publish it
        age = feed.get("age_s")
        fresh = isinstance(age, (int, float)) and age <= UNI_LOTTERY_FEED_STALE_S
        checks.append(Check("uni_lottery_rounds", fresh,
                            f"round {feed.get('round')} reported {age:.0f} s ago" if fresh else
                            "the relayer has reported no round since the monitor started" if age is None else
                            f"no round reported for {age / 60:.0f} min (last: round {feed.get('round')})"))
    return checks


def probe_momus_quality(url: str, timeout: float = 20.0, now: float | None = None) -> list[Check]:
    """Does MOMUS's signed receipt for the live WARDEN build still say "passed"? Every HISTOR
    deploy and every WARDEN publish refuses to go ahead without it. On 2026-11-14 the daily run
    failed because the sandbox observer had been patched the day before and MOMUS still pinned
    the old one (3 of 3 live sandbox cases incomplete, nothing missed). Nothing read the receipt,
    and it surfaced 16 hours later when a release stopped at the gate."""
    now = time.time() if now is None else now
    status, body, err = _get(url, timeout)
    if status != 200 or not isinstance(body, dict):
        return [Check("momus_quality_published", False, f"{url} -> {err or status}")]
    try:
        report = json.loads(base64.b64decode(str(body.get("payload", "")), validate=True))
    except (ValueError, TypeError):
        report = None
    if not isinstance(report, dict):
        return [Check("momus_quality_published", False, "the receipt's payload is not readable JSON")]
    run = str(report.get("run") or "?")
    evaluated = report.get("evaluatedAt")
    age = (now - evaluated) / 3600 if isinstance(evaluated, (int, float)) else None
    fresh = age is not None and age <= MOMUS_QUALITY_STALE_HOURS
    checks = [Check("momus_quality_fresh", fresh,
                    f"run {run}, {age:.1f}h ago" if fresh else
                    "the receipt has no evaluatedAt" if age is None else
                    f"STALE: run {run} was {age:.1f}h ago (momus-quality.timer on admin-vps dead?)")]
    if report.get("status") == "passed":
        return checks + [Check("momus_quality_passed", True, f"run {run} passed")]
    if report.get("status") == "running":
        # The receipt says "running" while a cycle runs: about 2 minutes daily, about 40 when the
        # observer pin changed. Dropping the check instead would drop an open alert's state.
        stuck = age is None or age > MOMUS_QUALITY_RUNNING_HOURS
        return checks + [Check("momus_quality_passed", not stuck,
                               f"run {run} is still running after {age:.1f}h (stuck?)" if stuck and age is not None
                               else "a running receipt has no evaluatedAt" if stuck
                               else f"run {run} in progress")]
    why: list[str] = []
    for name, suite in sorted((report.get("suites") or {}).items()):
        if isinstance(suite, dict) and not suite.get("passed"):
            c = suite.get("counts") or {}
            why.append(f"{name}: missed {c.get('missed')}, false positives {c.get('falsePositives')}, "
                       f"incomplete {c.get('incomplete')}")
    for key, label in (("behaviour", "behaviour campaign"), ("behaviourSmoke", "daily live sandbox check")):
        part = report.get(key)
        if not isinstance(part, dict) or part.get("passed"):
            continue
        why.append(f"{label}: missed {part.get('missed')}, false positives {part.get('falsePositives')}, "
                   f"incomplete {part.get('incomplete')} of {part.get('executed')}")
        if part.get("incomplete") and not part.get("missed") and not part.get("falsePositives"):
            # The 2026-10-12 and 2026-11-14 failures: a changed observer, an old pin.
            why.append(f"only incomplete: compare MOMUS's observerSha256 {str(part.get('observerSha256'))[:12]}… "
                       "with sha256 of /usr/local/bin/histor-observe on the sandbox hosts")
    discovery = report.get("discovery") or {}
    if isinstance(discovery, dict) and discovery.get("status") not in (None, "complete"):
        why.append(f"adversarial discovery: {discovery.get('status')}")
    return checks + [Check("momus_quality_passed", False,
                           f"run {run} {report.get('status')}: " + ("; ".join(why) or "no failing part named"))]


def probe_hestia_guard(url: str, timeout: float = 20.0, now: float | None = None) -> list[Check]:
    """Is the HESTIA hearth's compose folder still on its host, and is its guard alive?

    On 2026-11-19 /root/claudecode was found missing on the hearth's host: the compose files and the
    only copy of hestia/.env. The containers kept running from named volumes, so every probe of the
    hearth stayed green; a redeploy or a compose restart would have had nothing to read. Nobody knows
    when it went. aicom-hestia-guard now copies the folder hourly, puts back what is missing every
    5 minutes and publishes what it saw. A restore is a page too: the guard hides the damage, and
    whatever deleted the folder is still on that host."""
    now = time.time() if now is None else now
    status, body, err = _get(url, timeout)
    if status != 200 or not isinstance(body, dict):
        return [Check("hestia_guard_published", False, f"{url} -> {err or status}")]
    age = _hours_since_iso(str(body.get("generated_at", "")), now)
    if age is None or age > HESTIA_GUARD_STALE_HOURS:
        return [Check("hestia_guard_published", False,
                      f"unreadable generated_at: {body.get('generated_at')!r}" if age is None
                      else f"STALE: the guard last ran {age:.1f}h ago (aicom-hestia-guard-repair.timer dead?)")]
    checks = [Check("hestia_guard_published", True, f"guard ran {age * 60:.0f} min ago")]
    missing = body.get("missing")
    whole = body.get("ok") is True and missing == 0
    first = ", ".join(str(p)[:80] for p in body.get("missing_first") or [])
    checks.append(Check("hestia_tree_whole", whole,
                        "every required path is there" if whole
                        else f"{missing} paths missing and not restored: {first or 'not named'}"))
    copied = _hours_since_iso(str(body.get("snapshot_at") or ""), now)
    fresh = copied is not None and copied <= HESTIA_GUARD_COPY_STALE_HOURS
    checks.append(Check("hestia_guard_copy_fresh", fresh,
                        f"copied {copied * 60:.0f} min ago" if fresh else
                        "no copy taken yet" if copied is None else
                        f"STALE: last copy {copied:.1f}h ago (the guard refuses to copy an incomplete folder)"))
    restored = _hours_since_iso(str(body.get("restored_at") or ""), now)
    recent = restored is not None and restored <= HESTIA_GUARD_RESTORE_REPORT_HOURS
    checks.append(Check("hestia_tree_untouched", not recent,
                        f"files were put back {restored * 60:.0f} min ago: something on the host deleted them "
                        "(journalctl -u 'aicom-hestia-guard*')" if recent else "nothing had to be put back"))
    return checks


def probe_remediation_loop(url: str, timeout: float = 20.0) -> list[Check]:
    """Does the MOMUS -> SKOPOS -> AI-Factory fix loop still get patches out of the fixer?

    From September to 2026-11-16 the fixer refused every ticket (it could not verify MOMUS's new
    post-quantum signature). Each job escalated after three refusals; no counter said "the fixer
    has not written a single patch", and it was found only when the first code findings all
    escalated in one morning. Counts are over the conductor's 24 h window."""
    status, body, err = _get(url, timeout)
    if status != 200 or not isinstance(body, dict):
        return [Check("remediation_stats_published", False, f"{url} -> {err or status}")]
    checks = [Check("remediation_stats_published", True, f"{body.get('total', '?')} jobs on record")]
    refused, patched = body.get("fixer_refused_jobs"), body.get("fixer_patched_jobs")
    if not isinstance(refused, int) or not isinstance(patched, int):
        checks.append(Check("remediation_fixer_answers", False,
                            "the conductor does not report fixer answers (image older than 2026-11-16?)"))
    elif refused and not patched:
        checks.append(Check("remediation_fixer_answers", False,
                            f"the fixer refused {refused} job(s) in 24 h and sent no patch: read "
                            "`docker logs remediation-fixer` on admin-vps (a Blame it cannot verify, a scope "
                            "it does not allow, a model error)"))
    else:
        checks.append(Check("remediation_fixer_answers", True,
                            f"24 h: {patched} job(s) got a patch, {refused} got a refusal"))
    checks.append(Check("remediation_breaker_closed", not body.get("breaker_open"),
                        "the remediation circuit breaker is OPEN: the loop deploys nothing until an "
                        "operator clears it" if body.get("breaker_open") else "breaker closed"))
    return checks


def declared_names_from_env(raw: str | None = None) -> list[str]:
    raw = os.environ.get("AICOM_ALERT_DECLARED_NAMES") if raw is None else raw
    if raw is None:
        return list(DEFAULT_DECLARED_NAMES)
    return [n.strip() for n in raw.split(",") if n.strip()]


def _short_digest(value: Any) -> str:
    text = str(value) if value else ""
    return text[:18] + "…" if len(text) > 18 else text or "nothing"


def probe_histor_web(url: str, timeout: float = 20.0, now: float | None = None) -> list[Check]:
    """Is yesterday's or today's reading of the websites in the signed log, and did it cover the list?"""
    now = time.time() if now is None else now
    status, body, err = _get(url, timeout)
    day = body.get("day") if isinstance(body, dict) else None
    age = _hours_since_iso(str(day.get("endedAt", "")), now) if isinstance(day, dict) else None
    if status != 200 or age is None:
        return [Check("histor_web_daily", False, f"{url} -> {err or status}, no readable day")]
    try:
        listed, read = int(day["listed"]), int(day["read"])
    except (KeyError, TypeError, ValueError):
        return [Check("histor_web_daily", False, f"{url}: listed and read are not numbers")]
    detail = f"reading of {day.get('date')} ended {age:.1f} h ago, {read:,} of {listed:,} sites"
    return [Check("histor_web_daily", age <= HISTOR_WEB_STALE_HOURS and read >= 0.9 * listed > 0, detail)]


def probe_histor_evidence(url: str, timeout: float = 20.0) -> list[Check]:
    """Does HISTOR's dated-changes answer still carry the reviewed ScraperWatch record for F7 row 31?"""
    status, body, err = _post(url, HISTOR_EVIDENCE_QUESTION, timeout)
    if status != 200 or not isinstance(body, dict):
        return [Check("histor_external_evidence", False, f"{url} -> {err or status}")]
    found = body.get("externalEvidence")
    total = found.get("total") if isinstance(found, dict) else None
    ok = (isinstance(found, dict) and found.get("provider") == "ScraperWatch"
          and found.get("sourceSha256") == HISTOR_EVIDENCE_SOURCE and isinstance(total, int) and total >= 1)
    detail = ("the AstroWay question (F7 row 31) carries ScraperWatch's reviewed record" if ok else
              "the AstroWay question (F7 row 31) answers without ScraperWatch's reviewed record "
              f"(verdict {body.get('verdict')}, evidence {_short_digest(found and found.get('sourceSha256'))})")
    return [Check("histor_external_evidence", ok, detail)]


def probe_histor_backlog(url: str, timeout: float = 20.0, now: float | None = None,
                         history: dict[str, Any] | None = None) -> tuple[list[Check], str]:
    """Does HISTOR keep pace with its remote reads? Returns the check and, while it is behind, a note for the door
    checks: a door that seems to differ may only be a read days old. Fails when more than HISTOR_BACKLOG_RATIO of the
    scheduled reads are overdue for HISTOR_BACKLOG_GRACE_S (with ``history``; at once without it)."""
    now = time.time() if now is None else now
    status, body, err = _get(url, timeout)
    rp = body.get("remotePolling") if isinstance(body, dict) else None
    if status != 200 or not isinstance(rp, dict):
        return [Check("histor_remote_keeps_pace", False, f"{url} -> {err or status}")], ""
    try:
        scheduled, overdue = int(rp.get("scheduled") or 0), int(rp.get("overdue") or 0)
        mean_gap = float(rp.get("lastGapMeanSeconds") or 0)
    except (TypeError, ValueError):
        return [Check("histor_remote_keeps_pace", False, f"{url}: remotePolling is not numeric")], ""
    ratio = overdue / scheduled if scheduled else 0.0
    if rp.get("lastGapMeanSeconds") is None and ratio > HISTOR_BACKLOG_RATIO:
        note = f"HISTOR's log is on its first remote pass ({scheduled - overdue:,} of {scheduled:,} read), so this read may be stale"
        detail = (f"first remote pass of a new log: {scheduled - overdue:,} of {scheduled:,} endpoints read, "
                  f"no gap measured yet")
        if history is None:
            return [Check("histor_remote_keeps_pace", True, detail)], note
        history.pop("since", None)
        try:
            first = float(history.setdefault("first_since", now))
        except (TypeError, ValueError):
            first = history["first_since"] = now
        held = now - first
        ok = held < HISTOR_FIRST_PASS_GRACE_S
        return [Check("histor_remote_keeps_pace", ok, detail + (
            f"; for {held / 3600:.1f} h, pages after {HISTOR_FIRST_PASS_GRACE_S // 3600} h" if ok
            else f"; still under way after {held / 3600:.1f} h"))], note
    if history is not None:
        history.pop("first_since", None)
    detail = (f"{overdue:,} of {scheduled:,} remote reads overdue ({ratio:.0%}), mean gap at the last read "
              f"{mean_gap / 3600:.1f} h")
    if ratio <= HISTOR_BACKLOG_RATIO:
        if history is not None:
            history.pop("since", None)
        return [Check("histor_remote_keeps_pace", True, detail)], ""
    note = f"HISTOR is behind: {overdue:,} remote reads overdue, so this read may be stale"
    if history is None:
        return [Check("histor_remote_keeps_pace", False, detail)], note
    try:
        since = float(history.setdefault("since", now))
    except (TypeError, ValueError):  # a damaged state file must not stop the alerter
        since = history["since"] = now
    held = now - since
    ok = held < HISTOR_BACKLOG_GRACE_S
    tail = (f"; for {held / 60:.0f} min, pages after {HISTOR_BACKLOG_GRACE_S // 3600} h" if ok
            else f"; for {held / 3600:.1f} h")
    return [Check("histor_remote_keeps_pace", ok, detail + tail)], note


def probe_declared_doors(url: str, names: list[str], timeout: float = 20.0, now: float | None = None,
                         history: dict[str, Any] | None = None, stale_note: str = "") -> list[Check]:
    """Does each MCP door of ours still serve the tool list its signed statement declares?

    On 2026-12-07 at 05:16 UTC the gateway was rolled with a rewritten warden_scan description and no new
    statement. The registry entry dev.modelmarket/mcp-security went on pointing at the 1.0.4 statement, which
    declared a tool set the door no longer served, and HISTOR's public /declared page showed our own entry as
    differing for about 15 hours, until a person happened to read it. The fix was a new signed statement and a
    registry version (artifacts/addon-declarations-2026-12-07).

    This reads the same list. An entry fails when HISTOR reads another tool set at the door than the statement
    declares, or when the entry is not in the list (its statement stopped verifying, or the entry left the
    registry). With ``history`` (the alert state) it fails only after that has lasted DECLARED_GRACE_S, because
    a release changes the door first and HISTOR takes the new statement at its next hourly read of the
    registry. Without it, it fails at once.

    HISTOR reads a door every six hours, and every 30 minutes for a week after a change, so a changed door
    shows here that much later."""
    now = time.time() if now is None else now
    status, body, err = _get(url, timeout)
    signed = body.get("signed") if isinstance(body, dict) else None
    if status != 200 or not isinstance(signed, list):
        return [Check("declared_index_published", False, f"{url} -> {err or status}")]
    rows: dict[str, list[dict[str, Any]]] = {}
    for row in signed:
        if isinstance(row, dict):
            rows.setdefault(str(row.get("name")), []).append(row)
    checks = [Check("declared_index_published", True, f"{len(signed)} signed statements listed")]
    for name in names:
        def door(ok: bool, detail: str, name: str = name) -> Check:
            return Check(f"door_matches_statement[{name}]", ok, detail)

        listed = rows.get(name) or []
        differing = [r for r in listed if r.get("agrees") is not True]
        if listed and not differing:
            if history is not None:
                history.pop(name, None)
            checks.append(door(True, f"statement {listed[0].get('version')}: the door serves the declared tool set "
                                     f"{_short_digest(listed[0].get('declaredToolSetDigest'))}"))
            continue
        if differing:
            row = differing[0]
            detail = (f"statement {row.get('version')} declares {_short_digest(row.get('declaredToolSetDigest'))}, "
                      f"HISTOR reads {_short_digest(row.get('observedToolSetDigest'))} at {row.get('endpoint')}: "
                      "publish a new signed statement and a registry version "
                      "(artifacts/addon-declarations-2026-12-07/README.md)")
        else:
            detail = ("not among the signed statements HISTOR could verify: the statement no longer verifies "
                      "or is not served, or the entry left the registry")
        if stale_note:
            detail = f"{stale_note} (check histor_remote_keeps_pace first); {detail}"
        if history is None:
            checks.append(door(False, detail))
            continue
        try:
            since = float(history.setdefault(name, now))
        except (TypeError, ValueError):  # a damaged state file must not stop the alerter
            since = history[name] = now
        held = now - since
        if held >= DECLARED_GRACE_S:
            checks.append(door(False, f"{detail}; for {held / 3600:.1f} h"))
        else:
            checks.append(door(True, f"{detail}; for {held / 60:.0f} min, pages after {DECLARED_GRACE_S // 3600} h"))
    return checks


def probe_deposit_watch(hubs: list[str], timeout: float = 20.0, scope: Scope | None = None,
                        now: float | None = None) -> list[Check]:
    """Is each declared hub watching its top-up wallet, and is any money there that no account claims?

    2026-10-04: the first company-to-company payment was a plain transfer nothing could match;
    it waited until somebody noticed it on chain. Hubs now credit their top-up wallet themselves
    (aimarket_hub/deposit_watch.py) and publish how many deposits are still unattributed and when
    the wallet was last read — a watcher that stopped scanning is not "on", whatever it says.
    With a scope, only hubs inside it are probed; collect() passes none, because the owner names
    these hubs one by one (AICOM_ALERT_DEPOSIT_HUBS), as with the uptime URLs."""
    now = time.time() if now is None else now
    checks: list[Check] = []
    for hub in hubs:
        hub = hub.rstrip("/")
        if scope is not None and not scope.allows(hub):
            continue
        status, body, err = _get(f"{hub}/.well-known/ai-market.json", timeout)
        if status != 200 or not isinstance(body, dict):
            checks.append(Check(f"deposit_watch_on[{hub}]", False, f"well-known -> {err or status}"))
            continue
        topup = (((body.get("payment_rails") or {}).get("credits") or {}).get("topup") or {})
        watch = topup.get("deposit_watch") or {}
        on = watch.get("enabled") is True
        detail = str(watch.get("reason") or "no deposit_watch block (hub older than 3.15.11)")
        last = watch.get("last_scan_at")
        if on and isinstance(last, (int, float)) and now - float(last) > DEPOSIT_WATCH_STALE_S:
            on, detail = False, f"enabled, but the wallet was last read {int((now - float(last)) // 60)} min ago"
        elif on:
            detail = f"wallet {str(watch.get('wallet') or '')[:10]}…, every {watch.get('interval_s')} s"
        checks.append(Check(f"deposit_watch_on[{hub}]", on, detail))
        if watch.get("enabled") is True:
            waiting = int(watch.get("unattributed_deposits") or 0)
            checks.append(Check(f"deposits_unattributed[{hub}]", waiting == 0,
                                "every deposit is credited" if not waiting else
                                f"{waiting} deposit(s) match no account — GET /ai-market/v2/admin/deposits"))
    return checks


#: A received repo smaller than this share of its weekly peak was compacted after losing data.
BACKUP_MIN_SIZE_RATIO = 0.7


def probe_backups(url: str, expected: list[str] | None = None, timeout: float = 20.0,
                  now: float | None = None) -> list[Check]:
    """Did every server's nightly backup reach the receiver?

    Until 2026-10-04 nothing left any host: the hub keys, the credit ledger and the HESTIA
    tenants each lived on one disk. Now every host sends an encrypted backup every night, and
    the receiver, which cannot open them, publishes when each repository last took a commit
    (and its own outgoing backup under `own`). A backup that quietly stopped is what this
    catches — nobody looks at backups until the day they are needed.

    `url` may name several receivers, comma-separated (since 2026-11-10 admin-vps backs up to
    competing-lab, everyone else to PingBlip). A label is fresh when any receiver has it fresh.
    The first receiver's own checks keep their plain names, the others' carry its host. When a
    receiver cannot be read, a label missing from the others is not called missing: it may be
    on the one we could not read, and that receiver's own check already pages.

    A host that publishes its own outgoing backup (`own`) also gets `backup_last_run[label]`: it
    fails as soon as that host's latest run failed and no newer commit for the label reached any
    receiver. Freshness alone waits BACKUP_STALE_HOURS: on 2026-12-05 HISTOR's backup failed at
    03:43 UTC (receiver quota) and `backup_fresh` paged only at 10:05."""
    now = time.time() if now is None else now
    urls = [u.strip() for u in url.split(",") if u.strip()]
    checks: list[Check] = []
    disks: list[Check] = []
    last: dict[str, str] = {}
    own_errors: dict[str, list[str]] = {}
    own_runs: dict[str, tuple[str, bool, list[str]]] = {}  # label -> newest (finished_at, ok, errors)
    unreadable = False
    for i, receiver in enumerate(urls):
        tag = "" if i == 0 else f"[{_host_of(receiver)}]"
        status, body, err = _get(receiver, timeout)
        if status != 200 or not isinstance(body, dict):
            checks.append(Check("backup_status_published" + tag, False, f"{receiver} -> {err or status}"))
            unreadable = True
            continue
        age = _hours_since_iso(str(body.get("generated_at", "")), now)
        if age is None or age > BACKUP_STATUS_STALE_HOURS:
            checks.append(Check("backup_status_published" + tag, False,
                                f"unreadable generated_at: {body.get('generated_at')!r}" if age is None
                                else f"STALE: published {age:.1f}h ago (status timer dead?)"))
            unreadable = True
            continue
        checks.append(Check("backup_status_published" + tag, True, f"published {age * 60:.0f} min ago"))
        seen: dict[str, str] = {}
        for label, row in (body.get("repos") or {}).items():
            seen[str(label)] = str((row or {}).get("last_commit") or "")
        own = body.get("own") if isinstance(body.get("own"), dict) else None
        if own and own.get("label"):
            seen[str(own["label"])] = str(own.get("finished_at") or "") if own.get("ok") else ""
            own_errors[str(own["label"])] = [str(e) for e in own.get("errors") or []]
            finished = str(own.get("finished_at") or "")
            prior = own_runs.get(str(own["label"]))
            if prior is None or _newer_iso(finished, prior[0], now):
                own_runs[str(own["label"])] = (finished, bool(own.get("ok")), own_errors[str(own["label"])])
        for label, when in seen.items():
            before = last.get(label)
            if before is None or _newer_iso(when, before, now):
                last[label] = when
        for label, row in (body.get("repos") or {}).items():
            size, peak = (row or {}).get("size_mb"), (row or {}).get("size_mb_peak_7d")
            if f"backup_not_shrunk[{label}]" in {c.name for c in checks}:
                continue  # a repository being moved shows on two receivers; the first one speaks
            if isinstance(size, (int, float)) and isinstance(peak, (int, float)) and peak > 0:
                # Repos are append-only. Since 2026-12-05 the receiver compacts weekly only when at most
                # 25 % would go (aicom-backup-maintain), which stays above BACKUP_MIN_SIZE_RATIO; a larger
                # drop means segments were compacted away after a mass delete, the moment it became final.
                kept = size >= BACKUP_MIN_SIZE_RATIO * peak
                checks.append(Check(f"backup_not_shrunk[{label}]", kept,
                                    f"{size:.0f} MB of a {peak:.0f} MB weekly peak"))
        free = body.get("free_gb")
        if isinstance(free, (int, float)):
            disks.append(Check("backup_receiver_disk" + tag, free >= BACKUP_MIN_FREE_GB,
                               f"{free:.0f} GB free on the receiver"))
    if unreadable and len(urls) == 1:
        return checks
    for label in (expected if expected else sorted(last)):
        if label not in last:
            if not unreadable:
                checks.append(Check(f"backup_fresh[{label}]", False, "no repository on the receiver"))
            continue
        hours = _hours_since_iso(last[label], now) if last[label] else None
        ok = hours is not None and hours <= BACKUP_STALE_HOURS
        if ok:
            detail = f"last backup {hours:.1f}h ago"
        elif own_errors.get(label):
            detail = "last run failed: " + "; ".join(own_errors[label])[:200]
        else:
            detail = "never" if hours is None else f"STALE: last backup {hours:.1f}h ago"
        checks.append(Check(f"backup_fresh[{label}]", ok, detail))
    for label, (finished, ok, errors) in sorted(own_runs.items()):
        if ok:
            checks.append(Check(f"backup_last_run[{label}]", True, f"last run ok, finished {finished}"))
        elif last.get(label) and finished and _newer_iso(last[label], finished, now):
            checks.append(Check(f"backup_last_run[{label}]", True,
                                f"a run failed at {finished}, a newer backup arrived at {last[label]}"))
        else:
            checks.append(Check(f"backup_last_run[{label}]", False,
                                f"last run failed at {finished or '?'}: " + ("; ".join(errors)[:200] or "no error text")))
    return checks + disks


def _newer_iso(a: str, b: str, now: float) -> bool:
    """Is timestamp `a` more recent than `b`? An empty or unreadable one is never newer."""
    ha = _hours_since_iso(a, now) if a else None
    hb = _hours_since_iso(b, now) if b else None
    return ha is not None and (hb is None or ha < hb)


def probe_fleet(url: str, token: str, timeout: float = 20.0, now: float | None = None,
                expected_hosts: list[str] | None = None,
                disk_history: dict[str, Any] | None = None) -> list[Check]:
    """Is a host running out of disk, no longer reporting, or keeping the wrong time?

    On 2026-10-13 the root disk of admin-vps sat full for half an hour: a leaked cache
    filled it, the nightly backup refused to start, HISTOR lost writes — and nothing paged,
    because only the backup receiver's disk was watched. SKOPOS already receives every
    host's disk usage and writes its own findings at 85 % and 95 %; this reads them from
    its read-only export, together with how old each host's last report is.

    The clock: on 2026-11-28 the HISTOR host was found 16 s behind. Its provider answers NTP from
    one public server only, not the configured one, so systemd-timesyncd had run for 11 days
    without a reply while the transparency log wrote that time into signed records. SKOPOS had the
    number all along (every agent report is stamped by the host and compared with SKOPOS's clock);
    nothing read it.

    The disk, since 2026-12-05: with ``disk_history`` (the alert state) a host at 85-95 % fails only after it has
    stayed there DISK_HIGH_GRACE_S; at 95 % it fails at once. Without it, 85 % fails at once, as before."""
    now = time.time() if now is None else now

    def disk_check(host: str, high: bool, critical: bool, detail: str) -> Check:
        if disk_history is None:
            return Check(f"host_disk[{host}]", not high, detail)
        if not high:
            disk_history.pop(host, None)
            return Check(f"host_disk[{host}]", True, detail)
        since = float(disk_history.setdefault(host, now))
        held = now - since
        if critical or held >= DISK_HIGH_GRACE_S:
            return Check(f"host_disk[{host}]", False, detail + (f" for {held / 3600:.1f} h" if not critical else ""))
        return Check(f"host_disk[{host}]", True,
                     f"{detail} for {held / 60:.0f} min; pages after {DISK_HIGH_GRACE_S // 3600} h or at "
                     f"{DISK_CRITICAL_PCT:.0f} %")

    status, body, err = _get(url, timeout, headers={"X-Skopos-Export-Token": token})
    documents = body.get("documents") if isinstance(body, dict) else None
    if status != 200 or not isinstance(documents, list):
        return [Check("fleet_status_published", False, f"{url} -> {err or status}")]
    checks = [Check("fleet_status_published", True, f"{len(documents)} hosts")]
    # Every enrolled agent and its last ACCEPTED report. A host whose reports are refused has
    # no snapshot and no disk row, so reading documents alone never sees it: on 2026-10-13 a
    # deploy dropped four hosts from SKOPOS's servers.yaml and they sat refused for two hours.
    enrolled = body.get("agents")
    if not isinstance(enrolled, list):
        enrolled = []
    agents = {str(a["server"])[:60]: a.get("last_seen_at")
              for a in enrolled if isinstance(a, dict) and a.get("server")}
    present = set(agents)
    # One line per host that has reported its clock: the newest credential's number speaks for it.
    clocks: dict[str, tuple[str, int]] = {}
    for a in enrolled:
        if not isinstance(a, dict) or not a.get("server"):
            continue
        skew = a.get("clock_skew_s")
        if isinstance(skew, bool) or not isinstance(skew, int):
            continue
        host, seen = str(a["server"])[:60], str(a.get("last_seen_at") or "")
        if host not in clocks or seen > clocks[host][0]:
            clocks[host] = (seen, skew)
    for host, (_seen, skew) in sorted(clocks.items()):
        side = "behind" if skew > 0 else "ahead of"
        checks.append(Check(f"host_clock[{host}]", abs(skew) <= CLOCK_SKEW_MAX_S,
                            f"{abs(skew)} s {side} SKOPOS's clock" if skew else "same second as SKOPOS's clock"))
    for doc in documents:
        if not isinstance(doc, dict) or not doc.get("server"):
            continue
        host = str(doc["server"])[:60]
        present.add(host)
        disks = doc.get("disks") if isinstance(doc.get("disks"), list) else None
        disk_age = _hours_since_iso(str(doc.get("disks_observed_at") or ""), now) if disks is not None else None
        if disk_age is not None:
            # SKOPOS keeps the disks from every report (~5 min): both checks read those.
            fresh = disk_age <= DISK_REPORT_STALE_HOURS
            checks.append(Check(f"host_reporting[{host}]", fresh, f"last report {disk_age * 60:.0f} min ago"))
            full = [d for d in disks if isinstance(d, dict) and isinstance(d.get("use_pct"), (int, float))
                    and d["use_pct"] >= DISK_FULL_PCT]
            checks.append(disk_check(host, bool(full), any(d["use_pct"] >= DISK_CRITICAL_PCT for d in full),
                                     "; ".join(f"{d.get('mount')} at {d['use_pct']:.0f} % ({d.get('avail')} free)" for d in full)[:200]
                                     or f"below {DISK_FULL_PCT:.0f} % on every disk"))
            agents.pop(host, None)
            continue
        if host not in agents:
            age = _hours_since_iso(str(doc.get("observed_at") or ""), now)
            fresh = age is not None and age <= HOST_REPORT_STALE_HOURS
            checks.append(Check(f"host_reporting[{host}]", fresh,
                                "never" if age is None else f"last report {age:.1f}h ago"))
        full = [f for f in doc.get("findings") or []
                if isinstance(f, dict) and str(f.get("title") or "").startswith(DISK_FINDINGS)]
        checks.append(disk_check(host, bool(full),
                                 any(str(f.get("title") or "").startswith("Disk almost full") for f in full),
                                 "; ".join(str(f.get("detail") or f.get("title"))[:120] for f in full)
                                 or "below 85 % on every mount"))
    for host, seen in sorted(agents.items()):
        # An agent reports every ~5 min, so its last accepted report goes stale on the disk clock.
        age = _hours_since_iso(str(seen or ""), now)
        checks.append(Check(f"host_reporting[{host}]", age is not None and age <= DISK_REPORT_STALE_HOURS,
                            "no report accepted yet" if age is None else f"last report {age * 60:.0f} min ago"))
    for host in sorted(set(expected_hosts or []) - present):
        checks.append(Check(f"host_reporting[{host}]", False, "missing from the SKOPOS export"))
    return checks


def probe_settlement(url: str, timeout: float = 20.0, now: float | None = None,
                     label: str = "") -> list[Check]:
    """Is the collector still collecting?

    Submission used to be a human habit: a buyer's signed authorization sat in the hub
    until somebody ran the CLI. `escrow_settlement_sweep.py` now does it on a timer and
    publishes the result next to the canary's status. Automating a manual step without
    watching it just moves the silence — so the sweep going quiet, or leaving money
    unsubmitted, is a paging condition in its own right.
    """
    now = time.time() if now is None else now
    # Another hub's collector (AICOM_ALERT_EXTRA_SETTLEMENTS) is the same checks under
    # `name@label`, so its state, wording and recovery are its own.
    at = f"@{label}" if label else ""
    status, body, err = _get(url, timeout)
    if status != 200 or not isinstance(body, dict):
        # Not critical: the report is young, and a hub that has never swept yet must not
        # page anyone at 3am. The staleness check below is the one that matters.
        return [Check("settlement_report_published" + at, False,
                      f"{url} -> {err or status}", critical=False)]
    age = _hours_since_iso(str(body.get("checked_at", "")), now)
    if age is None:
        return [Check("settlement_report_published" + at, False,
                      f"unreadable checked_at: {body.get('checked_at')!r}", critical=False)]
    fresh = age <= SETTLEMENT_STALE_HOURS
    checks = [Check("settlement_sweep_fresh" + at, fresh,
                    f"swept {age:.1f}h ago" if fresh
                    else f"STALE: last sweep {age:.1f}h ago (timer dead?)")]
    # Money already debited on chain that no transaction has swept out of escrow yet.
    # Nothing can lose it — `expireChannel` is permissionless and pays the hub the same
    # amount — so this is a nudge, not an incident, and it must never page at 3am.
    unc = body.get("uncollected") or {}
    expired_usd = float(unc.get("expired_usd") or 0)
    if expired_usd > 0:
        checks.append(Check("settlement_nothing_expired_uncollected" + at, False,
                            f"${expired_usd:.6f} sits in expired channels "
                            f"({unc.get('expired_uncollected')} of them) — anyone can "
                            f"call expireChannel to collect it",
                            critical=False))
    pending = body.get("pending_usd_after")
    amount_known = type(pending) in (float, int) and pending >= 0
    settled = body.get("ok") is True and amount_known and pending == 0
    if not amount_known:
        detail = "pending amount unknown"
    elif settled:
        detail = "queue empty"
    else:
        detail = f"${pending:.6f} still unsubmitted"
    if body.get("errors"):
        detail += "; errors: " + "; ".join(body["errors"])[:120]
    checks.append(Check("settlement_nothing_stuck" + at, settled, detail))
    return checks


def _seller_label(url: str) -> str:
    """Host AND path: two sellers can share one domain under different prefixes
    (independentai.network/aegis and /kova do), and a label that dropped the path
    would collapse their checks into one name in the state file."""
    split = urllib.parse.urlsplit(url if "://" in url else f"https://{url}")
    return ((split.netloc or url.strip()) + split.path.rstrip("/")).strip("/")


def probe_credit_rail(sellers: list[str], timeout: float = 10.0) -> list[Check]:
    """Can a seller still turn a paid top-up into Hub credit?

    A seller reaches the Hub ledger with the operator's admin token, and the Hub
    enforces that on exactly one call — the one that runs after a buyer has paid.
    Everything else a seller does (publishing capabilities, opening accounts)
    works with a lesser credential, so a wrong or rotated token is healthy right
    up to the first payment, and the first payment is where it must not be found.
    So each seller re-verifies the admin leg on its own beat and publishes the
    verdict; this reads it and needs no secret to do so.
    """
    checks: list[Check] = []
    for entry in sellers:
        base = entry.strip().rstrip("/")
        if not base:
            continue
        label = _seller_label(base)
        status, body, err = _get(f"{base}/health", timeout)
        if err or status != 200 or not isinstance(body, dict):
            checks.append(Check(f"credit_rail_reachable[{label}]", False,
                                f"{base}/health -> {err or status}"))
            continue
        rail = body.get("credit_rail")
        if not isinstance(rail, dict):
            # An older build that does not publish the verdict is not a pass. It
            # is a seller whose money path nobody can see.
            checks.append(Check(f"credit_rail_published[{label}]", False,
                                f"{base} serves no credit_rail verdict"))
            continue
        if not rail.get("enabled"):
            # Selling is switched off here on purpose; nothing to page about.
            checks.append(Check(f"credit_rail_enabled[{label}]", True,
                                "top-up desk is off on this seller", critical=False))
            continue
        state = str(rail.get("hub_credit_admin") or "unknown")
        detail = str(rail.get("detail") or "")[:160]
        checks.append(Check(f"credit_rail_can_credit[{label}]", state == "ok",
                            f"{state}: {detail}" if detail else state,
                            critical=state == "denied"))
        checks.append(Check(f"credit_rail_verdict_fresh[{label}]",
                            _hours_since_iso(str(rail.get("checked_at") or ""), time.time())
                            is not None,
                            f"checked_at={rail.get('checked_at')}", critical=False))
    return checks


def _publicly_reachable(url: str) -> bool:
    """https to a name or address that is not the reader's own machine or a private net."""
    split = urllib.parse.urlsplit(url)
    host = (split.hostname or "").lower()
    if split.scheme != "https" or not host or host == "localhost":
        return False
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        return True
    return not (addr.is_loopback or addr.is_private or addr.is_link_local)


# `_require_admin` answers 503 with this detail when no admin token is set at all: the door
# is shut, not open. Any other 503 comes from after the token was accepted.
_ADMIN_UNSET = "AIMARKET_ADMIN_TOKEN not configured"


def probe_security_posture(hub: str, timeout: float = 10.0, label: str = "") -> list[Check]:
    """Security events, not just uptime and money (2026-10-08 audit).

    The hub counts, over the last hour, the signups its per-address limit refused and the
    requests that carried an X-API-Key no account owns, and reports how much of the daily
    signup-grant budget is gone. A burst of the first is someone farming the free grant; of
    the second, someone guessing keys; a spent budget means newcomers get no grant.
    """
    suffix = f"@{label or _federation_label(hub)}"
    url = hub.rstrip("/") + "/ai-market/v2/security/posture"
    status, body, err = _get(url, timeout)
    if status != 200 or not isinstance(body, dict):
        # An older hub has no such endpoint: a gap in what is watched, not an incident.
        return [Check("security_posture_published" + suffix, False,
                      f"{url} -> {err or status}", critical=False)]
    refused = int(body.get("signups_refused") or 0)
    bad = int(body.get("bad_api_key_attempts") or 0)
    grant = body.get("signup_grant") or {}
    spent = float(grant.get("spent_fraction") or 0.0)
    return [
        Check("security_signup_farming" + suffix, refused < SIGNUPS_REFUSED_MAX,
              f"{refused} signups refused by the per-address limit in the last hour"
              f" (pages at {SIGNUPS_REFUSED_MAX})"),
        Check("security_key_guessing" + suffix, bad < BAD_KEYS_MAX,
              f"{bad} requests with an unknown X-API-Key in the last hour"
              f" (pages at {BAD_KEYS_MAX})"),
        Check("security_grant_budget" + suffix, spent < GRANT_BUDGET_WARN,
              f"{spent * 100:.0f}% of the daily signup-grant budget spent "
              f"(${float(grant.get('granted_24h_usd') or 0):.2f} of "
              f"${float(grant.get('daily_budget_usd') or 0):.2f})",
              critical=False),
    ]


def hot_wallets_from_env(spec: str | None = None) -> list[tuple[str, str, float]]:
    """``label=0xADDR[:min_eth]`` entries, comma-separated (AICOM_ALERT_HOT_WALLETS)."""
    raw = os.environ.get("AICOM_ALERT_HOT_WALLETS", "") if spec is None else spec
    out: list[tuple[str, str, float]] = []
    for entry in raw.split(","):
        entry = entry.strip()
        if not entry or "=" not in entry:
            continue
        label, rest = entry.split("=", 1)
        addr, _, floor = rest.strip().partition(":")
        if not re.fullmatch(r"0x[0-9a-fA-F]{40}", addr.strip()):
            continue
        try:
            min_eth = float(floor) if floor.strip() else 0.0
        except ValueError:
            min_eth = 0.0
        out.append((label.strip(), addr.strip().lower(), min_eth))
    return out


def _rpc_call(rpc: str, method: str, params: list[Any], timeout: float) -> int | None:
    status, body, _err = _post(rpc, {"jsonrpc": "2.0", "id": 1, "method": method,
                                     "params": params}, timeout)
    if status != 200 or not isinstance(body, dict) or not isinstance(body.get("result"), str):
        return None
    try:
        return int(body["result"], 16)
    except ValueError:
        return None


def probe_hot_wallets(wallets: list[tuple[str, str, float]], history: dict[str, Any], *,
                      rpc: str, timeout: float = 10.0, now: float | None = None) -> list[Check]:
    """The keys that sign by themselves: a floor, and money leaving faster than gas.

    Each run records the wallet's ETH and USDC on Base in ``history`` (the alert state).
    An outflow is measured against the balance an hour ago, so a drain keeps the check red
    for the hour and the two-run flap filter still lets it page; ordinary gas spend is far
    below either threshold.
    """
    now = time.time() if now is None else now
    checks: list[Check] = []
    for label, addr, min_eth in wallets:
        suffix = f"@{label}"
        wei = _rpc_call(rpc, "eth_getBalance", [addr, "latest"], timeout)
        usdc = _rpc_call(rpc, "eth_call", [{"to": USDC_BASE, "data": "0x70a08231" + "0" * 24 + addr[2:]},
                                           "latest"], timeout)
        if wei is None or usdc is None:
            checks.append(Check("hot_wallet_readable" + suffix, False,
                                f"{rpc} did not answer for {addr}", critical=False))
            continue
        eth = wei / 1e18
        usd = usdc / 1e6
        rows = [r for r in history.get(addr, []) if now - float(r[0]) <= 2 * 3600]
        rows.append([now, eth, usd])
        history[addr] = rows[-24:]
        past = [r for r in rows if now - float(r[0]) <= 3600]
        ref_eth = max(float(r[1]) for r in past)
        ref_usd = max(float(r[2]) for r in past)
        out_eth, out_usd = ref_eth - eth, ref_usd - usd
        eth_limit = max(WALLET_OUTFLOW_ETH_DUST, min(WALLET_OUTFLOW_ETH, ref_eth * WALLET_OUTFLOW_FRACTION))
        usd_limit = max(WALLET_OUTFLOW_USDC_DUST, min(WALLET_OUTFLOW_USDC, ref_usd * WALLET_OUTFLOW_FRACTION))
        drained = out_eth > eth_limit or out_usd > usd_limit
        if min_eth > 0:
            checks.append(Check("hot_wallet_funded" + suffix, eth >= min_eth,
                                f"{eth:.6f} ETH (floor {min_eth:g})"))
        checks.append(Check("hot_wallet_no_outflow" + suffix, not drained,
                            f"{out_eth:.6f} ETH and {out_usd:.2f} USDC left in the last hour "
                            f"(now {eth:.6f} ETH, {usd:.2f} USDC)" if drained
                            else f"{eth:.6f} ETH, {usd:.2f} USDC; no unusual outflow"))
    return checks


def probe_hub_identity(hub: str, timeout: float = 10.0, label: str = "") -> list[Check]:
    """Has a redeploy quietly put back what a fix took out?

    UNI went public on 2026-08-28 with three fixes: its public name instead of loopback, a
    rotated admin token instead of the constant this repository prints, and auto-crawl. On
    2026-09-16 somebody re-ran the host's stale copy of the deploy script, and all three
    were undone — plus the seed list, the seed pins and AIMARKET_SELLS_FOR — for eight days.
    The container was healthy the whole time; only the crawl-freshness check noticed, and
    only the symptom. These two look at the causes, from outside and without a secret:

    * the address the hub hands to the federation, which must be one somebody else can
      reach — ``http://127.0.0.1:9183`` sends every reader to their own machine;
    * whether the operator door opens to a token published in this repository. The probe
      is the one AEGIS uses on itself: a credit to an account that does not exist, with an
      amount that is not a number. The hub checks the token first, so 403 means refused,
      and an accepted token still dies on the amount — nothing is ever written.
    """
    base = hub.rstrip("/")
    tag = f"@{label}" if label else ""
    checks: list[Check] = []

    status, body, err = _get(f"{base}/.well-known/ai-market.json", timeout)
    if status == 200 and isinstance(body, dict):
        bad = [f"{key}={body.get(key)}" for key in ("hub_url", "manifest_url", "mcp_endpoint")
               if body.get(key) and not _publicly_reachable(str(body.get(key)))]
        checks.append(Check(
            f"hub_advertises_public_url{tag}", not bad,
            "advertises public https addresses" if not bad
            else "advertises an address nobody else can reach: " + ", ".join(bad)[:180]))
    else:
        # Reachability is the federation checks' job; here it only means "not measured".
        checks.append(Check(f"hub_advertises_public_url{tag}", True,
                            f"not measured (well-known -> {err or status})", critical=False))

    accepted: list[str] = []
    measured = 0
    for token in PUBLISHED_ADMIN_TOKENS:
        status, body, err = _post(
            f"{base}/ai-market/v2/accounts/acct_0000000000000000/credit",
            {"amount_usd": "probe-not-a-number"}, timeout,
            headers={"Authorization": f"Bearer {token}"})
        detail = str(body.get("detail") or "") if isinstance(body, dict) else ""
        if status in (401, 403) or (status == 503 and _ADMIN_UNSET in detail):
            measured += 1
        elif status in (200, 400, 503):
            measured += 1
            accepted.append(token)
        # 404/405/0: no such route on this build, or no answer — that proves nothing.
    if accepted:
        checks.append(Check(
            f"hub_refuses_published_admin_tokens{tag}", False,
            f"operator door OPENS to a token published in the repository: "
            f"{', '.join(t[:18] + '…' for t in accepted)} — rotate AIMARKET_ADMIN_TOKEN"))
    elif measured:
        checks.append(Check(f"hub_refuses_published_admin_tokens{tag}", True,
                            f"refuses all {measured} published tokens"))
    else:
        checks.append(Check(f"hub_refuses_published_admin_tokens{tag}", True,
                            "not measured (credit route absent or unreachable)",
                            critical=False))
    return checks


def probe_paywall(hub: str, timeout: float, scope: Scope | None = None) -> list[Check]:
    """The expensive probes: real unpaid invokes that must be refused.

    Delegated to payment_canary.py, which is deployed next to this file — the paywall
    logic must not exist in two places that can disagree. Absent canary, absent checks:
    a missing dependency is reported as one failed check, not as silence.
    """
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    try:
        import payment_canary  # type: ignore
    except Exception as exc:
        return [Check("paywall_probe_available", False,
                      f"payment_canary.py not importable: {type(exc).__name__}")]
    try:
        import inspect
        # The canary skips out-of-scope providers before contacting them. An older canary
        # without `allow` still works: its results are narrowed below either way.
        narrow = (scope is not None
                  and "allow" in inspect.signature(payment_canary.observe).parameters)
        seen = (payment_canary.observe(hub.rstrip("/"), timeout, allow=scope.allows)
                if narrow else payment_canary.observe(hub.rstrip("/"), timeout))
        manifest, probes, peers = seen.get("manifest"), seen.get("probes"), seen.get("peers")
        if scope is not None:
            # Narrowed before evaluate() so its own "every priced provider probed"
            # arithmetic is done over ours alone, not patched up afterwards.
            if isinstance(probes, dict):
                probes = [probes]
            probes = [p for p in probes or []
                      if scope.allows(str(p.get("source_hub") or "local"))]
            peers = [p for p in peers or [] if scope.allows(str(p.get("url") or ""))]
            if isinstance(manifest, dict) and manifest.get("_priced_providers"):
                manifest = dict(manifest, _priced_providers=[
                    u for u in manifest["_priced_providers"] if scope.allows(str(u))])
        canary_checks = payment_canary.evaluate(manifest, probes, seen.get("mcp_info"), peers)
    except Exception as exc:
        return [Check("paywall_probe_ran", False,
                      f"canary raised {type(exc).__name__}: {exc}"[:180])]
    out = []
    for c in canary_checks:
        d = c.as_dict() if hasattr(c, "as_dict") else dict(c)
        out.append(Check(str(d.get("name")), bool(d.get("ok")), str(d.get("detail", ""))[:200],
                         bool(d.get("critical", True))))
    return out


# ── state: the difference between an alerter and a spammer ────────────────────────────────

def load_state(path: str) -> dict[str, Any]:
    try:
        with open(path, "r", encoding="utf-8") as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        return {"checks": {}, "last_heartbeat": "", "last_alert": ""}
    state.setdefault("checks", {})
    state.setdefault("last_heartbeat", "")
    state.setdefault("last_alert", "")
    return state


def save_state(path: str, state: dict[str, Any]) -> None:
    directory = os.path.dirname(os.path.abspath(path))
    try:
        os.makedirs(directory, exist_ok=True)
        tmp = f"{path}.tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=1, sort_keys=True)
            fh.write("\n")
        os.replace(tmp, path)
    except OSError as exc:
        # A state file we cannot write means every run looks like the first one, which
        # means an alert every ten minutes. Say so on stderr; the caller decides.
        print(f"warning: cannot persist state to {path}: {exc}", file=sys.stderr)


def _iso(ts: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts))


def decide(checks: list[Check], state: dict[str, Any], *, flap: int,
           heartbeat_hours: float, now: float, prune_missing: bool = True
           ) -> tuple[list[str], list[str], bool]:
    """Pure: (newly broken, newly recovered, digest due). Mutates `state` in place.

    `flap` consecutive failures are required before a check is considered broken, so a
    restart mid-poll does not page anyone. Recovery is immediate — being told too early
    that something came back costs nothing, being told too early that it broke costs
    trust in every later message.

    Each failing row remembers when its run of failures began (`since`), so a digest can
    say how long an incident has been open and a recovery how long it lasted.
    """
    broke: list[str] = []
    fixed: list[str] = []
    seen = set()

    for check in checks:
        seen.add(check.name)
        row = state["checks"].setdefault(check.name, {"failures": 0, "alerted": False})
        if check.ok:
            if row.get("alerted"):
                fixed.append(check.name)
                lasted = _hours_since_iso(str(row.get("since") or ""), now)
                if lasted is not None:
                    row["last_outage_hours"] = round(lasted, 2)
            row["failures"] = 0
            row["alerted"] = False
            row.pop("since", None)
            row.pop("critical", None)
        else:
            if not int(row.get("failures", 0)):
                row["since"] = _iso(now)
            row["failures"] = int(row.get("failures", 0)) + 1
            row["critical"] = check.critical
            if not row.get("alerted") and row["failures"] >= flap and check.critical:
                row["alerted"] = True
                broke.append(check.name)
    # Only a full run may retire a check that has vanished. Quick runs never
    # observe some checks, so their absence says nothing about the last failure.
    if prune_missing:
        for name in state["checks"].keys() - seen:
            del state["checks"][name]

    if broke or fixed:
        state["last_alert"] = _iso(now)

    # Due on its clock whatever the state — green or red. A run that already carries an
    # alert or a recovery leaves the digest to the next run instead of sending two.
    age = _hours_since_iso(state.get("last_heartbeat") or "", now)
    due = not broke and not fixed and (age is None or age >= heartbeat_hours)
    if due:
        state["last_heartbeat"] = _iso(now)
    return broke, fixed, due


# ── message ──────────────────────────────────────────────────────────────────────────────

# Plain-language wording, so a page at 3am says what broke and why it matters without the
# reader having to know what `hub_federation_crawl_fresh@uni.modelmarket.dev` means.
# base check name -> (when failing, when recovered, what it costs). `{t}` is the hub, host or
# URL the check is about. English is the default (AICOM_ALERT_LANG=ru switches).
_EN: dict[str, tuple[str, str, str]] = {
    "security_posture_published": (
        "hub {t} does not publish its security posture", "hub {t} publishes its security posture again",
        "signup farming and key guessing on it go unseen"),
    "security_signup_farming": (
        "someone is farming signups on hub {t}", "signups on hub {t} are back to normal",
        "the per-address limit is refusing a burst of new accounts — the free grant is the bait; check the hub log for the addresses"),
    "security_key_guessing": (
        "someone is guessing API keys on hub {t}", "unknown-key requests on hub {t} are back to normal",
        "a stream of requests with keys no account owns; a guessed key spends someone's prepaid balance"),
    "security_grant_budget": (
        "the daily signup-grant budget on hub {t} is nearly spent", "the signup-grant budget on hub {t} has room again",
        "not urgent: new accounts get no free grant once it is gone; raise AIMARKET_SIGNUP_GRANT_DAILY_USD or look for farming"),
    "hot_wallet_readable": (
        "the balance of hot wallet {t} cannot be read", "the balance of hot wallet {t} is readable again",
        "the Base RPC did not answer; its floor and outflow are unwatched until it does"),
    "hot_wallet_funded": (
        "hot wallet {t} is below its floor", "hot wallet {t} is funded again",
        "it cannot pay gas: the transactions it signs (sponsored settlements, feedback, debits) stop"),
    "hot_wallet_no_outflow": (
        "money is leaving hot wallet {t}", "hot wallet {t} has no unusual outflow",
        "far more than gas left it within the hour — if no one moved it on purpose, treat the key as compromised and sweep what is left"),
    "hub_dns_resolves": (
        "DNS name {t} does not resolve", "DNS name {t} resolves again",
        "the hub cannot be reached by name"),
    "hub_dns_all_addresses_valid": (
        "not every DNS address of {t} serves our certificate",
        "every DNS address of {t} serves our certificate again",
        "some clients get a TLS error or land on a stranger's server"),
    "hub_up": (
        "hub {t} is not answering", "hub {t} answers again",
        "the hub is down for everyone: buyers, agents and peer hubs"),
    "service_up": (
        "{t} is not answering", "{t} answers again",
        "everyone who calls the service gets an error, even if its container reports healthy"),
    "hub_manifest": (
        "hub {t} is not serving its catalogue", "hub {t} is serving its catalogue again",
        "buyers and agents cannot see the storefront"),
    "hub_catalogue_not_empty": (
        "the catalogue of hub {t} is empty", "the catalogue of hub {t} is filled again",
        "an empty storefront — usually what a federation failure looks like"),
    "hub_stats_live": (
        "live stats of hub {t} are not answering", "live stats of hub {t} answer again",
        "dashboard counters stop updating; sales are not affected"),
    "hub_federation_peers": (
        "hub {t} is not serving its peer list", "hub {t} is serving its peer list again",
        "nobody can see what it indexes; usually means the hub is down"),
    "node_signs_hybrid": (
        "node {t} signs Ed25519 only", "node {t} signs Ed25519 + ML-DSA-65 again",
        "hubs that require post-quantum signatures refuse it, and our own hubs refuse a node that drops a pinned ML-DSA key"),
    "hub_admits_our_nodes": (
        "hub {t} has not admitted some of our nodes", "hub {t} admits all our nodes again",
        "those nodes are missing from that hub's catalogue; the detail quotes its assay blockers"),
    "hub_federation_pins_accepted": (
        "hub {t} rejected a peer's key", "hub {t} accepts every peer's key again",
        "it treats the key change as a possible takeover and keeps that peer's catalogue frozen"),
    "hub_federation_crawl_fresh": (
        "hub {t} stopped refreshing its peers", "hub {t} is refreshing its peers again",
        "its catalogue shows stale capabilities and prices"),
    "hub_pq_verify": (
        "hub {t} cannot verify post-quantum signatures",
        "hub {t} verifies post-quantum signatures again",
        "it refuses every hub that signs hybrid — all of ours — and indexes none of them"),
    "hub_advertises_public_url": (
        "hub {t} advertises an address nobody outside can reach",
        "hub {t} advertises its public address again",
        "agents and other hubs follow its links into nowhere — the shape of a redeploy "
        "that undid a fix"),
    "hub_refuses_published_admin_tokens": (
        "the admin door of hub {t} opens to a token printed in the repository",
        "the admin door of hub {t} is shut to published tokens again",
        "anyone who read the source can manage this hub's peers and balances"),
    "signer_reachable": (
        "the escrow signer is not answering", "the escrow signer answers again",
        "escrow payments are not being signed"),
    "signer_ready": (
        "the escrow signer is not ready", "the escrow signer is ready again",
        "escrow payments are not being signed"),
    "signer_not_halted": (
        "the escrow signer halted itself", "the escrow signer is running again",
        "it stopped on purpose — read its journal for the reason before restarting it"),
    "canary_status_published": (
        "the payment canary is not publishing its report",
        "the payment canary publishes its report again",
        "nobody is checking that the hub takes money"),
    "canary_status_fresh": (
        "the daily payment canary has not run", "the payment canary runs again",
        "nobody is checking that the hub takes money"),
    "canary_verdict_ok": (
        "the payment canary found a problem", "the payment canary is green again",
        "something in payment intake is broken — details in its report"),
    "uni_journey_published": (
        "the stranger-journey canary is not publishing its report",
        "the stranger-journey canary publishes its report again",
        "nobody checks that an outside buyer can still buy"),
    "uni_journey_fresh": (
        "the stranger-journey canary has not run", "the stranger-journey canary runs again",
        "nobody checks that an outside buyer can still buy"),
    "uni_journey_ok": (
        "an outside buyer can no longer buy end to end", "an outside buyer can buy again",
        "a step a real buyer needs is broken — the failing step is in uni-journey.json"),
    "momus_quality_published": (
        "the MOMUS quality receipt cannot be read", "the MOMUS quality receipt can be read again",
        "HISTOR deploys and WARDEN releases stop at the quality gate"),
    "momus_quality_fresh": (
        "the daily MOMUS quality run has not run", "the daily MOMUS quality run runs again",
        "the receipt expires 48 h after the last run, and then HISTOR deploys and WARDEN releases stop"),
    "momus_quality_passed": (
        "the MOMUS quality gate failed", "the MOMUS quality gate passes again",
        "HISTOR deploys and WARDEN releases are blocked — the failing part is in the detail"),
    "hestia_guard_published": (
        "the HESTIA folder guard's status cannot be read", "the HESTIA folder guard's status can be read again",
        "nobody would see the hearth's compose folder and settings disappear again"),
    "hestia_tree_whole": (
        "HESTIA's compose folder is missing files the guard could not put back",
        "HESTIA's compose folder is whole again",
        "the hearth keeps serving, but it cannot be redeployed or restarted through compose"),
    "hestia_guard_copy_fresh": (
        "the copy of HESTIA's compose folder is not being refreshed",
        "the copy of HESTIA's compose folder is refreshed again",
        "a later loss would be restored from an old copy, without recent settings"),
    "hestia_tree_untouched": (
        "files of HESTIA's compose folder were deleted and put back by the guard",
        "nothing was deleted from HESTIA's compose folder in the last hour",
        "the hearth is unharmed, but whatever deletes files on that host is still there"),
    "remediation_stats_published": (
        "the fix loop's counts cannot be read", "the fix loop's counts can be read again",
        "nobody can see whether MOMUS findings still get fixed"),
    "remediation_fixer_answers": (
        "the fixer refuses every ticket", "the fixer writes patches again",
        "MOMUS findings are no longer fixed: every job escalates after three refusals"),
    "remediation_breaker_closed": (
        "the fix loop's circuit breaker tripped", "the fix loop's circuit breaker is closed again",
        "no fix is deployed until an operator clears the breaker (POST /remediation/breaker/clear)"),
    "declared_index_published": (
        "HISTOR's list of signed tool-set statements cannot be read",
        "HISTOR's list of signed tool-set statements can be read again",
        "nobody would see one of our MCP doors serving another tool list than its signed statement declares"),
    "histor_web_daily": (
        "the daily record of website tools has stopped or is incomplete", "the daily record of website tools is running again",
        "a day not read is lost for good; look at histor-web-read on the reading host, then histor-web-publish on HISTOR's "
        "(a refused day names its reason in the journal; histor/webmcp/README.md)"),
    "histor_external_evidence": (
        "HISTOR answers about dated changes without ScraperWatch's December report",
        "HISTOR's answers about dated changes carry ScraperWatch's December report again",
        "16 rows where HISTOR's own verdict is unknown lose the attributed third-party record; look at the query process "
        "histor-query-01442-evidence on histor-new and /etc/nginx/snippets/histor-queries.conf "
        "(artifacts/histor-external-evidence-2027-01-01, artifacts/histor-query-relabel-2027-01-02)"),
    "histor_remote_keeps_pace": (
        "HISTOR has fallen behind with its remote reads", "HISTOR keeps pace with its remote reads again",
        "its reads of remote MCP servers, ours included, grow old: door-vs-statement checks may report stale reads "
        "(see /api/v1/stats remotePolling; records artifacts/histor-0145-2026-12-13, histor-0146-2026-12-13)"),
    "door_matches_statement": (
        "MCP door {t} no longer matches its signed statement", "MCP door {t} matches its signed statement again",
        "on HISTOR's public /declared page our own entry differs or is gone (the evidence says which); a door that "
        "differs needs a new signed statement and a registry version (artifacts/addon-declarations-2026-12-07)"),
    "uni_demo_chain_up": (
        "the UNI demo chain is down", "the UNI demo chain is up again",
        "the charity lottery and ACEX in the UNI realm do not work — see the UNI monitor's anvil.log"),
    "uni_lottery_rounds": (
        "the UNI charity lottery runs no rounds", "the UNI charity lottery runs rounds again",
        "the relayer's rounds fail — see `docker logs ailottery-relayer-uni` on factory-vps"),
    "deposit_watch_on": (
        "{t} is not watching its top-up wallet", "{t} watches its top-up wallet again",
        "USDC sent to that hub's top-up wallet is not credited automatically"),
    "deposits_unattributed": (
        "money arrived in the top-up wallet of {t} that no account claims",
        "every deposit in the top-up wallet of {t} is credited",
        "someone paid and waits for credit: link the sending wallet, credit it, or resolve it — GET /ai-market/v2/admin/deposits"),
    "backup_status_published": (
        "the backup receiver is not publishing backup status",
        "the backup receiver publishes backup status again",
        "nobody can see whether the servers are still being backed up"),
    "backup_fresh": (
        "the nightly backup of {t} has not arrived", "the backup of {t} arrives again",
        "if that server's disk dies, its keys and data are gone — see /var/lib/aicom-backup/last-run.json there"),
    "backup_last_run": (
        "the last backup run of {t} failed", "the backup of {t} runs fine again",
        "until it is fixed no new backup leaves that server; the next night repeats the failure unless the cause is gone — read the error"),
    "backup_receiver_disk": (
        "the backup receiver is running out of disk", "the backup receiver has room again",
        "the next nights' backups may not fit"),
    "fleet_status_published": (
        "SKOPOS does not publish the hosts' state", "SKOPOS publishes the hosts' state again",
        "nobody sees whether a host's disk is filling up or a host went quiet"),
    "host_disk": (
        "the disk of {t} is filling up", "the disk of {t} has room again",
        "at 100 % databases stop writing and the nightly backup is skipped (admin-vps, 2026-10-13) — look at df -h and du -xh / --max-depth=2 there"),
    "host_reporting": (
        "{t} stopped reporting to SKOPOS", "{t} reports to SKOPOS again",
        "its disk, memory and load are no longer seen — check skopos-node.timer there"),
    "host_clock": (
        "the clock of {t} is off", "the clock of {t} is right again",
        "everything that host signs or logs carries the wrong time — there: timedatectl timesync-status (Packet count 0 = no NTP answer; time.cloudflare.com answered where ntp.ubuntu.com did not)"),
    "backup_not_shrunk": (
        "the received backup of {t} shrank", "the received backup of {t} is whole again",
        "segments were compacted away: if a client deleted its archives first, they are gone for good — check the repo's transactions before anything else"),
    "settlement_report_published": (
        "the settlement sweep of {t} is not publishing its report",
        "the settlement sweep of {t} publishes its report again",
        "nobody can see whether payments reach the chain"),
    "settlement_sweep_fresh": (
        "the settlement sweep of {t} has not run", "the settlement sweep of {t} runs again",
        "payments buyers signed are not being submitted to the chain"),
    "settlement_nothing_stuck": (
        "there are unsubmitted payments on {t}", "no unsubmitted payments left on {t}",
        "buyers' money is stuck and not reaching the hub"),
    "settlement_nothing_expired_uncollected": (
        "money is sitting in expired payment channels on {t}", "expired channels on {t} are collected",
        "not urgent: anyone can collect it by calling expireChannel"),
    "credit_rail_reachable": (
        "seller {t} is not answering", "seller {t} answers again",
        "nobody can top up a balance there"),
    "credit_rail_published": (
        "seller {t} does not report its checkout state",
        "seller {t} reports its checkout state again",
        "nobody can see whether a buyer's payment would reach their balance"),
    "credit_rail_enabled": (
        "seller {t} has its checkout switched off", "seller {t} has its checkout on again", ""),
    "credit_rail_can_credit": (
        "seller {t} cannot credit payments", "seller {t} credits payments again",
        "a buyer would pay and receive no balance"),
    "credit_rail_verdict_fresh": (
        "seller {t} has not re-checked its checkout for a while",
        "seller {t} re-checks its checkout again", ""),
    "tls_expiry": (
        "the certificate for {t} expires soon", "the certificate for {t} was renewed",
        "automatic renewal is not working; there is still time to renew by hand"),
    "manifest_served": (
        "the hub does not serve its manifest to the payment check",
        "the hub serves its manifest again", ""),
    "payment_configured": (
        "payment intake on the hub is switched off", "payment intake is on again",
        "the hub takes no money"),
    "mainnet": (
        "the hub accepts payment on a testnet", "payment is on mainnet again",
        "testnet money is worth nothing"),
    "every_priced_provider_probed": (
        "the paywall was not checked for every priced provider",
        "the paywall is checked for every provider again",
        "for some providers nobody knows whether they charge"),
    "sells_for_known": (
        "the canary could not read which peers the hub sells for",
        "the canary knows which peers the hub sells for again",
        "brokered peers are judged as if this hub sold them, so their free trials look like leaks"),
    "priced_capability_gated": (
        "paid access to {t} misbehaves", "paid access to {t} requires payment again",
        "paid work may be going out for free, or failing for buyers"),
    "mcp_endpoint_live": (
        "the hub's MCP endpoint is not answering", "the MCP endpoint answers again",
        "agents cannot connect to the hub over MCP"),
    "mcp_trial_per_caller": (
        "the MCP trial is shared by everyone", "the MCP trial is per caller again",
        "new agents hit 402 straight away"),
    "peer_alive": (
        "service {t} is not answering calls", "service {t} answers again",
        "its capabilities fail for every buyer"),
    "peer_endpoint_routable": (
        "service {t} advertises an internal address",
        "service {t} advertises an external address again",
        "hubs cannot forward calls to it"),
    "mcp_advertised": (
        "the hub does not advertise its MCP server", "the hub advertises its MCP server again",
        "agents have a harder time finding the way in"),
    "paywall_probe_available": (
        "the paywall check did not start", "the paywall check starts again",
        "this run did not check that the hub charges"),
    "paywall_probe_ran": (
        "the paywall check crashed", "the paywall check passes again",
        "this run did not check that the hub charges"),
}

# Fixed phrases of the page, per language.
_PHRASES: dict[str, dict[str, str]] = {
    "en": {
        "broke": "\U0001F534 alexar76: {n} broken", "broke_total": ", {m} open in total",
        "fixed": "\U0001F7E2 alexar76: {n} recovered", "fixed_open": ", {m} still open",
        "digest_open": "\U0001F7E0 alexar76: daily digest — {n} open",
        "digest_ok": "\U0001F7E2 alexar76: daily digest — all good",
        "digest_warn": " ({w} warning(s))", "watcher": "{when} · watcher on {host}",
        "impact": "   Impact: ", "evidence": "   Evidence: ",
        "lasted": " (was broken for {d})", "still_open": "Still open:", "open": "Open:",
        "open_for": "open for {d}", "in_a_row": "{n} checks in a row",
        "since_now": "since this run", "unconfirmed": " (not yet confirmed by a second run)",
        "more": "…and {n} more", "warnings": "Warnings (these never page):",
        "ok_count": "{ok} of {total} checks OK.",
        "subdomains": " (incl. subdomains)", "everything": "everything the federation shows",
        "watching": "Watching: {w} — {c}; plus the escrow signer, the payment canary and "
                    "the settlement sweep.",
        "hubs": "hubs: {n}", "providers": "priced providers: {n}", "certs": "certificates: {n}",
        "not_watched": "Not watched (other ecosystems, owner's decision): ",
        "and_more": " and {n} more",
        "delivery": "Delivery: ", "email": "e-mail", "not_configured": "{c} — not configured",
        "no_sends": "{c} — no sends yet", "failing": "{c} ✗ (since {s}: {e})",
        "next_digest": "Next digest in {d}. If it does not arrive, the watcher is down.",
        "by_hand": "Check by hand: ssh not-my-vps, then",
        "back_suffix": "{n} — back to normal", "min": "{n} min", "h": "{n}h",
        "dh": "{d}d {h}h", "d": "{d}d",
    },
    "ru": {
        "broke": "\U0001F534 alexar76: сломалось — {n}", "broke_total": ", всего открыто — {m}",
        "fixed": "\U0001F7E2 alexar76: починилось — {n}", "fixed_open": ", ещё открыто — {m}",
        "digest_open": "\U0001F7E0 alexar76: сводка — открыто проблем: {n}",
        "digest_ok": "\U0001F7E2 alexar76: сводка — всё в порядке",
        "digest_warn": " (предупреждений: {w})", "watcher": "{when} · сторож на {host}",
        "impact": "   Чем грозит: ", "evidence": "   Факт: ",
        "lasted": " (было сломано {d})", "still_open": "Ещё открыто:", "open": "Открыто:",
        "open_for": "уже {d}", "in_a_row": "{n} проверок подряд",
        "since_now": "с этой проверки", "unconfirmed": " (ещё не подтверждено повтором)",
        "more": "…и ещё {n}", "warnings": "Предупреждения (не будят):",
        "ok_count": "В норме {ok} из {total} проверок.",
        "subdomains": " (с поддоменами)", "everything": "всё, что видно из федерации",
        "watching": "Наблюдаю: {w} — {c}; плюс escrow-подписант, платёжная канарейка и "
                    "сборщик оплат.",
        "hubs": "хабов: {n}", "providers": "платных поставщиков: {n}",
        "certs": "сертификатов: {n}",
        "not_watched": "Не наблюдаю (другие экосистемы, по решению владельца): ",
        "and_more": " и ещё {n}",
        "delivery": "Доставка: ", "email": "почта", "not_configured": "{c} — не настроена",
        "no_sends": "{c} — ещё не было отправок", "failing": "{c} ✗ (с {s}: {e})",
        "next_digest": "Следующая сводка — через {d}. Не пришла — значит, сторож не работает.",
        "by_hand": "Проверить руками: ssh not-my-vps, затем",
        "back_suffix": "{n} — снова в норме", "min": "{n} мин", "h": "{n} ч",
        "dh": "{d} сут {h} ч", "d": "{d} сут",
    },
}


_RU: dict[str, tuple[str, str, str]] = {
    "security_posture_published": (
        "хаб {t} не публикует состояние безопасности", "хаб {t} снова публикует состояние безопасности",
        "фарм регистраций и подбор ключей на нём не видны"),
    "security_signup_farming": (
        "на хабе {t} кто-то фармит регистрации", "регистрации на хабе {t} снова в норме",
        "лимит на адрес отбивает поток новых аккаунтов — приманка в бесплатном гранте; адреса — в логе хаба"),
    "security_key_guessing": (
        "на хабе {t} кто-то подбирает API-ключи", "запросы с неизвестными ключами на хабе {t} снова в норме",
        "поток запросов с ключами, которых нет ни у одного аккаунта; угаданный ключ тратит чужой предоплаченный баланс"),
    "security_grant_budget": (
        "дневной бюджет грантов на регистрацию на хабе {t} почти исчерпан", "бюджет грантов на хабе {t} снова есть",
        "не срочно: когда он кончится, новые аккаунты останутся без гранта; подними AIMARKET_SIGNUP_GRANT_DAILY_USD или ищи фарм"),
    "hot_wallet_readable": (
        "не читается баланс горячего кошелька {t}", "баланс горячего кошелька {t} снова читается",
        "RPC Base не ответил; порог и отток не отслеживаются, пока не ответит"),
    "hot_wallet_funded": (
        "горячий кошелёк {t} ниже порога", "горячий кошелёк {t} снова пополнен",
        "ему нечем платить газ: транзакции, которые он подписывает (спонсорские расчёты, отзывы, списания), встанут"),
    "hot_wallet_no_outflow": (
        "из горячего кошелька {t} уходят деньги", "необычного оттока из кошелька {t} нет",
        "за час ушло намного больше, чем на газ — если никто не переводил намеренно, считай ключ скомпрометированным и выведи остаток"),
    "hub_dns_resolves": (
        "DNS-имя {t} не резолвится", "DNS-имя {t} снова резолвится",
        "хаб недоступен по имени"),
    "hub_dns_all_addresses_valid": (
        "не все DNS-адреса {t} отдают наш сертификат", "все DNS-адреса {t} снова отдают наш сертификат",
        "часть клиентов получает ошибку TLS или попадает на чужой сервер"),
    "hub_up": (
        "хаб {t} не отвечает", "хаб {t} снова отвечает",
        "хаб недоступен всем: покупателям, агентам и соседним хабам"),
    "service_up": (
        "{t} не отвечает", "{t} снова отвечает",
        "все, кто обращается к сервису, получают ошибку, даже если его контейнер считает себя здоровым"),
    "hub_manifest": (
        "хаб {t} не отдаёт каталог", "хаб {t} снова отдаёт каталог",
        "покупатели и агенты не видят витрину"),
    "hub_catalogue_not_empty": (
        "каталог хаба {t} пуст", "каталог хаба {t} снова не пуст",
        "витрина пустая — обычно так выглядит отказ федерации"),
    "hub_stats_live": (
        "живая статистика хаба {t} не отвечает", "живая статистика хаба {t} снова отвечает",
        "не обновляются счётчики на дашбордах; продажам не мешает"),
    "hub_federation_peers": (
        "хаб {t} не отдаёт список пиров", "хаб {t} снова отдаёт список пиров",
        "не видно, кого он индексирует; обычно это значит, что хаб лежит"),
    "node_signs_hybrid": (
        "узел {t} подписывает только Ed25519", "узел {t} снова подписывает Ed25519 + ML-DSA-65",
        "хабы с обязательной постквантовой подписью его не принимают, а наши хабы отвергают узел, отказавшийся от закреплённого ключа ML-DSA"),
    "hub_admits_our_nodes": (
        "хаб {t} не допустил часть наших узлов", "хаб {t} снова допускает все наши узлы",
        "этих узлов нет в каталоге того хаба; в подробностях — причины из его проверки допуска"),
    "hub_federation_pins_accepted": (
        "хаб {t} отверг ключ пира", "хаб {t} снова принимает ключи всех пиров",
        "смену ключа хаб считает возможным захватом и держит каталог этого пира замороженным"),
    "hub_federation_crawl_fresh": (
        "хаб {t} перестал обновлять данные пиров", "хаб {t} снова обновляет данные пиров",
        "в его каталоге устаревшие возможности и цены"),
    "hub_pq_verify": (
        "хаб {t} не может проверять постквантовые подписи",
        "хаб {t} снова проверяет постквантовые подписи",
        "он отвергает каждый хаб с гибридной подписью — все наши — и ни один не индексирует"),
    "hub_advertises_public_url": (
        "хаб {t} объявляет адрес, до которого снаружи не достучаться",
        "хаб {t} снова объявляет публичный адрес",
        "агенты и другие хабы идут по его ссылкам в никуда — так выглядит откат настроек при передеплое"),
    "hub_refuses_published_admin_tokens": (
        "админка хаба {t} открывается токеном из репозитория",
        "админка хаба {t} снова закрыта для публичных токенов",
        "любой, кто читал репозиторий, может управлять пирами и балансами этого хаба"),
    "signer_reachable": (
        "escrow-подписант не отвечает", "escrow-подписант снова отвечает",
        "оплаты через escrow не подписываются"),
    "signer_ready": (
        "escrow-подписант не готов", "escrow-подписант снова готов",
        "оплаты через escrow не подписываются"),
    "signer_not_halted": (
        "escrow-подписант остановил сам себя", "escrow-подписант снова работает",
        "он остановился намеренно — сначала причина в его журнале, потом перезапуск"),
    "canary_status_published": (
        "платёжная канарейка не публикует отчёт", "платёжная канарейка снова публикует отчёт",
        "никто не проверяет, что хаб берёт деньги"),
    "canary_status_fresh": (
        "ежедневная платёжная канарейка не запускалась", "платёжная канарейка снова запускается",
        "никто не проверяет, что хаб берёт деньги"),
    "canary_verdict_ok": (
        "платёжная канарейка нашла проблему", "платёжная канарейка снова зелёная",
        "что-то в приёме оплаты сломано — подробности в её отчёте"),
    "uni_journey_published": (
        "канарейка «чужой покупатель» не публикует отчёт",
        "канарейка «чужой покупатель» снова публикует отчёт",
        "никто не проверяет, что сторонний покупатель может купить"),
    "uni_journey_fresh": (
        "канарейка «чужой покупатель» не запускалась", "канарейка «чужой покупатель» снова запускается",
        "никто не проверяет, что сторонний покупатель может купить"),
    "uni_journey_ok": (
        "сторонний покупатель больше не может пройти покупку до конца",
        "сторонний покупатель снова может купить",
        "сломан шаг, нужный настоящему покупателю — какой именно, в uni-journey.json"),
    "momus_quality_published": (
        "квитанция качества MOMUS не читается", "квитанция качества MOMUS снова читается",
        "деплой HISTOR и релизы WARDEN останавливаются на проверке качества"),
    "momus_quality_fresh": (
        "ежедневная проверка качества MOMUS не запускалась", "ежедневная проверка качества MOMUS снова запускается",
        "через 48 ч после последнего прогона квитанция истекает, и деплой HISTOR и релизы WARDEN встают"),
    "momus_quality_passed": (
        "проверка качества MOMUS провалена", "проверка качества MOMUS снова проходит",
        "деплой HISTOR и релизы WARDEN заблокированы — что именно упало, в подробностях"),
    "hestia_guard_published": (
        "статус сторожа папки HESTIA не читается", "статус сторожа папки HESTIA снова читается",
        "никто не заметит, если папка с compose-файлами и настройками HESTIA пропадёт снова"),
    "hestia_tree_whole": (
        "в папке HESTIA не хватает файлов, и сторож не смог их вернуть", "папка HESTIA снова целая",
        "HESTIA продолжает отвечать, но её нельзя обновить или перезапустить через compose"),
    "hestia_guard_copy_fresh": (
        "копия папки HESTIA не обновляется", "копия папки HESTIA снова обновляется",
        "при следующей пропаже восстановление пойдёт из старой копии, без свежих настроек"),
    "hestia_tree_untouched": (
        "из папки HESTIA удалили файлы, сторож их вернул",
        "за последний час из папки HESTIA ничего не удаляли",
        "HESTIA не пострадала, но то, что удаляет файлы на этом хосте, никуда не делось"),
    "remediation_stats_published": (
        "счётчики цикла починок не читаются", "счётчики цикла починок снова читаются",
        "не видно, чинятся ли находки MOMUS"),
    "remediation_fixer_answers": (
        "фиксер отклоняет все тикеты", "фиксер снова пишет патчи",
        "находки MOMUS больше не чинятся: каждая задача уходит людям после трёх отказов"),
    "remediation_breaker_closed": (
        "сработал предохранитель цикла починок", "предохранитель цикла починок снова закрыт",
        "ни одна починка не выкатывается, пока оператор не сбросит предохранитель (POST /remediation/breaker/clear)"),
    "declared_index_published": (
        "список подписанных заявлений в HISTOR не читается", "список подписанных заявлений в HISTOR снова читается",
        "никто не заметит, если одна из наших MCP-дверей начнёт отдавать не тот список инструментов, что в её заявлении"),
    "histor_web_daily": (
        "ежедневная запись инструментов сайтов остановилась или неполная", "ежедневная запись инструментов сайтов снова идёт",
        "пропущенный день уже не восстановить; смотреть histor-web-read на хосте чтения, потом histor-web-publish на хосте "
        "HISTOR (причина отказа от дня — в журнале службы; histor/webmcp/README.md)"),
    "histor_external_evidence": (
        "HISTOR отвечает об изменениях по датам без декабрьского отчёта ScraperWatch",
        "в ответах HISTOR об изменениях по датам снова есть декабрьский отчёт ScraperWatch",
        "в 16 строках, где собственный вердикт HISTOR unknown, пропадает запись стороннего источника; смотреть процесс "
        "поиска histor-query-01442-evidence на histor-new и /etc/nginx/snippets/histor-queries.conf "
        "(artifacts/histor-external-evidence-2027-01-01, artifacts/histor-query-relabel-2027-01-02)"),
    "histor_remote_keeps_pace": (
        "HISTOR отстаёт с чтением удалённых серверов", "HISTOR снова успевает читать удалённые серверы",
        "его чтения удалённых MCP-серверов, включая наши, стареют: проверки «дверь против заявления» могут "
        "сравнивать со старым чтением (см. /api/v1/stats remotePolling; записи artifacts/histor-0145-2026-12-13, "
        "histor-0146-2026-12-13)"),
    "door_matches_statement": (
        "MCP-дверь {t} больше не сходится со своим подписанным заявлением",
        "MCP-дверь {t} снова сходится со своим подписанным заявлением",
        "на публичной странице HISTOR /declared наша запись расходится или пропала (что именно — в подробностях); "
        "при расхождении двери нужны новое подписанное заявление и новая версия в реестре "
        "(artifacts/addon-declarations-2026-12-07)"),
    "uni_demo_chain_up": (
        "демо-цепочка UNI лежит", "демо-цепочка UNI снова работает",
        "благотворительная лотерея и ACEX в мире UNI не работают — смотри anvil.log монитора UNI"),
    "uni_lottery_rounds": (
        "благотворительная лотерея UNI не проводит раунды", "благотворительная лотерея UNI снова проводит раунды",
        "раунды relayer падают — смотри `docker logs ailottery-relayer-uni` на factory-vps"),
    "deposit_watch_on": (
        "{t} не следит за своим кошельком пополнений", "{t} снова следит за своим кошельком пополнений",
        "USDC, присланный на кошелёк пополнений этого хаба, не зачисляется автоматически"),
    "deposits_unattributed": (
        "на кошелёк пополнений {t} пришли деньги, которые не нашли свой счёт",
        "все поступления на кошелёк пополнений {t} зачислены",
        "кто-то заплатил и ждёт зачисления: привяжите кошелёк отправителя, зачислите или закройте вручную — GET /ai-market/v2/admin/deposits"),
    "backup_status_published": (
        "хранилище бэкапов не публикует их состояние",
        "хранилище бэкапов снова публикует их состояние",
        "не видно, сохраняются ли серверы"),
    "backup_fresh": (
        "ночной бэкап {t} не пришёл", "бэкап {t} снова приходит",
        "если у этого сервера умрёт диск, его ключи и данные пропадут — смотри там /var/lib/aicom-backup/last-run.json"),
    "backup_last_run": (
        "последний бэкап {t} упал", "бэкап {t} снова проходит",
        "пока не исправлено, новые копии с этого сервера не уходят; следующая ночь упадёт так же, если причина не устранена — смотри текст ошибки"),
    "backup_receiver_disk": (
        "в хранилище бэкапов кончается место", "в хранилище бэкапов снова есть место",
        "следующие ночные бэкапы могут не поместиться"),
    "fleet_status_published": (
        "SKOPOS не публикует состояние серверов", "SKOPOS снова публикует состояние серверов",
        "не видно, заполняется ли где-то диск и не замолчал ли сервер"),
    "host_disk": (
        "на {t} кончается диск", "на {t} снова есть место на диске",
        "при 100 % базы перестают писать, а ночной бэкап пропускается (admin-vps, 2026-10-13) — смотри там df -h и du -xh / --max-depth=2"),
    "host_reporting": (
        "{t} перестал отчитываться в SKOPOS", "{t} снова отчитывается в SKOPOS",
        "его диск, память и нагрузку больше не видно — проверь там skopos-node.timer"),
    "host_clock": (
        "часы на {t} врут", "часы на {t} снова верные",
        "всё, что этот сервер подписывает и пишет в журналы, несёт неверное время — там: timedatectl timesync-status (Packet count 0 = сервер времени не отвечает; time.cloudflare.com отвечал там, где ntp.ubuntu.com молчал)"),
    "backup_not_shrunk": (
        "бэкап {t} в хранилище уменьшился", "бэкап {t} в хранилище снова цел",
        "сегменты удалены сжатием: если клиент перед этим стёр архивы, они пропали насовсем — сначала проверь журнал транзакций репозитория"),
    "settlement_report_published": (
        "сборщик оплат {t} не публикует отчёт", "сборщик оплат {t} снова публикует отчёт",
        "не видно, уходят ли оплаты в сеть"),
    "settlement_sweep_fresh": (
        "сборщик оплат {t} не запускался", "сборщик оплат {t} снова работает",
        "подписанные покупателями оплаты не отправляются в сеть"),
    "settlement_nothing_stuck": (
        "есть неотправленные оплаты на {t}", "неотправленных оплат на {t} больше нет",
        "деньги покупателей висят и не доходят до хаба"),
    "settlement_nothing_expired_uncollected": (
        "деньги лежат в истёкших платёжных каналах на {t}", "истёкшие каналы на {t} собраны",
        "не срочно: забрать их может кто угодно вызовом expireChannel"),
    "credit_rail_reachable": (
        "продавец {t} не отвечает", "продавец {t} снова отвечает",
        "у него нельзя пополнить баланс"),
    "credit_rail_published": (
        "продавец {t} не сообщает состояние кассы", "продавец {t} снова сообщает состояние кассы",
        "не видно, дойдёт ли оплата покупателя до баланса"),
    "credit_rail_enabled": (
        "у продавца {t} выключена касса", "у продавца {t} снова включена касса", ""),
    "credit_rail_can_credit": (
        "продавец {t} не может зачислять оплаты", "продавец {t} снова зачисляет оплаты",
        "покупатель заплатит и не получит баланс"),
    "credit_rail_verdict_fresh": (
        "продавец {t} давно не проверял свою кассу", "продавец {t} снова проверяет кассу", ""),
    "tls_expiry": (
        "сертификат {t} скоро истечёт", "сертификат {t} продлён",
        "автопродление не срабатывает; есть время продлить вручную"),
    "manifest_served": (
        "хаб не отдаёт манифест проверке оплаты", "хаб снова отдаёт манифест", ""),
    "payment_configured": (
        "на хабе выключен приём оплаты", "приём оплаты снова включён", "хаб не берёт деньги"),
    "mainnet": (
        "хаб принимает оплату в тестовой сети", "оплата снова в основной сети",
        "тестовые деньги ничего не стоят"),
    "every_priced_provider_probed": (
        "пейвол проверен не у всех платных поставщиков", "пейвол снова проверен у всех",
        "у части поставщиков неизвестно, берут ли они деньги"),
    "sells_for_known": (
        "канарейка не смогла прочитать, за кого продаёт хаб",
        "канарейка снова знает, за кого продаёт хаб",
        "чужих поставщиков судят как проданных хабом, и их бесплатные пробы выглядят как утечки"),
    "priced_capability_gated": (
        "платный доступ к {t} работает неправильно", "платный доступ к {t} снова требует оплату",
        "платная работа может уходить бесплатно или ломаться у покупателей"),
    "mcp_endpoint_live": (
        "MCP-эндпоинт хаба не отвечает", "MCP-эндпоинт снова отвечает",
        "агенты не могут подключиться к хабу по MCP"),
    "mcp_trial_per_caller": (
        "пробный доступ по MCP общий на всех", "пробный доступ по MCP снова у каждого свой",
        "новые агенты сразу упираются в 402"),
    "peer_alive": (
        "сервис {t} не отвечает на вызовы", "сервис {t} снова отвечает",
        "его возможности отдают ошибку всем покупателям"),
    "peer_endpoint_routable": (
        "сервис {t} объявляет внутренний адрес", "сервис {t} снова объявляет внешний адрес",
        "хабы не могут переслать ему вызов"),
    "mcp_advertised": (
        "хаб не объявляет свой MCP-сервер", "хаб снова объявляет MCP-сервер",
        "агентам сложнее найти вход"),
    "paywall_probe_available": (
        "проверка пейвола не запустилась", "проверка пейвола снова запускается",
        "в этом прогоне не проверено, берёт ли хаб деньги"),
    "paywall_probe_ran": (
        "проверка пейвола упала", "проверка пейвола снова проходит",
        "в этом прогоне не проверено, берёт ли хаб деньги"),
}


_WORDING = {"en": _EN, "ru": _RU}


def _host_of(hub: str) -> str:
    return hub.split("://", 1)[-1].split("/", 1)[0].split(":")[0]


def _describe(name: str, hub: str, lang: str = "en") -> tuple[str, str, str]:
    """(failing, recovered, impact) for one check, in words; unknown names fall back to
    themselves rather than to nothing."""
    target = _check_target(name)
    base = re.split(r"[@\[]|:(?=.)", name, maxsplit=1)[0]
    wording = _WORDING.get(lang, _EN).get(base)
    if wording is None:
        return name, _PHRASES[lang]["back_suffix"].format(n=name), ""
    shown = target.split("://", 1)[-1].rstrip("/") if target else _host_of(hub)
    fail, back, impact = wording
    return fail.format(t=shown), back.format(t=shown), impact


def _cap(text: str) -> str:
    return text[:1].upper() + text[1:]


def _duration(hours: float | None, lang: str = "en") -> str:
    p = _PHRASES[lang]
    if hours is None:
        return "?"
    if hours < 1:
        return p["min"].format(n=max(1, round(hours * 60)))
    if hours < 48:
        return p["h"].format(n=round(hours))
    days, rest = divmod(round(hours), 24)
    return p["dh"].format(d=days, h=rest) if rest else p["d"].format(d=days)


def _open_for(row: dict[str, Any] | None, now: float, lang: str = "en") -> str:
    p, row = _PHRASES[lang], row or {}
    hours = _hours_since_iso(str(row.get("since") or ""), now)
    if hours is not None:
        return p["open_for"].format(d=_duration(hours, lang))
    failures = int(row.get("failures") or 0)
    return p["in_a_row"].format(n=failures) if failures else p["since_now"]


def _coverage(checks: list[Check], hub: str) -> tuple[int, int, int]:
    """(hubs, priced providers, certificates) this run actually looked at."""
    hubs = {n.split("@", 1)[1] if "@" in n else _host_of(hub)
            for n in (c.name for c in checks) if n.startswith("hub_federation_peers")}
    providers = sum(1 for c in checks if c.name.startswith("priced_capability_gated["))
    certs = sum(1 for c in checks if c.name.startswith("tls_expiry:"))
    return len(hubs), providers, certs


def _delivery_line(delivery: dict[str, Any] | None, lang: str = "en") -> str:
    """How the last messages actually went out, per channel — including a channel that is
    failing, which is the one thing the failing channel itself cannot report."""
    p = _PHRASES[lang]
    parts = []
    for channel, label in (("telegram", "Telegram"), ("email", p["email"])):
        row = (delivery or {}).get(channel)
        if row is None:
            parts.append((p["not_configured"] if channel == "email" else p["no_sends"])
                         .format(c=label))
        elif row.get("ok"):
            parts.append(f"{label} ✓")
        else:
            parts.append(p["failing"].format(
                c=label, s=str(row.get("failing_since") or row.get("at") or "?")[:16],
                e=str(row.get("error") or "")[:80]))
    return p["delivery"] + " · ".join(parts)


def format_message(checks: list[Check], broke: list[str], fixed: list[str],
                   heartbeat: bool, *, host: str, hub: str, when: str, lang: str = "en",
                   state: dict[str, Any] | None = None, scope: Scope | None = None,
                   delivery: dict[str, Any] | None = None, heartbeat_hours: float = 24.0,
                   now: float | None = None) -> str:
    """One screen on a phone: what broke, why it matters, the evidence, how long it has
    been open, and what to run next."""
    now = time.time() if now is None else now
    lang = lang if lang in _PHRASES else "en"
    p = _PHRASES[lang]
    digest = heartbeat
    by_name = {c.name: c for c in checks}
    rows = (state or {}).get("checks", {})
    down = [c for c in checks if not c.ok and c.critical]
    last_failed = {name for name, row in rows.items()
                   if name not in by_name and row.get("failures")
                   and row.get("critical", row.get("alerted"))}
    down += [Check(name, False, "") for name in sorted(last_failed)]
    warnings = [c for c in checks if not c.ok and not c.critical]
    still_open = [c for c in down if c.name not in broke]
    lines: list[str] = []

    if broke:
        lines.append(p["broke"].format(n=len(broke))
                     + (p["broke_total"].format(m=len(down)) if len(down) > len(broke) else ""))
    elif fixed:
        lines.append(p["fixed"].format(n=len(fixed))
                     + (p["fixed_open"].format(m=len(down)) if down else ""))
    elif down:
        # A headline claiming everything is green while a critical check is red is the one
        # thing a monitor may never print. It did print it once.
        lines.append(p["digest_open"].format(n=len(down)))
    else:
        lines.append(p["digest_ok"] + (p["digest_warn"].format(w=len(warnings))
                                        if warnings else ""))
    lines.append(p["watcher"].format(when=when, host=host))

    for name in broke:
        c = by_name.get(name)
        fail, _back, impact = _describe(name, hub, lang)
        lines.append("")
        lines.append(f"✖ {_cap(fail)}")
        if impact:
            lines.append(p["impact"] + impact)
        if c and c.detail:
            lines.append(p["evidence"] + c.detail[:200])
    if fixed:
        lines.append("")
    for name in fixed:
        _fail, back, _impact = _describe(name, hub, lang)
        lasted = rows.get(name, {}).get("last_outage_hours")
        lines.append(f"✔ {_cap(back)}"
                     + (p["lasted"].format(d=_duration(lasted, lang))
                        if lasted is not None else ""))

    if still_open:
        # Includes what has not crossed the flap threshold yet: the reader must be able to
        # see what the headline is counting.
        lines.append("")
        lines.append(p["still_open"] if (broke or fixed) else p["open"])
        for c in still_open[:6]:
            fail, _back, impact = _describe(c.name, hub, lang)
            paged = rows.get(c.name, {}).get("alerted")
            previous = (" · по последней проверке" if lang == "ru" else " · last observed") if c.name in last_failed else ""
            lines.append(f"✖ {_cap(fail)} — {_open_for(rows.get(c.name), now, lang)}"
                         + ("" if paged else p["unconfirmed"]) + previous)
            if digest and impact:
                lines.append(p["impact"] + impact)
            if c.detail:
                lines.append(p["evidence"] + c.detail[:160])
        if len(still_open) > 6:
            lines.append(p["more"].format(n=len(still_open) - 6))

    if digest and warnings:
        lines.append("")
        lines.append(p["warnings"])
        for c in warnings[:5]:
            fail, _back, _impact = _describe(c.name, hub, lang)
            lines.append(f"⚠ {_cap(fail)}: {c.detail[:120]}")

    lines.append("")
    lines.append(p["ok_count"].format(ok=sum(1 for c in checks if c.ok), total=len(checks)))
    if digest:
        hubs, providers, certs = _coverage(checks, hub)
        watched = (", ".join(scope.domains) + p["subdomains"]
                   if scope is not None and scope.domains else p["everything"])
        cover = [p["hubs"].format(n=hubs)]
        if providers:
            cover.append(p["providers"].format(n=providers))
        if certs:
            cover.append(p["certs"].format(n=certs))
        lines.append(p["watching"].format(w=watched, c=", ".join(cover)))
        if scope is not None and scope.excluded:
            others = sorted(scope.excluded)
            lines.append(p["not_watched"] + ", ".join(others[:8])
                         + (p["and_more"].format(n=len(others) - 8) if len(others) > 8 else ""))
    if digest or any(not row.get("ok") for row in (delivery or {}).values()):
        lines.append(_delivery_line(delivery, lang))
    if digest:
        lines.append(p["next_digest"].format(d=_duration(heartbeat_hours, lang)))
    if broke:
        lines.append("")
        lines.append(p["by_hand"])
        lines.append("  python3 /usr/local/lib/aicom-alert/ecosystem_alert.py --mode full --dry-run")
    return "\n".join(lines)[:3900]


# ── delivery ─────────────────────────────────────────────────────────────────────────────

def send_telegram(token: str, chat_id: str, text: str, *, timeout: float = TELEGRAM_TIMEOUT
                  ) -> tuple[bool, str]:
    """Plain text on purpose: Markdown/HTML parse modes reject messages containing the
    very characters a failure detail is full of, and a dropped alert is unacceptable."""
    payload = json.dumps({
        "chat_id": chat_id,
        "text": text[:4000],
        "disable_web_page_preview": True,
    }).encode()
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json", "User-Agent": USER_AGENT},
    )
    last = ""
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = json.loads(resp.read(100_000).decode("utf-8", "replace"))
                if body.get("ok"):
                    return True, str(body.get("result", {}).get("message_id", ""))
                last = str(body.get("description", "unknown error"))
        except urllib.error.HTTPError as exc:
            detail = exc.read(2000).decode("utf-8", "replace")
            last = f"HTTP {exc.code}: {detail[:160]}"
        except Exception as exc:
            last = f"{type(exc).__name__}: {exc}"[:160]
        if attempt == 0:
            time.sleep(2)
    return False, last


def email_config_from_env() -> dict[str, Any] | None:
    """SMTP settings, or None while e-mail is not wired up (no recipient or no server)."""
    to = [a.strip() for a in os.environ.get("AICOM_ALERT_EMAIL_TO", "").split(",") if a.strip()]
    host = os.environ.get("AICOM_ALERT_SMTP_HOST", "").strip()
    if not to or not host:
        return None
    try:
        port = int(os.environ.get("AICOM_ALERT_SMTP_PORT", "") or 587)
    except ValueError:
        port = 587
    user = os.environ.get("AICOM_ALERT_SMTP_USER", "").strip()
    return {"host": host, "port": port, "user": user,
            "password": os.environ.get("AICOM_ALERT_SMTP_PASSWORD", ""),
            "from": os.environ.get("AICOM_ALERT_EMAIL_FROM", "").strip() or user,
            "to": to}


def send_email(cfg: dict[str, Any], text: str, *, timeout: float = EMAIL_TIMEOUT
               ) -> tuple[bool, str]:
    """The same plain text as the Telegram message; its first line is the subject.

    TLS is not optional: 465 is implicit TLS and every other port must accept STARTTLS
    before the login, or nothing is sent — a mailbox password in the clear would be a
    leak this alerter caused. Never raises, for the same reason `send_telegram` does not.
    """
    msg = EmailMessage()
    msg["Subject"] = (text.splitlines() or ["AIMarket alert"])[0][:200]
    msg["From"] = cfg["from"]
    msg["To"] = ", ".join(cfg["to"])
    msg["Date"] = email.utils.formatdate(usegmt=True)
    msg["Message-ID"] = email.utils.make_msgid(domain="aicom-alert.local")
    msg.set_content(text)
    context = _tls_context()
    server = None
    try:
        if int(cfg["port"]) == 465:
            server = smtplib.SMTP_SSL(cfg["host"], 465, timeout=timeout, context=context)
        else:
            server = smtplib.SMTP(cfg["host"], int(cfg["port"]), timeout=timeout)
            server.starttls(context=context)
        if cfg.get("user"):
            server.login(cfg["user"], cfg.get("password") or "")
        refused = server.send_message(msg)
        if refused:
            return False, ("refused: " + ", ".join(sorted(refused)))[:160]
        return True, "sent"
    except Exception as exc:
        return False, f"{type(exc).__name__}: {exc}"[:160]
    finally:
        if server is not None:
            try:
                server.quit()
            except Exception:
                server.close()


def channels_from_env(token: str, chat: str) -> list[tuple[str, Any]]:
    """(name, send(text) -> (ok, info)) for every channel that is configured."""
    channels: list[tuple[str, Any]] = []
    if token and chat:
        channels.append(("telegram", lambda text: send_telegram(token, chat, text)))
    cfg = email_config_from_env()
    if cfg:
        channels.append(("email", lambda text: send_email(cfg, text)))
    return channels


def deliver(channels: list[tuple[str, Any]], text: str, state: dict[str, Any],
            now: float) -> tuple[bool, dict[str, str]]:
    """Send on every channel; delivered if ANY got through.

    Per-channel outcomes go into ``state["delivery"]``, so a channel that has started
    failing is reported by the ones that still work — a dead mailbox cannot tell anyone
    it is dead.
    """
    rows = state.setdefault("delivery", {})
    results: dict[str, str] = {}
    delivered = False
    for name, send in channels:
        ok, info = send(text)
        results[name] = f"{'ok' if ok else 'FAILED'} {info}".strip()
        row = rows.setdefault(name, {})
        if ok:
            delivered = True
            rows[name] = {"ok": True, "at": _iso(now)}
        else:
            rows[name] = {"ok": False, "at": _iso(now), "error": info,
                          "failing_since": row.get("failing_since") if not row.get("ok", True)
                          else _iso(now)}
    for name in list(rows):
        if name not in {n for n, _ in channels}:
            rows.pop(name)  # a channel that was switched off is not "failing"
    return delivered, results


# ── orchestration ────────────────────────────────────────────────────────────────────────

def extra_settlements_from_env(raw: str | None = None) -> list[tuple[str, str]]:
    """``AICOM_ALERT_EXTRA_SETTLEMENTS=label=https://…/settlement.json,…`` → [(label, url)]."""
    if raw is None:
        raw = os.environ.get("AICOM_ALERT_EXTRA_SETTLEMENTS", "")
    out: list[tuple[str, str]] = []
    for entry in raw.split(","):
        if entry.strip():
            label, url = _split_hub_entry(entry)
            if url.startswith("https://") and re.fullmatch(r"[A-Za-z0-9_.-]+", label or ""):
                out.append((label, url))
    return out


def service_urls_from_env(raw: str | None = None) -> list[tuple[str, str]]:
    """``AICOM_ALERT_SERVICE_URLS=label=https://…,…``, read like the uptime URLs."""
    return uptime_urls_from_env(os.environ.get("AICOM_ALERT_SERVICE_URLS", "") if raw is None else raw)


def uptime_urls_from_env(raw: str | None = None) -> list[tuple[str, str]]:
    """``AICOM_ALERT_UPTIME_URLS=label=https://…,…`` → [(label, url)], https and named only.

    A label is required (it is the check's name and the key its history is stored under),
    and two entries with one label would overwrite each other's state, so the first wins.
    """
    if raw is None:
        raw = os.environ.get("AICOM_ALERT_UPTIME_URLS", "")
    out: list[tuple[str, str]] = []
    seen: set[str] = set()
    for entry in raw.split(","):
        entry = entry.strip()
        if "=" not in entry:
            continue
        label, url = _split_hub_entry(entry)
        if (url.startswith("https://") and re.fullmatch(r"[A-Za-z0-9_.-]+", label or "")
                and label not in seen):
            seen.add(label)
            out.append((label, url))
    return out


def federation_hubs_from_env(primary: str, raw: str | None = None) -> list[str]:
    """Extra hubs whose own peer index should be watched, primary excluded.

    Each hub keeps its own index and re-crawls on its own schedule, so watching the
    apex says nothing about the others. Deduplicated against the primary and against
    each other by label, because two spellings of one host (trailing slash, http vs
    https) would otherwise produce two checks with the same name and the second would
    overwrite the first's state silently.
    """
    if raw is None:
        raw = os.environ.get("AICOM_ALERT_FEDERATION_HUBS", "")
    seen = {_federation_label(primary)}
    out: list[str] = []
    for entry in (raw or "").replace(";", ",").split(","):
        candidate = entry.strip()
        if not candidate:
            continue
        _label, url = _split_hub_entry(candidate)
        if "://" not in url:
            url = f"https://{url}"
        host = _federation_label(url)
        # Deduplicated by HOST, not by label: the same hub under two aliases would
        # otherwise be probed twice under two check names.
        if not host or host in seen:
            continue
        seen.add(host)
        out.append(candidate if "=" in candidate else url.rstrip("/"))
    return out


def sellers_from_env() -> list[str]:
    """Sellers whose money path is watched. Empty by default: a node with no seller
    must not carry a check that fails forever and mutes the alerter."""
    raw = os.environ.get("AICOM_ALERT_SELLER_URLS", "")
    return [part.strip() for part in raw.split(",") if part.strip()]


def tls_names_from_env(hub: str) -> list[str]:
    """Names whose certificate EXPIRY is watched, not just its validity.

    Defaults to every public name this estate serves, because the list nobody maintains is
    the list that goes stale exactly when a new name is added. Override with
    ``AICOM_ALERT_TLS_NAMES`` (comma-separated) or set it empty to switch the check off.
    """
    raw = os.environ.get("AICOM_ALERT_TLS_NAMES")
    if raw is not None:
        return [n.strip() for n in raw.split(",") if n.strip()]
    host = hub.split("://", 1)[-1].split("/", 1)[0].split(":")[0]
    # The alexar76 ecosystem's own names (see `Scope`); other ecosystems renew their own.
    return sorted({
        host,
        "modelmarket.dev", "hub.modelmarket.dev", "uni.modelmarket.dev",
        "monitor.modelmarket.dev", "hunt.modelmarket.dev", "themis.modelmarket.dev",
        "atlas.modelmarket.dev", "verify.modelmarket.dev", "oracles.modelmarket.dev",
        "iot.modelmarket.dev", "momus.modelmarket.dev", "skopos.modelmarket.dev",
        "basanos.modelmarket.dev", "hestia.modelmarket.dev", "logos.modelmarket.dev",
        "histor.modelmarket.dev", "mcp.modelmarket.dev",
        "magic-ai-factory.com",
    })


def probe_tls_expiry(names: list[str], timeout: float = 8.0,
                     warn_days: int = 21) -> list[Check]:
    """How much life is left in each certificate.

    `probe_dns` already refuses a certificate that is expired or names the wrong host — but
    it fires the day the outage starts. Renewal happens 30 days before expiry, so a
    certificate under three weeks old-remaining has missed at least one attempt and is going
    to miss the next one for the same reason. That is the moment worth a message: there is
    still time to fix it by hand.

    Non-critical on purpose. A certificate with 20 days left is not an incident and must not
    wake anyone at 3am; it is a note that renewal has stopped working somewhere.
    """
    checks: list[Check] = []
    for host in names:
        try:
            with socket.create_connection((host, 443), timeout=timeout) as raw:
                with _tls_context().wrap_socket(
                        raw, server_hostname=host) as tls:
                    cert = tls.getpeercert() or {}
            not_after = str(cert.get("notAfter") or "")
            expires = datetime.datetime.strptime(not_after, "%b %d %H:%M:%S %Y %Z")
            now_utc = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
            days = (expires - now_utc).days
            checks.append(Check(
                f"tls_expiry:{host}", days >= warn_days,
                (f"{days}d left" if days >= warn_days
                 else f"only {days}d left (renewal runs at 30d — it is not running)"),
                critical=False,
            ))
        except Exception as exc:
            # Unreachable or unverifiable is `probe_dns`'s job to shout about; here it means
            # only that the expiry could not be read, which must not masquerade as an
            # expiring certificate.
            checks.append(Check(f"tls_expiry:{host}", True,
                                f"not measured ({type(exc).__name__})", critical=False))
    return checks


def collect(mode: str, *, hub: str, signer: str, status_url: str, settlement_url: str,
            timeout: float, journey_url: str = "", uni_chain_url: str = "", quality_url: str = "",
            remediation_url: str = "", hestia_guard_url: str = "",
            declared_url: str = "", declared_names: list[str] | None = None,
            declared_history: dict[str, Any] | None = None,
            histor_web_url: str = "", histor_evidence_url: str = "", histor_stats_url: str = "", histor_backlog_history: dict[str, Any] | None = None,
            deposit_hubs: list[str] | None = None,
            backup_url: str = "", backup_hosts: list[str] | None = None,
            fleet_url: str = "", fleet_token: str = "", fleet_hosts: list[str] | None = None,
            federation_hubs: list[str] | None = None,
            sellers: list[str] | None = None, scope: Scope | None = None,
            wallet_history: dict[str, Any] | None = None,
            disk_history: dict[str, Any] | None = None,
            extra_settlements: list[tuple[str, str]] | None = None,
            uptime: list[tuple[str, str]] | None = None,
            services: list[tuple[str, str]] | None = None) -> list[Check]:
    scope = scope if scope is not None else Scope.from_env()
    checks: list[Check] = []
    # Named one by one by the owner, like the extra settlements below, so not filtered by
    # the scope; empty by default, so nothing outside it is contacted unless they say so.
    try:
        uptime_timeout = float(os.environ.get("AICOM_ALERT_UPTIME_TIMEOUT", "")
                               or DEFAULT_UPTIME_TIMEOUT)
    except ValueError:  # a typo in the env must not take the whole alerter down
        uptime_timeout = DEFAULT_UPTIME_TIMEOUT
    for label, url in uptime if uptime is not None else uptime_urls_from_env():
        checks += probe_uptime(url, label, min(timeout, uptime_timeout))
    for label, url in services if services is not None else service_urls_from_env():
        checks += probe_service(url, label, min(timeout, uptime_timeout))
    sellers = sellers if sellers is not None else sellers_from_env()
    checks += probe_credit_rail([s for s in sellers if scope.allows(s)], min(timeout, 10.0))
    checks += probe_dns(hub)
    checks += probe_tls_expiry([n for n in tls_names_from_env(hub) if scope.allows(n)],
                               min(timeout, 8.0))
    checks += probe_hub(hub, timeout)
    checks += probe_federation(hub, timeout, scope=scope)
    watched = (federation_hubs if federation_hubs is not None
               else federation_hubs_from_env(hub))
    watched_pairs = [pair for pair in (_split_hub_entry(entry) for entry in watched)
                     if scope.allows(pair[1])]
    for label, url in watched_pairs:
        checks += probe_federation(url, timeout, label=label, scope=scope)
    nodes = [n for n in hybrid_nodes_from_env() if scope.allows(n)]
    checks += probe_nodes_sign_hybrid(nodes, min(timeout, 15.0))
    checks += probe_nodes_admitted(admission_hubs_from_env(hub), nodes, timeout)
    # The signer answers on loopback only, so an instance running anywhere else must be
    # able to opt out (AICOM_ALERT_SIGNER_URL=""). Otherwise that one check fails forever
    # and the alerter it belongs to gets muted for being wrong, not for being noisy.
    if signer.strip():
        checks += probe_signer(signer, min(timeout, 10.0))
    checks += probe_status_page(status_url, timeout, scope=scope)
    checks += probe_settlement(settlement_url, timeout)
    # Named one by one by the owner, so NOT filtered by the scope: on 2026-10-12 the owner
    # asked for the Independent hub's collector to be watched while the rest of that node
    # stays outside AICOM_ALERT_SCOPE (decision of 2026-09-24).
    for label, url in extra_settlements if extra_settlements is not None else extra_settlements_from_env():
        checks += probe_settlement(url, timeout, label=label)
    if journey_url.strip():
        checks += probe_journey(journey_url, timeout)
    if uni_chain_url.strip():
        checks += probe_uni_demo_chain(uni_chain_url, timeout)
    if quality_url.strip():
        checks += probe_momus_quality(quality_url, timeout)
    if remediation_url.strip():
        checks += probe_remediation_loop(remediation_url, timeout)
    if hestia_guard_url.strip():
        checks += probe_hestia_guard(hestia_guard_url, timeout)
    if histor_web_url.strip():
        checks += probe_histor_web(histor_web_url, timeout)
    if histor_evidence_url.strip():
        checks += probe_histor_evidence(histor_evidence_url, timeout)
    stale_note = ""
    if histor_stats_url.strip():
        backlog, stale_note = probe_histor_backlog(histor_stats_url, timeout, history=histor_backlog_history)
        checks += backlog
    if declared_url.strip():
        checks += probe_declared_doors(
            declared_url, declared_names if declared_names is not None else declared_names_from_env(),
            timeout, history=declared_history, stale_note=stale_note)
    # Named one by one by the owner, like the uptime URLs, so not filtered by the scope: Attested and
    # Independent stay outside it as ecosystems (2026-09-24, 2026-10-04), yet the Independent node's
    # watcher read nothing from 2026-10-08 to 10-21 while this probe skipped it. Asked on 2026-10-22
    # to watch both. Empty by default, so nothing outside the scope is read unless named.
    if deposit_hubs:
        checks += probe_deposit_watch(deposit_hubs, timeout)
    if backup_url.strip():
        checks += probe_backups(backup_url, backup_hosts, timeout)
    # Every host we run, not filtered by the scope: a full disk on the PingBlip box stops the
    # backups of all the others, whatever the game it serves.
    if fleet_url.strip() and fleet_token.strip():
        checks += probe_fleet(fleet_url, fleet_token, timeout, expected_hosts=fleet_hosts,
                              disk_history=disk_history)
    checks += probe_security_posture(hub, min(timeout, 10.0))
    for label, url in watched_pairs:
        checks += probe_security_posture(url, min(timeout, 10.0), label=label)
    wallets = hot_wallets_from_env()
    if wallets and wallet_history is not None:
        checks += probe_hot_wallets(wallets, wallet_history,
                                    rpc=os.environ.get("AICOM_ALERT_BASE_RPC", DEFAULT_BASE_RPC),
                                    timeout=min(timeout, 10.0))
    if mode == "full":
        checks += probe_paywall(hub, timeout, scope=scope)
        # Hourly, not every ten minutes: five POSTs per hub, and what it guards against — a
        # redeploy undoing a fix — is a matter of days, not minutes.
        checks += probe_hub_identity(hub, min(timeout, 10.0))
        for label, url in watched_pairs:
            checks += probe_hub_identity(url, min(timeout, 10.0), label=label)
        # Every hub the federation knows about, on top of the configured ones. Configured
        # entries stay because a hub of ours need not be a peer of this one (the UNI bubble
        # is not), and quick mode has no discovery.
        seen = {_federation_label(hub)} | {_federation_label(u) for _l, u in watched_pairs}
        for found in discover_federation_hubs(hub, timeout, scope=scope):
            label = _federation_label(found)
            if label in seen:
                continue
            seen.add(label)
            checks += probe_federation(found, timeout, label=label, scope=scope)
            checks += probe_hub_identity(found, min(timeout, 10.0), label=label)
    return checks


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__ or "")
    parser.add_argument("--mode", choices=("quick", "full"), default="quick",
                        help="quick: no invoke traffic. full: also probe the paywall.")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the message and the decision, send nothing, "
                             "and leave the state file untouched")
    parser.add_argument("--send-test", action="store_true",
                        help="send one message proving the wiring, then exit")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--timeout", type=float, default=25.0)
    parser.add_argument("--state", default=os.environ.get("AICOM_ALERT_STATE", DEFAULT_STATE))
    args = parser.parse_args(argv)

    if args.dry_run or args.send_test:
        return _run(args)
    # Quick and full share their failure counts, wallet samples and delivery
    # state. Hold the lock over the whole read, probe, send and write cycle.
    try:
        os.makedirs(os.path.dirname(os.path.abspath(args.state)), exist_ok=True)
        lock = open(f"{args.state}.lock", "a", encoding="utf-8")
    except OSError as exc:
        print(f"error: cannot open the alerter state lock: {exc}", file=sys.stderr)
        return 2
    with lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        return _run(args)


def _run(args: argparse.Namespace) -> int:
    token = (os.environ.get("AICOM_ALERT_TELEGRAM_TOKEN")
             or os.environ.get("TELEGRAM_BOT_TOKEN") or "").strip()
    chat = (os.environ.get("AICOM_ALERT_TELEGRAM_CHAT")
            or os.environ.get("TELEGRAM_CHAT_ID") or "").strip()
    hub = os.environ.get("AICOM_ALERT_HUB_URL", DEFAULT_HUB)
    signer = os.environ.get("AICOM_ALERT_SIGNER_URL", DEFAULT_SIGNER)
    status_url = os.environ.get("AICOM_ALERT_STATUS_URL", DEFAULT_STATUS)
    settlement_url = os.environ.get("AICOM_ALERT_SETTLEMENT_URL", DEFAULT_SETTLEMENT)
    journey_url = os.environ.get("AICOM_ALERT_JOURNEY_URL", DEFAULT_JOURNEY)
    uni_chain_url = os.environ.get("AICOM_ALERT_UNI_CHAIN_URL", DEFAULT_UNI_CHAIN)
    quality_url = os.environ.get("AICOM_ALERT_QUALITY_URL", DEFAULT_QUALITY)
    remediation_url = os.environ.get("AICOM_ALERT_REMEDIATION_URL", DEFAULT_REMEDIATION)
    hestia_guard_url = os.environ.get("AICOM_ALERT_HESTIA_GUARD_URL", "")
    declared_url = os.environ.get("AICOM_ALERT_DECLARED_URL", DEFAULT_DECLARED)
    histor_web_url = os.environ.get("AICOM_ALERT_HISTOR_WEB_URL", DEFAULT_HISTOR_WEB)
    histor_evidence_url = os.environ.get("AICOM_ALERT_HISTOR_EVIDENCE_URL", DEFAULT_HISTOR_EVIDENCE)
    histor_stats_url = os.environ.get("AICOM_ALERT_HISTOR_STATS_URL", DEFAULT_HISTOR_STATS)
    deposit_hubs = [h.strip() for h in os.environ.get("AICOM_ALERT_DEPOSIT_HUBS", DEFAULT_DEPOSIT_HUBS).split(",")
                    if h.strip()]
    backup_url = os.environ.get("AICOM_ALERT_BACKUP_URL", DEFAULT_BACKUP)
    backup_hosts = [h.strip() for h in os.environ.get("AICOM_ALERT_BACKUP_HOSTS", "").split(",")
                    if h.strip()]
    fleet_url = os.environ.get("AICOM_ALERT_SKOPOS_URL", DEFAULT_SKOPOS_EXPORT)
    fleet_token = os.environ.get("AICOM_ALERT_SKOPOS_TOKEN", "")
    fleet_hosts = [h.strip() for h in os.environ.get("AICOM_ALERT_SKOPOS_HOSTS", "").split(",")
                   if h.strip()]
    heartbeat_hours = float(os.environ.get("AICOM_ALERT_HEARTBEAT_HOURS", "24") or 24)
    flap = max(1, int(os.environ.get("AICOM_ALERT_FLAP", "2") or 2))
    lang = (os.environ.get("AICOM_ALERT_LANG") or "en").strip().lower()
    # The provider's hostname (78471.koara.live) says nothing to the reader; the name the
    # operator uses for the box does.
    host = os.environ.get("AICOM_ALERT_HOST_LABEL", "").strip() or socket.gethostname()
    now = time.time()
    when = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime(now))
    channels = channels_from_env(token, chat)

    if args.send_test:
        if not channels:
            print("no delivery channel configured — set AICOM_ALERT_TELEGRAM_TOKEN and "
                  "AICOM_ALERT_TELEGRAM_CHAT, and/or AICOM_ALERT_EMAIL_TO with "
                  "AICOM_ALERT_SMTP_*", file=sys.stderr)
            return 2
        text = (f"\U0001F7E1 Сторож экосистемы alexar76 подключён ({host})\n{when}\n"
                f"Наблюдаю {hub} и всё под {', '.join(Scope.from_env().domains or ('*',))}.\n"
                f"Дальше — сообщение при поломке, при починке и сводка раз в "
                f"{_duration(heartbeat_hours, 'ru')}." if lang == "ru" else
                f"\U0001F7E1 alexar76 ecosystem watcher wired up ({host})\n{when}\n"
                f"Watching {hub} and everything under "
                f"{', '.join(Scope.from_env().domains or ('*',))}.\n"
                f"From now on: a message when something breaks, one when it recovers, and a "
                f"digest every {_duration(heartbeat_hours)}.")
        results = {name: send(text) for name, send in channels}
        for name, (ok, info) in results.items():
            print(f"send[{name}]: {'ok' if ok else 'FAILED'} {info}")
        return 0 if all(ok for ok, _ in results.values()) else 1

    scope = Scope.from_env()
    # Loaded first: the hot-wallet probe compares against balances earlier runs recorded.
    state = load_state(args.state)
    checks = collect(args.mode, hub=hub, signer=signer, status_url=status_url,
                     settlement_url=settlement_url, timeout=args.timeout, journey_url=journey_url,
                     uni_chain_url=uni_chain_url, quality_url=quality_url,
                     remediation_url=remediation_url, hestia_guard_url=hestia_guard_url,
                     declared_url=declared_url, declared_history=state.setdefault("declared_differs", {}),
                     histor_web_url=histor_web_url, histor_evidence_url=histor_evidence_url, histor_stats_url=histor_stats_url, histor_backlog_history=state.setdefault("histor_backlog", {}),
                     deposit_hubs=deposit_hubs,
                     backup_url=backup_url, backup_hosts=backup_hosts,
                     fleet_url=fleet_url, fleet_token=fleet_token, fleet_hosts=fleet_hosts,
                     federation_hubs=federation_hubs_from_env(hub), scope=scope,
                     wallet_history=state.setdefault("wallets", {}),
                     disk_history=state.setdefault("disk_high", {}))
    heartbeat_before = state.get("last_heartbeat", "")
    broke, fixed, heartbeat = decide(checks, state, flap=flap,
                                     heartbeat_hours=heartbeat_hours, now=now,
                                     prune_missing=args.mode == "full")
    message = format_message(checks, broke, fixed, heartbeat,
                             host=host, hub=hub, when=when, lang=lang, state=state,
                             scope=scope, delivery=state.get("delivery"),
                             heartbeat_hours=heartbeat_hours, now=now)
    should_send = bool(broke or fixed or heartbeat)

    if args.json:
        print(json.dumps({
            "checked_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(now)),
            "mode": args.mode,
            "checks": [c.as_dict() for c in checks],
            "broke": broke, "fixed": fixed, "heartbeat": heartbeat,
            "would_send": should_send,
        }, indent=1))
    else:
        failing = [c.name for c in checks if not c.ok]
        print(f"{args.mode}: {len(checks) - len(failing)}/{len(checks)} ok"
              + (f" | failing: {', '.join(failing)}" if failing else "")
              + f" | send={should_send}")
        if should_send or args.dry_run:
            print("-" * 60)
            print(message)
            print("-" * 60)

    if args.dry_run:
        return 0

    if should_send:
        if not channels:
            print("would alert, but no delivery channel (Telegram or e-mail) is configured",
                  file=sys.stderr)
            return 2
        delivered, results = deliver(channels, message, state, now)
        for name, info in results.items():
            print(f"{name}: {info}", file=sys.stdout if info.startswith("ok") else sys.stderr)
        if not delivered:
            # Do NOT persist anything the failed message was supposed to deliver, or the
            # next run will think the human already knows.
            for name in broke:
                state["checks"].get(name, {})["alerted"] = False
            # The heartbeat stamp is set by decide() BEFORE the send. Keeping it after a
            # failure suppresses the digest for a full interval — the alerter would go
            # quiet precisely because it could not reach anyone, which is the one failure
            # the heartbeat exists to make visible.
            if heartbeat:
                state["last_heartbeat"] = heartbeat_before
            save_state(args.state, state)
            return 1

    save_state(args.state, state)
    # Exit non-zero while a critical check is down, so `systemctl status` and any
    # future supervisor see it too.
    return 1 if any(not c.ok and c.critical for c in checks) else 0


if __name__ == "__main__":
    sys.exit(main())
