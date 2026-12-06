"""Trafikverket Sweden road weather — gaia.road.read@v1.

Requires ``GAIA_TRAFIKVERKET_API_KEY`` (fail-closed / not registered if unset).
Host ``api.trafikinfo.trafikverket.se``; WeatherMeasurepoint, CC0. Swedish roads only.
"""

from __future__ import annotations

import logging
import re
from datetime import UTC, datetime, timedelta
from typing import Any
from xml.sax.saxutils import escape

import httpx

from gaia.clock import SimClock
from gaia.devices.base import DeviceOffline
from gaia.devices.live import LiveDevice, _UA, _env, _num
from gaia.devices.live_p0 import signed_cluster_read
from gaia.devices._policy import _assert_url_allowed
from gaia.source_policy import require_approved_source

log = logging.getLogger("gaia.devices.live_trafikverket")

_URL = "https://api.trafikinfo.trafikverket.se/v2/data.json"
_MAX_AGE = timedelta(hours=2)
_POINT = re.compile(
    r"POINT\s*\(\s*([+-]?\d+(?:\.\d+)?)\s+([+-]?\d+(?:\.\d+)?)\s*\)", re.I,
)
_DEFAULT_LIMIT = 200


class TrafikverketRoadWeather(LiveDevice):
    """Trafikverket Road.WeatherInfo measure points — CC0, Sweden only."""

    model = "GAIA-ROAD (Trafikverket)"
    policy_id = "trafikverket_road"
    fields = {
        "temperature_c": "C",
        "wind_mps": "m/s",
        "latitude": "deg",
        "longitude": "deg",
    }
    timeout = 30.0
    max_json_bytes = 4_000_000
    url = _URL
    _default_limit = _DEFAULT_LIMIT

    def __init__(self, device_id: str, clock: SimClock, *, api_key: str, **kw: Any) -> None:
        key = (api_key or "").strip()
        if not key or len(key) > 128:
            raise ValueError("GAIA_TRAFIKVERKET_API_KEY required")
        self._api_key = key
        require_approved_source(self.policy_id).require_endpoint(self.url)
        self.source = (
            f"{_URL} (Trafikverket Open API WeatherMeasurepoint / Road.WeatherInfo; CC0. "
            "Swedish roadside weather stations — air temperature and wind; not a travel-time "
            "or incident feed. Empty or stale → offline.)"
        )
        super().__init__(device_id, clock, **kw)

    def _request_xml(self, limit: int) -> str:
        return (
            "<REQUEST>"
            f'<LOGIN authenticationkey="{escape(self._api_key)}"/>'
            '<QUERY objecttype="WeatherMeasurepoint" namespace="Road.WeatherInfo" '
            f'schemaversion="2.1" limit="{int(limit)}">'
            "<FILTER><EQ name=\"Deleted\" value=\"false\"/></FILTER>"
            "</QUERY></REQUEST>"
        )

    def _fetch(self, url: str) -> Any:
        _assert_url_allowed(url)
        try:
            response = httpx.post(
                url,
                content=self._request_xml(self._default_limit).encode("utf-8"),
                headers={
                    "User-Agent": _UA,
                    "Content-Type": "text/xml",
                    "Accept": "application/json",
                },
                timeout=self.timeout,
                follow_redirects=False,
            )
        except httpx.HTTPError as exc:
            raise DeviceOffline(
                f"{self.device_id}: Trafikverket unreachable ({type(exc).__name__})"
            ) from exc
        if response.status_code != 200:
            raise DeviceOffline(f"{self.device_id}: Trafikverket HTTP {response.status_code}")
        if len(response.content) > self.max_json_bytes:
            raise DeviceOffline(f"{self.device_id}: Trafikverket body too large")
        try:
            return response.json()
        except ValueError as exc:
            raise DeviceOffline(f"{self.device_id}: Trafikverket non-JSON") from exc

    @staticmethod
    def _wgs84(geom: Any) -> tuple[float, float] | None:
        text = ""
        if isinstance(geom, dict):
            text = str(geom.get("WGS84") or "")
        match = _POINT.search(text)
        if not match:
            return None
        lon, lat = float(match.group(1)), float(match.group(2))
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            return None
        return lat, lon

    @staticmethod
    def _stamp(raw: Any) -> datetime | None:
        text = str(raw or "").strip()
        if not text:
            return None
        try:
            when = datetime.fromisoformat(text)
        except ValueError:
            return None
        if when.tzinfo is None:
            when = when.replace(tzinfo=UTC)
        return when.astimezone(UTC)

    def collect_hotspots(self, payload: Any, *, limit: int | None = None) -> list[dict[str, Any]]:
        result = (payload or {}).get("RESPONSE", {}).get("RESULT") if isinstance(payload, dict) else None
        block = result[0] if isinstance(result, list) and result else {}
        if isinstance(block, dict) and block.get("ERROR"):
            raise DeviceOffline(f"{self.device_id}: Trafikverket error")
        points = block.get("WeatherMeasurepoint") if isinstance(block, dict) else None
        if not isinstance(points, list) or not points:
            raise DeviceOffline(f"{self.device_id}: Trafikverket road weather empty")
        now = datetime.now(UTC)
        scored: list[tuple[float, dict[str, Any]]] = []
        for pt in points:
            if not isinstance(pt, dict):
                continue
            coords = self._wgs84(pt.get("Geometry"))
            obs = pt.get("Observation") if isinstance(pt.get("Observation"), dict) else {}
            stamp = self._stamp(obs.get("Sample"))
            air = obs.get("Air") if isinstance(obs.get("Air"), dict) else {}
            temp_block = air.get("Temperature") if isinstance(air.get("Temperature"), dict) else {}
            temp = _num(temp_block.get("Value"))
            if coords is None or stamp is None or temp is None:
                continue
            if not timedelta(hours=-1) <= now - stamp <= _MAX_AGE:
                continue
            wind_mps = None
            wind = obs.get("Wind")
            rows = wind if isinstance(wind, list) else [wind] if isinstance(wind, dict) else []
            for wrow in rows:
                if not isinstance(wrow, dict):
                    continue
                speed = wrow.get("Speed") if isinstance(wrow.get("Speed"), dict) else {}
                wind_mps = _num(speed.get("Value"))
                if wind_mps is not None:
                    break
            lat, lon = coords
            item: dict[str, Any] = {
                "temperature_c": float(temp),
                "latitude": lat,
                "longitude": lon,
                "station_id": str(pt.get("Id") or "")[:32],
                "station_name": str(pt.get("Name") or "")[:80],
            }
            if wind_mps is not None and 0 <= wind_mps <= 80:
                item["wind_mps"] = float(wind_mps)
            scored.append((abs(float(temp)), item))
        if not scored:
            raise DeviceOffline(f"{self.device_id}: Trafikverket no current air temperature")
        scored.sort(key=lambda t: t[0], reverse=True)
        cap = max(1, min(int(limit or self._default_limit), 1000))
        return [h for _, h in scored[:cap]]

    def map(self, payload: Any) -> dict[str, float | None]:
        row = self.collect_hotspots(payload, limit=1)[0]
        return {
            "temperature_c": float(row["temperature_c"]),
            "wind_mps": float(row["wind_mps"]) if row.get("wind_mps") is not None else None,
            "latitude": float(row["latitude"]),
            "longitude": float(row["longitude"]),
        }

    def read(self) -> dict[str, Any]:
        payload = self._fetch(self.url)
        hotspots = self.collect_hotspots(payload)
        return signed_cluster_read(
            self, hotspots,
            numeric_keys=("temperature_c", "wind_mps", "latitude", "longitude"),
            meta_keys=("station_id", "station_name"),
        )


def register_trafikverket_relays(fleet: Any, clock: SimClock, *, key_dir: str) -> int:
    if _env("GAIA_TRAFIKVERKET_ENABLED", "1").lower() not in ("1", "true", "yes", "on"):
        return 0
    key = _env("GAIA_TRAFIKVERKET_API_KEY")
    if not key:
        log.info("Trafikverket road weather skipped (set GAIA_TRAFIKVERKET_API_KEY to enable)")
        return 0
    try:
        fleet.add(TrafikverketRoadWeather(
            "trafikverket-road-01", clock, api_key=key,
            site="live-trafikverket-road", key_dir=key_dir,
        ))
    except ValueError as exc:
        log.warning("Trafikverket skipped: %s", exc)
        return 0
    return 1


__all__ = ["TrafikverketRoadWeather", "register_trafikverket_relays"]
