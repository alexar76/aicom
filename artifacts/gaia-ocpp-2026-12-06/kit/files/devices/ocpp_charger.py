"""One connector of an OCPP 1.6J charger connected to GAIA (gaia/ocpp.py), as a switchable, metered device.

``on`` for N seconds is a RemoteStartTransaction with GAIA's id tag and, unless the operator turned it off for a
charger without Smart Charging, a TxProfile charging profile: ``max_current_a`` from the start, 0 A from second N.
That profile is the charger's own hard stop — it holds the car at 0 A after the paid time even if GAIA is gone;
GAIA's backstop then ends the transaction with RemoteStopTransaction. ``off`` is RemoteStopTransaction.

The meter is the charger's own (OCPP MeterValues: Power.Active.Import, Energy.Active.Import.Register), read on
demand with TriggerMessage and otherwise from its reports every 10 s. A charger meters its own connector, so the
"only this load" rule of plugs holds by construction. The effect needs a car that actually draws: a full or
absent car makes an ``on`` show nothing, and it is refused and costs nothing, like a full battery behind a plug.
"""

from __future__ import annotations

import secrets
import time
from typing import Any

from gaia.clock import SimClock
from gaia.devices.base import DeviceOffline
from gaia.devices.plug import SmartPlug


class OcppCharger(SmartPlug):
    model = "GAIA-EVSE (OCPP 1.6J charge point)"
    #: Plausibility profile: a charger may draw far more than a 16 A socket (gaia/plausibility.py).
    physics_profile = "ocpp_evse"
    #: 63 A on three phases at 230 V: the most a charger's register can gain per hour.
    max_power_w = 43_500.0
    MAX_REPORT_AGE_S = 30.0
    TRIGGER_WAIT_S = 6.0

    def __init__(self, device_id: str, clock: SimClock, *, central: Any, cp_id: str, connector: int = 1,
                 id_tag: str = "GAIA", max_current_a: float = 16.0, device_timer: bool = True, **kw: Any):
        super().__init__(device_id, clock, **kw)
        if not isinstance(connector, int) or not 1 <= connector <= 10:
            raise ValueError("an OCPP connector id is 1-10")
        if not 6.0 <= float(max_current_a) <= 63.0:
            raise ValueError("max_current_a: 6-63 A (IEC 61851 starts at 6 A)")
        self.central, self.cp_id, self.connector_id = central, cp_id, connector
        self.id_tag, self.max_current_a, self.device_timer = id_tag, float(max_current_a), bool(device_timer)
        self.source = (f"OCPP 1.6J charge point '{cp_id}' connector {connector}, connected to GAIA; "
                       "GAIA signs what the charger's meter reported")

    def _connector(self):
        return self.central.session(self.cp_id).connector(self.connector_id)

    def _profile(self, seconds: int) -> dict[str, Any]:
        return {
            "chargingProfileId": secrets.randbelow(2_000_000_000) + 1,
            "stackLevel": 0,
            "chargingProfilePurpose": "TxProfile",
            "chargingProfileKind": "Relative",
            "chargingSchedule": {
                "chargingRateUnit": "A",
                "chargingSchedulePeriod": [{"startPeriod": 0, "limit": self.max_current_a},
                                           {"startPeriod": seconds, "limit": 0.0}],
            },
        }

    def set_relay(self, on: bool, duration_s: float | None = None) -> None:
        if on:
            if not duration_s or duration_s <= 0:
                raise ValueError("ON needs a positive duration: plugs never stay on unbounded")
            seconds = int(-(-float(duration_s) // 1))
            payload: dict[str, Any] = {"connectorId": self.connector_id, "idTag": self.id_tag}
            if self.device_timer:
                payload["chargingProfile"] = self._profile(seconds)
            answer = self.central.call(self.cp_id, "RemoteStartTransaction", payload)
            if answer.get("status") != "Accepted":
                raise RuntimeError(f"{self.cp_id} refused RemoteStartTransaction: {answer.get('status')}")
            return
        tx = self._connector().transaction_id
        if tx is None:
            return  # nothing is charging on this connector
        answer = self.central.call(self.cp_id, "RemoteStopTransaction", {"transactionId": tx})
        if answer.get("status") != "Accepted":
            raise RuntimeError(f"{self.cp_id} refused RemoteStopTransaction: {answer.get('status')}")

    @property
    def relay_is_on(self) -> bool:
        try:
            return self._connector().transaction_id is not None
        except DeviceOffline:
            return False

    def sample(self) -> dict[str, float]:
        c = self._connector()  # DeviceOffline when the charger is not connected
        c.meter_event.clear()
        try:
            answer = self.central.call(self.cp_id, "TriggerMessage",
                                       {"requestedMessage": "MeterValues", "connectorId": self.connector_id})
            if answer.get("status") == "Accepted":
                c.meter_event.wait(self.TRIGGER_WAIT_S)
        except (DeviceOffline, RuntimeError):
            pass  # no Remote Trigger: the periodic report below may still be fresh
        c = self._connector()
        age = time.time() - c.meter_at
        if c.power_w is None or age > self.MAX_REPORT_AGE_S:
            raise DeviceOffline(f"{self.device_id}: no power report from the charger in the last "
                                f"{int(self.MAX_REPORT_AGE_S)} s (it must send Power.Active.Import)")
        return {"power_w": float(c.power_w), "energy_wh": float(c.energy_wh or 0.0),
                "relay_on": 1.0 if c.transaction_id is not None else 0.0}


__all__ = ["OcppCharger"]
