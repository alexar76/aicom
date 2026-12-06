"""A small OCPP 1.6J central system: EV chargers connect to GAIA, and the owner's commands reach them.

An OCPP charge point dials out to one central system over a WebSocket (``wss://<gaia>/ocpp/<charge point id>``,
subprotocol ``ocpp1.6``) and keeps the connection open; the central system sends it calls on that socket. GAIA
plays that role only for the chargers the operator lists in the actuators file (``kind: ocpp16``), each with its
own password (HTTP Basic, OCPP Security Profile 1, so the socket must be TLS: wss through the reverse proxy). Only
the SHA-256 of the password is in the file.

What GAIA does here, and nothing more:

* answers what a charger must be answered to stay in service — BootNotification, Heartbeat, StatusNotification,
  Authorize, StartTransaction, StopTransaction, MeterValues; DataTransfer and other vendor calls are declined;
* accepts a start only for the actuator's ``id_tag`` (GAIA's remote starts) and the owner's own cards
  (``local_tags``): a charger has one central system, so the owner's ordinary RFID charging goes through GAIA too;
* asks after boot for power and energy in every meter report, every 10 s (ChangeConfiguration);
* sends the owner's commands as calls: RemoteStartTransaction (with a charging profile that drops the current to
  0 A at the paid end — the charger's own hard stop), RemoteStopTransaction, TriggerMessage(MeterValues).

Calls come from the actuation controller's threads; the socket lives on the server's event loop. ``call()`` bridges
the two with ``run_coroutine_threadsafe`` and a timeout, so a silent charger costs a timeout, never a hang.
"""

from __future__ import annotations

import asyncio
import base64
import binascii
import hashlib
import hmac
import itertools
import json
import logging
import secrets
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable

from gaia.devices.base import DeviceOffline

log = logging.getLogger("gaia.ocpp")

SUBPROTOCOL = "ocpp1.6"
MAX_MESSAGE_BYTES = 65_536
CALL, CALLRESULT, CALLERROR = 2, 3, 4
#: What GAIA asks every meter report to carry, and how often (seconds).
SAMPLED_DATA = "Power.Active.Import,Energy.Active.Import.Register"
SAMPLE_INTERVAL_S = 10
_POWER_UNITS = {"W": 1.0, "kW": 1000.0}
_ENERGY_UNITS = {"Wh": 1.0, "kWh": 1000.0}


def iso_now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


@dataclass
class ChargePoint:
    """What the operator's file says about one charge point (shared by its connectors' actuators)."""

    cp_id: str
    password_sha256: str
    id_tags: set[str] = field(default_factory=set)   # GAIA's remote-start tags + the owner's cards


@dataclass
class Connector:
    status: str = "Unknown"
    transaction_id: int | None = None
    id_tag: str | None = None
    power_w: float | None = None
    energy_wh: float | None = None
    meter_at: float = 0.0
    meter_event: threading.Event = field(default_factory=threading.Event)


class Session:
    def __init__(self, cp_id: str, send: Callable[[str], Awaitable[None]], loop: asyncio.AbstractEventLoop):
        self.cp_id, self.send, self.loop = cp_id, send, loop
        self.pending: dict[str, asyncio.Future] = {}
        self.connectors: dict[int, Connector] = {}
        self.booted = False
        self.closed = False

    def connector(self, n: int) -> Connector:
        return self.connectors.setdefault(int(n), Connector())


def parse_meter_values(meter_value: list[dict[str, Any]]) -> dict[str, float]:
    """Power (W) and the energy register (Wh) from an OCPP 1.6 meterValue list, the latest sample winning.

    A total without ``phase`` wins over per-phase values; per-phase active power alone is summed. The energy
    register is the default measurand when none is named."""
    out: dict[str, float] = {}
    for mv in meter_value or []:
        power_total = power_phases = energy = None
        for sv in mv.get("sampledValue") or []:
            measurand = sv.get("measurand", "Energy.Active.Import.Register")
            unit = sv.get("unit")
            try:
                value = float(sv.get("value"))
            except (TypeError, ValueError):
                continue
            if measurand == "Power.Active.Import":
                scale = _POWER_UNITS.get(unit or "W")
                if scale is None:
                    continue
                phase = sv.get("phase")
                if not phase:
                    power_total = value * scale
                elif phase in ("L1", "L2", "L3", "L1-N", "L2-N", "L3-N"):
                    power_phases = (power_phases or 0.0) + value * scale
            elif measurand == "Energy.Active.Import.Register" and not sv.get("phase"):
                scale = _ENERGY_UNITS.get(unit or "Wh")
                if scale is not None:
                    energy = value * scale
        power = power_total if power_total is not None else power_phases
        if power is not None:
            out["power_w"] = power
        if energy is not None:
            out["energy_wh"] = energy
    return out


class OcppCentral:
    """The charge points GAIA serves, their live sessions, and the calls to them."""

    def __init__(self, charge_points: dict[str, ChargePoint]):
        self.charge_points = charge_points
        self.sessions: dict[str, Session] = {}
        self._uids = itertools.count(1)
        # Unique across restarts without a store: start from the clock.
        self._tx_ids = itertools.count(int(time.time()) % 1_000_000_000)
        self._lock = threading.Lock()

    # ── the socket's side (server event loop) ──────────────────────────────────

    def authenticate(self, cp_id: str, authorization: str | None) -> bool:
        """HTTP Basic: the user is the charge point id, the password's SHA-256 is in the operator's file."""
        cp = self.charge_points.get(cp_id)
        if cp is None or not authorization or not authorization.startswith("Basic "):
            return False
        try:
            user, _, password = base64.b64decode(authorization[6:], validate=True).decode("utf-8").partition(":")
        except (binascii.Error, UnicodeDecodeError):
            return False
        digest = hashlib.sha256(password.encode("utf-8")).hexdigest()
        return hmac.compare_digest(user, cp_id) and hmac.compare_digest(digest, cp.password_sha256)

    async def attach(self, cp_id: str, send: Callable[[str], Awaitable[None]]) -> Session:
        session = Session(cp_id, send, asyncio.get_running_loop())
        with self._lock:
            old = self.sessions.get(cp_id)
            self.sessions[cp_id] = session
        if old is not None:  # a charger that reconnects replaces its old socket
            self._fail_pending(old, "the charge point reconnected")
            old.closed = True
        log.info("charge point %s connected", cp_id)
        return session

    def detach(self, session: Session) -> None:
        session.closed = True
        with self._lock:
            if self.sessions.get(session.cp_id) is session:
                del self.sessions[session.cp_id]
        self._fail_pending(session, "the charge point disconnected")
        log.info("charge point %s disconnected", session.cp_id)

    @staticmethod
    def _fail_pending(session: Session, why: str) -> None:
        for fut in list(session.pending.values()):
            if not fut.done():
                fut.set_exception(DeviceOffline(f"{session.cp_id}: {why}"))
        session.pending.clear()

    async def on_message(self, session: Session, text: str) -> str | None:
        """One frame from the charger; the reply frame to send, if any."""
        if len(text.encode("utf-8")) > MAX_MESSAGE_BYTES:
            return None
        try:
            msg = json.loads(text)
            kind, uid = msg[0], str(msg[1])
        except (ValueError, IndexError, TypeError, KeyError):
            return None
        if kind in (CALLRESULT, CALLERROR):
            fut = session.pending.pop(uid, None)
            if fut is not None and not fut.done():
                if kind == CALLRESULT:
                    fut.set_result(msg[2] if len(msg) > 2 and isinstance(msg[2], dict) else {})
                else:
                    fut.set_exception(RuntimeError(f"{session.cp_id} answered {msg[2] if len(msg) > 2 else '?'}: "
                                                   f"{msg[3] if len(msg) > 3 else ''}"[:200]))
            return None
        if kind != CALL or len(msg) < 4 or not isinstance(msg[3], dict):
            return json.dumps([CALLERROR, uid, "FormationViolation", "not an OCPP-J call", {}])
        action, payload = str(msg[2]), msg[3]
        handler = getattr(self, f"_on_{action}", None)
        if handler is None:
            return json.dumps([CALLERROR, uid, "NotImplemented", f"{action} is not handled here", {}])
        try:
            result = handler(session, payload)
        except (KeyError, TypeError, ValueError) as exc:
            return json.dumps([CALLERROR, uid, "PropertyConstraintViolation", str(exc)[:200], {}])
        return json.dumps([CALLRESULT, uid, result])

    # Calls from the charger ───────────────────────────────────────────────────

    def _accepted(self, session: Session, id_tag: Any) -> str:
        cp = self.charge_points.get(session.cp_id)
        return "Accepted" if cp is not None and str(id_tag) in cp.id_tags else "Invalid"

    def _on_BootNotification(self, session: Session, payload: dict) -> dict:
        first = not session.booted
        session.booted = True
        if first:
            asyncio.get_running_loop().create_task(self._configure(session))
        return {"status": "Accepted", "currentTime": iso_now(), "interval": 60}

    def _on_Heartbeat(self, session: Session, payload: dict) -> dict:
        return {"currentTime": iso_now()}

    def _on_StatusNotification(self, session: Session, payload: dict) -> dict:
        session.connector(int(payload.get("connectorId", 0))).status = str(payload.get("status", "Unknown"))
        return {}

    def _on_Authorize(self, session: Session, payload: dict) -> dict:
        return {"idTagInfo": {"status": self._accepted(session, payload["idTag"])}}

    def _on_StartTransaction(self, session: Session, payload: dict) -> dict:
        status = self._accepted(session, payload["idTag"])
        tx = next(self._tx_ids)
        if status == "Accepted":
            c = session.connector(int(payload["connectorId"]))
            c.transaction_id, c.id_tag = tx, str(payload["idTag"])
            if payload.get("meterStart") is not None:
                c.energy_wh = float(payload["meterStart"])
        return {"transactionId": tx, "idTagInfo": {"status": status}}

    def _on_StopTransaction(self, session: Session, payload: dict) -> dict:
        tx = int(payload["transactionId"])
        for c in session.connectors.values():
            if c.transaction_id == tx:
                c.transaction_id, c.id_tag = None, None
                if payload.get("meterStop") is not None:
                    c.energy_wh = float(payload["meterStop"])
        return {"idTagInfo": {"status": "Accepted"}}

    def _on_MeterValues(self, session: Session, payload: dict) -> dict:
        values = parse_meter_values(payload.get("meterValue") or [])
        c = session.connector(int(payload["connectorId"]))
        if c.transaction_id is None and payload.get("transactionId") is not None:
            # A session GAIA did not see start (it restarted mid-charge): the charger's reports name it.
            c.transaction_id = int(payload["transactionId"])
        if "power_w" in values:
            c.power_w = values["power_w"]
            c.meter_at = time.time()
        if "energy_wh" in values:
            c.energy_wh = values["energy_wh"]
        if "power_w" in values:
            c.meter_event.set()
        return {}

    def _on_DataTransfer(self, session: Session, payload: dict) -> dict:
        return {"status": "UnknownVendorId"}

    def _on_FirmwareStatusNotification(self, session: Session, payload: dict) -> dict:
        return {}

    def _on_DiagnosticsStatusNotification(self, session: Session, payload: dict) -> dict:
        return {}

    async def _configure(self, session: Session) -> None:
        await asyncio.sleep(0.2)  # after the boot answer is on the wire
        for key, value in (("MeterValuesSampledData", SAMPLED_DATA),
                           ("MeterValueSampleInterval", str(SAMPLE_INTERVAL_S))):
            try:
                answer = await self._call(session, "ChangeConfiguration", {"key": key, "value": value}, 10.0)
                if answer.get("status") not in ("Accepted", "RebootRequired"):
                    log.warning("charge point %s: %s=%s answered %s", session.cp_id, key, value, answer)
            except Exception as exc:  # noqa: BLE001 — a charger that ignores this still serves
                log.warning("charge point %s: could not set %s: %s", session.cp_id, key, exc)

    # ── calls to the charger (any thread) ──────────────────────────────────────

    async def _call(self, session: Session, action: str, payload: dict, timeout: float) -> dict:
        uid = f"{next(self._uids)}-{secrets.token_hex(4)}"
        fut = asyncio.get_running_loop().create_future()
        session.pending[uid] = fut
        try:
            await session.send(json.dumps([CALL, uid, action, payload]))
            return await asyncio.wait_for(fut, timeout)
        except asyncio.TimeoutError:
            raise DeviceOffline(f"{session.cp_id}: no answer to {action} within {timeout:g} s") from None
        finally:
            session.pending.pop(uid, None)

    def session(self, cp_id: str) -> Session:
        session = self.sessions.get(cp_id)
        if session is None or session.closed:
            raise DeviceOffline(f"charge point {cp_id} is not connected to GAIA")
        return session

    def call(self, cp_id: str, action: str, payload: dict, timeout: float = 10.0) -> dict:
        session = self.session(cp_id)
        try:
            running = asyncio.get_running_loop()
        except RuntimeError:
            running = None
        if running is session.loop:
            raise RuntimeError("OcppCentral.call blocks; call it from a worker thread, not the server loop")
        fut = asyncio.run_coroutine_threadsafe(self._call(session, action, payload, timeout), session.loop)
        return fut.result(timeout + 2.0)


__all__ = ["ChargePoint", "Connector", "OcppCentral", "SUBPROTOCOL", "Session", "parse_meter_values"]
