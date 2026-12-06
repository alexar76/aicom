"""A switch in the owner's Home Assistant, metered by a power sensor of the same circuit.

Home Assistant reaches devices GAIA has no driver for (Zigbee and Z-Wave relays, vendor clouds, Matter). GAIA
still charges only for a measured effect, so an actuator here is a pair the operator names in the actuators
file: a ``switch.*`` entity and the ``sensor.*`` that measures the power of exactly that switch's load (W or kW),
optionally an energy sensor (Wh or kWh). A whole-house meter is not that sensor: another appliance would
"prove" this one.

The hard stop. Tasmota and Shelly switch themselves off after the paid time (PulseTime, toggle_after). A Home
Assistant switch has no such timer, so ON runs the owner's own pulse script in Home Assistant, one per actuator,
``mode: restart``: turn on, wait ``seconds``, turn off (template in docs/ACTUATION.md). The off then happens in
Home Assistant even if GAIA is gone; GAIA's own backstop timer still runs too. Limits, said plainly: a Home
Assistant restart during the wait drops the delay, and the switch stays on until GAIA's backstop or the owner
switches it off. Prefer the Tasmota or Shelly driver where the device speaks MQTT itself.

Access: ``GAIA_HA_URL`` (http(s)://host:8123) and a long-lived token in ``GAIA_HA_TOKEN`` (from the operator's
secret store; never in the actuators file). GAIA calls only ``/api/states/<entity>`` and the services
``script.turn_on``, ``script.turn_off`` and ``switch.turn_off`` for the entities the operator listed; a caller
names an actuator id, never an entity.
"""

from __future__ import annotations

import re
import time
from datetime import datetime
from typing import Any
from urllib.parse import urlsplit

import httpx

from gaia.clock import SimClock
from gaia.devices.base import DeviceOffline
from gaia.devices.plug import SmartPlug

_ENTITY = re.compile(r"^[a-z_]+\.[a-z0-9_]{1,128}$")
_POWER_UNITS = {"W": 1.0, "kW": 1000.0}
_ENERGY_UNITS = {"Wh": 1.0, "kWh": 1000.0}


def check_entity(entity: str, domain: str, what: str) -> str:
    if not isinstance(entity, str) or not _ENTITY.match(entity) or entity.split(".", 1)[0] != domain:
        raise ValueError(f"{what} must be a Home Assistant {domain}.<object_id> entity, not {entity!r}")
    return entity


class HomeAssistantClient:
    """The operator's Home Assistant REST API: states and three services, nothing else."""

    def __init__(self, url: str, token: str, *, transport: httpx.BaseTransport | None = None,
                 timeout: float = 5.0):
        parts = urlsplit(url)
        if parts.scheme not in ("http", "https") or not parts.hostname or parts.path not in ("", "/"):
            raise ValueError("GAIA_HA_URL must be http(s)://host[:port] (Home Assistant's base URL)")
        if not token:
            raise ValueError("GAIA_HA_TOKEN is not set (a Home Assistant long-lived access token)")
        self.base = f"{parts.scheme}://{parts.netloc}"
        self.host = parts.netloc
        self._http = httpx.Client(base_url=self.base, timeout=timeout, transport=transport,
                                  headers={"Authorization": f"Bearer {token}",
                                           "Content-Type": "application/json"})

    def state(self, entity: str) -> dict[str, Any]:
        r = self._http.get(f"/api/states/{entity}")
        if r.status_code == 404:
            raise DeviceOffline(f"Home Assistant has no entity {entity}")
        r.raise_for_status()
        return r.json()

    def call(self, domain: str, service: str, data: dict[str, Any]) -> None:
        if (domain, service) not in (("script", "turn_on"), ("script", "turn_off"),
                                     ("switch", "turn_off")):
            raise ValueError(f"GAIA does not call {domain}.{service}")
        r = self._http.post(f"/api/services/{domain}/{service}", json=data)
        r.raise_for_status()


def _age_s(state: dict[str, Any]) -> float:
    stamp = state.get("last_reported") or state.get("last_updated") or ""
    try:
        return time.time() - datetime.fromisoformat(str(stamp).replace("Z", "+00:00")).timestamp()
    except ValueError:
        return float("inf")


class HomeAssistantPlug(SmartPlug):
    """One switch entity + its power sensor (+ optional energy sensor) + its pulse script."""

    model = "GAIA-PLUG (Home Assistant switch + power sensor)"
    #: A power sensor reports on change; a value older than this is not evidence of the present.
    MAX_REPORT_AGE_S = 300.0

    def __init__(self, device_id: str, clock: SimClock, *, client: HomeAssistantClient, switch: str,
                 power: str, pulse_script: str, energy: str | None = None, **kw: Any):
        super().__init__(device_id, clock, **kw)
        self.client = client
        self.switch = check_entity(switch, "switch", "the switch")
        self.power = check_entity(power, "sensor", "the power sensor")
        self.energy = check_entity(energy, "sensor", "the energy sensor") if energy else None
        self.pulse_script = check_entity(pulse_script, "script", "the pulse script")
        self.source = (f"Home Assistant at {client.host}: {self.switch}, metered by {self.power}; "
                       "GAIA signs what Home Assistant reported")
        self._relay = False

    def set_relay(self, on: bool, duration_s: float | None = None) -> None:
        if on:
            if not duration_s or duration_s <= 0:
                raise ValueError("ON needs a positive duration: plugs never stay on unbounded")
            seconds = int(-(-float(duration_s) // 1))
            # The owner's pulse script turns the switch on, waits, and turns it off in Home Assistant.
            self.client.call("script", "turn_on", {"entity_id": self.pulse_script,
                                                   "variables": {"seconds": seconds}})
            self._relay = True
        else:
            # Stop a running pulse first, or its pending "off" is the only thing left of it; then off.
            self.client.call("script", "turn_off", {"entity_id": self.pulse_script})
            self.client.call("switch", "turn_off", {"entity_id": self.switch})
            self._relay = False

    @property
    def relay_is_on(self) -> bool:
        return self._relay

    def _number(self, entity: str, units: dict[str, float], what: str) -> float:
        st = self.client.state(entity)
        value = st.get("state")
        if value in (None, "unavailable", "unknown"):
            raise DeviceOffline(f"{self.device_id}: {entity} is {value}")
        unit = (st.get("attributes") or {}).get("unit_of_measurement")
        if unit not in units:
            raise DeviceOffline(f"{self.device_id}: {entity} reports {unit!r}, not a {what} unit "
                                f"({', '.join(units)})")
        if _age_s(st) > self.MAX_REPORT_AGE_S:
            raise DeviceOffline(f"{self.device_id}: {entity} has not reported for over "
                                f"{int(self.MAX_REPORT_AGE_S)} s")
        try:
            return float(value) * units[unit]
        except (TypeError, ValueError):
            raise DeviceOffline(f"{self.device_id}: {entity} is not a number: {value!r}") from None

    def sample(self) -> dict[str, float]:
        try:
            power = self._number(self.power, _POWER_UNITS, "power")
            switch = self.client.state(self.switch).get("state")
            energy = self._number(self.energy, _ENERGY_UNITS, "energy") if self.energy else 0.0
        except httpx.HTTPError as exc:
            raise DeviceOffline(f"{self.device_id}: Home Assistant did not answer: "
                                f"{type(exc).__name__}") from None
        if switch not in ("on", "off"):
            raise DeviceOffline(f"{self.device_id}: {self.switch} is {switch}")
        self._relay = switch == "on"
        return {"power_w": power, "energy_wh": energy, "relay_on": 1.0 if self._relay else 0.0}


__all__ = ["HomeAssistantClient", "HomeAssistantPlug", "check_entity"]
