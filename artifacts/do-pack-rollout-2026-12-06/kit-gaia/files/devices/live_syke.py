"""SYKE Finland hydrology (Hydrologiarajapinta OData) — gaia.river.read@v1.

CC BY 4.0; cite Syke. Daily provisional discharge (Virtaama Q, m³/s) at fixed
Finnish stations. Empty or older than three days → DeviceOffline (no Hub debit).
Not a flood warning product.
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime, timedelta
from typing import Any
from urllib.parse import quote

from gaia.clock import SimClock
from gaia.devices.base import DeviceOffline
from gaia.devices.live import LiveDevice, _env, _num
from gaia.source_policy import require_approved_source

log = logging.getLogger("gaia.devices.live_syke")

_SAFE_ID = re.compile(r"^[0-9]{1,8}$")
_BASE = "https://rajapinnat.ymparisto.fi/api/Hydrologiarajapinta/1.2/odata"
_MAX_AGE = timedelta(days=3)
# Flag 4 = possibly erroneous; reject. Other Lippu values (incl. 108 provisional) accepted.
_BAD_LIPPU = frozenset({4})

# device_id, Paikka_Id, lat, lon, place — discharge stations probed 2026-12-05.
SYKE_MESH: tuple[tuple[str, str, float, float, str], ...] = (
    ("syke-vantaa-01", "1097", 60.2375, 24.9872, "Vantaa / Oulunkylä"),
    ("syke-tampere-01", "1160", 61.5000, 23.7661, "Tammerkoski, Tampere"),
    ("syke-vaajakoski-01", "1018", 62.2444, 25.8911, "Leppävesi, Vaajakoski"),
    ("syke-oulu-01", "1314", 65.0222, 25.4769, "Merikoski, Oulu"),
    ("syke-montta-01", "1313", 64.8200, 26.0183, "Montta, Oulujoki"),
    ("syke-kemi-01", "1388", 65.7922, 24.5492, "Isohaara, Kemijoki"),
    ("syke-petajaskoski-01", "1383", 66.2714, 25.3408, "Petäjäskoski, Kemijoki"),
    ("syke-seitakorva-01", "1364", 66.4750, 27.3567, "Seitakorva, Kemijoki"),
    ("syke-onki-01", "937", 63.2200, 27.2067, "Onkivesi, Viannonkoski"),
    ("syke-pielisjoki-01", "919", 62.7692, 30.1339, "Pielisjoki, Kaltimo"),
    ("syke-harjavalta-01", "1188", 61.3372, 22.1175, "Harjavalta, Kokemäenjoki"),
    ("syke-skatila-01", "1214", 63.0917, 21.8878, "Skatila, Kyrönjoki"),
)


def _syke_time(raw: Any) -> datetime | None:
    text = str(raw or "").strip()
    if not text:
        return None
    try:
        when = datetime.fromisoformat(text.replace("Z", "+00:00"))
    except ValueError:
        return None
    if when.tzinfo is None:
        when = when.replace(tzinfo=UTC)
    return when.astimezone(UTC)


class SykeRiverGauge(LiveDevice):
    """SYKE Hydrologiarajapinta daily discharge at one Finnish station — CC BY 4.0."""

    model = "GAIA-RIVER (SYKE)"
    policy_id = "syke_hydrology"
    fields = {
        "discharge_m3s": "m3/s",
        "latitude": "deg",
        "longitude": "deg",
        "observation_unix": "s",
    }
    timeout = 25.0
    max_json_bytes = 500_000

    def __init__(
        self,
        device_id: str,
        clock: SimClock,
        *,
        paikka_id: str,
        latitude: float,
        longitude: float,
        place: str,
        **kw: Any,
    ) -> None:
        paikka_id = str(paikka_id or "").strip()
        if not _SAFE_ID.fullmatch(paikka_id):
            raise ValueError(f"invalid SYKE Paikka_Id: {paikka_id!r}")
        self.paikka_id = paikka_id
        self.latitude = float(latitude)
        self.longitude = float(longitude)
        self.place = place
        since = (datetime.now(UTC) - _MAX_AGE - timedelta(days=1)).strftime("%Y-%m-%dT00:00:00")
        self.url = (
            f"{_BASE}/Virtaama?$top=5&$orderby=Aika%20desc"
            f"&$filter=Paikka_Id%20eq%20{quote(paikka_id, safe='')}"
            f"%20and%20Aika%20ge%20datetime'{since}'"
        )
        require_approved_source(self.policy_id).require_endpoint(self.url)
        self.source = (
            f"{_BASE}/Virtaama (Finnish Environment Institute SYKE Hydrologiarajapinta 1.2; "
            f"CC BY 4.0 — cite Syke. Daily provisional discharge Q at {place}; "
            "Finland only; not a flood warning. Empty or stale → offline.)"
        )
        super().__init__(device_id, clock, **kw)

    def sample(self) -> dict[str, float]:
        return self.map(self._fetch(self.url))

    def map(self, payload: Any) -> dict[str, float]:
        rows = payload.get("value") if isinstance(payload, dict) else None
        if not isinstance(rows, list) or not rows:
            raise DeviceOffline(f"{self.device_id}: SYKE Virtaama empty")
        now = datetime.now(UTC)
        best: tuple[datetime, float] | None = None
        for row in rows:
            if not isinstance(row, dict):
                continue
            if str(row.get("Paikka_Id")) != self.paikka_id:
                continue
            lippu = row.get("Lippu_id")
            if lippu is not None and int(lippu) in _BAD_LIPPU:
                continue
            stamp = _syke_time(row.get("Aika"))
            value = _num(row.get("Arvo"))
            if stamp is None or value is None or value < 0 or value > 200_000:
                continue
            if not timedelta(days=-1) <= now - stamp <= _MAX_AGE:
                continue
            if best is None or stamp > best[0]:
                best = (stamp, float(value))
        if best is None:
            raise DeviceOffline(f"{self.device_id}: SYKE no current discharge")
        stamp, value = best
        return {
            "discharge_m3s": value,
            "latitude": self.latitude,
            "longitude": self.longitude,
            "observation_unix": stamp.timestamp(),
        }


def register_syke_relays(fleet: Any, clock: SimClock, *, key_dir: str) -> int:
    if _env("GAIA_SYKE_ENABLED", "1").lower() not in ("1", "true", "yes", "on"):
        return 0
    n = 0
    for device_id, paikka_id, lat, lon, place in SYKE_MESH:
        try:
            fleet.add(SykeRiverGauge(
                device_id, clock, paikka_id=paikka_id, latitude=lat, longitude=lon,
                place=place, site=f"live-{device_id}", key_dir=key_dir,
            ))
            n += 1
        except ValueError as exc:
            log.warning("SYKE %s skipped: %s", device_id, exc)
    return n


__all__ = ["SykeRiverGauge", "SYKE_MESH", "register_syke_relays"]
