"""BASt Autobahn traffic warnings — gaia.road.events.read@v1.

Host ``verkehr.autobahn.de`` (GeoNutzV §2). Road incident / congestion notices with
source geometry — not a gauge, not a forecast. Empty upstream → offline / no debit.
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime, timedelta
from typing import Any

from gaia.clock import SimClock
from gaia.devices.base import DeviceOffline
from gaia.devices.live import LiveDevice, _env, _num
from gaia.devices.live_p0 import signed_cluster_read
from gaia.devices.live_transport_events import _geometry
from gaia.source_policy import require_approved_source

log = logging.getLogger("gaia.devices.live_autobahn")

_BASE = "https://verkehr.autobahn.de/o/autobahn"
_SAFE_ROAD = re.compile(r"^A[0-9]{1,3}$")
_SAFE_ID = re.compile(r"[A-Za-z0-9_./:-]{1,128}")
_MAX_AGE = timedelta(hours=6)
# Major corridors probed 2026-12-05 (warnings present on several).
_ROADS: tuple[str, ...] = (
    "A1", "A2", "A3", "A4", "A5", "A6", "A7", "A8", "A9",
    "A10", "A40", "A100",
)


def _utc(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        when = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return when.astimezone(UTC) if when.tzinfo else when.replace(tzinfo=UTC)


class AutobahnRoadWarnings(LiveDevice):
    """German Autobahn congestion / incident notices from verkehr.autobahn.de."""

    model = "GAIA-ROAD-EVENTS (Autobahn)"
    policy_id = "autobahn_de"
    fields = {"latitude": "deg", "longitude": "deg", "transport_notice_count": "count"}
    timeout = 20.0
    max_json_bytes = 2_000_000

    def __init__(self, device_id: str, clock: SimClock, **kw: Any) -> None:
        self.url = f"{_BASE}/"
        policy = require_approved_source(self.policy_id)
        policy.require_endpoint(self.url)
        for road in _ROADS:
            policy.require_endpoint(f"{_BASE}/{road}/services/warning")
        self.source = (
            f"{_BASE}/{{road}}/services/warning (BASt / verkehr.autobahn.de Autobahn "
            "traffic warnings; GeoNutzV §2. Congestion and incident notices with published "
            "geometry — warning ≠ gauge, not a travel-time product. Empty → offline.)"
        )
        super().__init__(device_id, clock, **kw)

    def read(self) -> dict[str, Any]:
        now = datetime.now(UTC)
        rows: list[dict[str, Any]] = []
        seen: set[str] = set()
        for road in _ROADS:
            if not _SAFE_ROAD.fullmatch(road):
                continue
            try:
                payload = self._fetch(f"{_BASE}/{road}/services/warning")
            except DeviceOffline:
                continue
            warnings = payload.get("warning") if isinstance(payload, dict) else None
            if not isinstance(warnings, list):
                continue
            for item in warnings:
                if not isinstance(item, dict) or item.get("future") is True:
                    continue
                event_id = str(item.get("identifier") or "")[:128]
                if not event_id or event_id in seen or not _SAFE_ID.fullmatch(event_id):
                    continue
                issued = _utc(item.get("startTimestamp"))
                if issued is None or issued > now + timedelta(minutes=5):
                    continue
                if now - issued > _MAX_AGE:
                    continue
                geom_raw = item.get("geometry")
                geometry = _geometry(geom_raw) if isinstance(geom_raw, dict) else None
                if geometry is None:
                    coord = item.get("coordinate") if isinstance(item.get("coordinate"), dict) else {}
                    lat, lon = _num(coord.get("lat")), _num(coord.get("long"))
                    if lat is None or lon is None:
                        continue
                    geometry = _geometry({"type": "Point", "coordinates": [lon, lat]})
                if geometry is None:
                    continue
                desc = item.get("description")
                notice = " ".join(str(p) for p in desc if p) if isinstance(desc, list) else str(desc or "")
                rows.append({
                    **geometry,
                    "event_id": event_id,
                    "title": str(item.get("title") or road)[:200],
                    "notice_text": notice[:500] or None,
                    "notice_type": "autobahn_warning",
                    "notice_subtype": str(item.get("abnormalTrafficType") or item.get("display_type") or "")[:64],
                    "issue_at": issued.isoformat(),
                    "valid_from": issued.isoformat(),
                    "valid_until": None,
                    "claim_class": "published_road_notice",
                    "evidence_boundary": (
                        "Published German Autobahn traffic notice from verkehr.autobahn.de; "
                        "congestion/incident message, not a sensor gauge or travel-time forecast."
                    ),
                })
                seen.add(event_id)
        if not rows:
            raise DeviceOffline(f"{self.device_id}: Autobahn warnings empty")
        return signed_cluster_read(
            self, rows,
            numeric_keys=tuple(self.fields),
            structured_keys=("geometry", "event_bbox"),
            meta_keys=(
                "event_id", "title", "notice_text", "notice_type", "notice_subtype",
                "issue_at", "valid_from", "valid_until", "claim_class", "evidence_boundary",
            ),
            reading_meta={"source_read_at": datetime.now(UTC).isoformat()},
            empty_values={"transport_notice_count": 0.0},
        )


def register_autobahn_relays(fleet: Any, clock: SimClock, *, key_dir: str) -> int:
    if _env("GAIA_AUTOBAHN_ENABLED", "1").lower() not in ("1", "true", "yes", "on"):
        return 0
    fleet.add(AutobahnRoadWarnings(
        "autobahn-road-warnings-01", clock, site="live-autobahn-warnings", key_dir=key_dir,
    ))
    return 1


__all__ = ["AutobahnRoadWarnings", "register_autobahn_relays"]
