"""GAIA runtime + AIMarket capability spec.

The demo fleet: two co-located weather stations (shared site truth — the
sibling check needs a twin), one air-quality node, one energy meter. Four
priced capabilities plus a free fleet status:

    gaia.weather.read@v1  $0.001   one attested reading (ws-01/ws-02)
    gaia.air.read@v1      $0.001   one attested reading (aq-01)
    gaia.energy.read@v1   $0.001   one attested reading (em-01)
    gaia.window@v1        $0.05    bundle of N readings in one invoke — the
                                   micro-billing pattern: the hub ledger bills
                                   whole cents (ceil), so sub-cent readings are
                                   sold in bundles that clear both the 1¢
                                   quantum and the Pay-on-Verified price floor
    gaia.verify@v1        $0.002   plausibility verdict as a sellable good
                                   (same math the /v1/verify endpoint serves)
    gaia.fleet.status@v1  free     device registry incl. pinned device pubkeys
    gaia.place.resolve@v1 free     place name or coordinate → one place (GeoNames), and
                                   the reads that cover it; only with a gazetteer
    gaia.power.price.read@v1 $0.001  day-ahead electricity price of a bidding zone (SMARD)
    gaia.power.window@v1  $0.002   cheapest window of N hours in the published horizon
    gaia.imagery.read@v1  $0.005   latest cloud-free Sentinel-2 indices at a point
    gaia.actuator.list@v1 free     the operator's actuators (GAIA_ACTUATION_ENABLED=1)
    gaia.actuate@v1       $0.05    switch one; paid only for the measured effect
"""

from __future__ import annotations

import math
import os
from collections.abc import Callable
from typing import Any

from oracle_core import Capability, OracleSpec

from gaia.clock import SimClock
from gaia.devices import AirQualitySim, EnergyMeterSim, SiteWeather, WeatherStationSim
from gaia.fleet import Fleet
from gaia.plausibility import PlausibilityVerifier
from gaia.verifier import VerifierService


class GatewayRuntime:
    """Everything the handlers close over: clock, fleet, verifier."""

    def __init__(
        self,
        *,
        key_dir: str = "data/devices",
        seed: int = 0,
        start_epoch: float = 1_767_225_600.0,
        tick_s: float = 60.0,
        autotick: bool = True,
    ):
        live = os.environ.get("GAIA_ENABLE_LIVE", "").strip().lower() in ("1", "true", "yes", "on")
        # Live relays stamp wall-clock fetch time; frozen sim-time would fail
        # freshness / rate checks against real upstream observations. Real actuators
        # (a plug, a charger) report in real time too: their command records, meter
        # readings and energy registers must share one clock that moves.
        from gaia.actuation import real_actuators_listed

        self.clock = SimClock(start_epoch, realtime=live or real_actuators_listed())
        self.tick_s = tick_s
        self.autotick = autotick
        self.fleet = Fleet()

        site = SiteWeather(self.clock, seed=seed)
        self.fleet.add(WeatherStationSim("ws-01", self.clock, site, site="demo-site-1",
                                         seed=seed, key_dir=key_dir))
        self.fleet.add(WeatherStationSim("ws-02", self.clock, site, site="demo-site-1",
                                         seed=seed + 1, key_dir=key_dir))
        self.fleet.add(AirQualitySim("aq-01", self.clock, site="demo-site-1",
                                     seed=seed + 2, key_dir=key_dir))
        self.fleet.add(EnergyMeterSim("em-01", self.clock, site="demo-site-1",
                                      seed=seed + 3, key_dir=key_dir))

        # Operator SIM extras from gaia/config/extra_sensors.yaml
        from gaia.devices.extra_sensors import register_sim_extras

        register_sim_extras(self.fleet, self.clock, key_dir=key_dir, seed=seed + 10)

        # Optional LIVE relays alongside the simulators (opt-in via GAIA_ENABLE_LIVE).
        # Each read hits a real public API (NWS, Open-Meteo, UK carbon, USGS, NOAA
        # tides, openSenseMap, SensorThings, optional OpenAQ) through the same
        # Ed25519 + plausibility path. Hosts are allowlisted (SSRF). Off by default
        # for deterministic tests; public demo sets GAIA_ENABLE_LIVE=1.
        if live:
            from gaia.devices.live import build_live_fleet

            for _dev in build_live_fleet(self.clock, key_dir=key_dir).devices():
                self.fleet.add(_dev)

        # Pay-on-verified actuation over the operator's own plugs (GAIA_ACTUATION_ENABLED);
        # None when off, and then no actuation capability is advertised.
        from gaia.actuation import build_controller

        self.actuation = build_controller(self.fleet, self.clock, key_dir=key_dir)
        # With actuation on: the plugs' consumption store (oracle_core.storage: SQLite in the
        # data directory, Postgres via ORACLE_DATABASE_URL) and the owner requests' nonces.
        # The sampler is started by gaia.main in the serving process, never here.
        self.consumption = None
        self.owner_nonces = None
        if self.actuation is not None:
            from pathlib import Path

            from oracle_core.storage import open_store

            from gaia.consumption import ConsumptionStore
            from gaia.owner_auth import NonceBook

            data_dir = Path(os.environ.get("GAIA_ACTUATION_DIR", "") or Path(key_dir).parent)
            self.consumption = ConsumptionStore(open_store(data_dir=data_dir))
            self.owner_nonces = NonceBook(data_dir / "owner-nonces.json")

        self.verifier = PlausibilityVerifier(self.fleet)
        self.service = VerifierService(self.verifier)
        if self.actuation is not None:
            self.actuation.plausibility = self.verifier

        # Any populated place by name (GeoNames), when GAIA_GAZETTEER_PATH names a built
        # gazetteer; None keeps place matching to the cities GAIA relays.
        from gaia.gazetteer import load_default

        self.gazetteer = load_default()

    def read(self, device_id: str) -> dict[str, Any]:
        """One reading; in autotick mode simulated time advances per read so
        consecutive reads see a moving world (like polling real hardware)."""
        if self.autotick:
            self.clock.advance(self.tick_s)
        return self.fleet.read(device_id)

    def warm_up(self, readings_per_device: int = 40) -> None:
        """Build enough history for z-scores/siblings before selling verdicts."""
        from gaia.devices.live import LiveDevice

        for _ in range(readings_per_device):
            self.clock.advance(self.tick_s)
            for device in self.fleet.devices():
                # Live relays build history from real reads over time — never hammer
                # a real public API with synthetic warm-up traffic.
                if isinstance(device, LiveDevice):
                    continue
                if device.fault.kind != "dropout":
                    self.fleet.read(device.device_id)


# ── Handlers ──────────────────────────────────────────────────────────────────

_SOURCE_READ_CAPABILITIES = {
    "aodn_wave_buoys": "gaia.marine.read@v1",
    "bc_wildfire": "gaia.fire.perimeters.read@v1",
    "dea_hotspots": "gaia.fire.hotspots.read@v1",
    "geonet_volcano": "gaia.volcano.read@v1",
    "irish_weather_buoys": "gaia.marine.read@v1",
    "meteoswiss_pollen": "gaia.pollen.read@v1",
    "ndw_ev_charging": "gaia.ev.charging.read@v1",
    "noaa_spc_storm_reports": "gaia.storm.reports.read@v1",
    "noaa_washington_vaac": "gaia.volcanic.ash.read@v1",
    "arso_hydrometry": "gaia.river.read@v1",
    "bfs_gamma_odl": "gaia.radiation.ambient.read@v1",
    "chmi_hydrometry": "gaia.river.read@v1",
    "eccc_raqdps_smoke": "gaia.smoke.forecast.read@v1",
    "entur_rail": "gaia.rail.read@v1",
    "geonet_coastal": "gaia.tide.read@v1",
    "kartverket_tide": "gaia.tide.read@v1",
    "noaa_aoml_drifters": "gaia.ocean.drifters.read@v1",
    "noaa_ports_air_gap": "gaia.bridge.clearance.read@v1",
    "smhi_ocean_observations": "gaia.ocean.observations.read@v1",
    "swpc_drap": "gaia.hf.absorption.read@v1",
    "toronto_bikeshare": "gaia.bikeshare.read@v1",
    "toronto_road_restrictions": "gaia.road.events.read@v1",
    "ukpn_live_faults": "gaia.power.outages.read@v1",
    "fr_fuel_prices": "gaia.fuel.price.read@v1",
    "faa_nas_status": "gaia.airport.status.read@v1",
    "cbp_border_wait": "gaia.border.wait.read@v1",
    "cbsa_border_wait": "gaia.border.wait.read@v1",
    "nifc_wfigs": "gaia.fire.incident.read@v1",
    "usbr_rise": "gaia.reservoir.read@v1",
    "gios_pl_air": "gaia.air.read@v1",
    "uba_de_air": "gaia.air.read@v1",
    "chmi_air": "gaia.air.read@v1",
    "syke_hydrology": "gaia.river.read@v1",
    "autobahn_de": "gaia.road.events.read@v1",
    "trafikverket_road": "gaia.road.read@v1",
    "nve_varsom": "gaia.avalanche.read@v1",
    "slf_avalanche": "gaia.avalanche.read@v1",
    "slf_imis": "gaia.snow.read@v1",
    "energinet_co2": "gaia.grid.read@v1",
}


def _scope_device_reads(
    runtime: GatewayRuntime, capability_id: str, read: Callable[[dict[str, Any]], Any],
) -> Callable[[dict[str, Any]], Any]:
    """Bind source-specific devices to their published SKU before legacy handlers run."""
    def handler(data: dict[str, Any]) -> Any:
        raw = data if isinstance(data, dict) else {}
        device_id = str(raw.get("device_id") or "").strip()
        if device_id:
            try:
                device = runtime.fleet.get(device_id)
            except ValueError:
                # The handler owns legacy aliases and unknown-device errors.
                pass
            else:
                expected = _SOURCE_READ_CAPABILITIES.get(getattr(device, "policy_id", None))
                if expected is not None and capability_id != expected:
                    raise ValueError(f"{device_id} must be read through {expected}")
        return read(data)

    return handler


def _read_handler(
    runtime: GatewayRuntime, default_device: str, *, allowed_devices: tuple[str, ...] = (),
):
    def handler(data: dict[str, Any]) -> dict[str, Any]:
        device_id = str(data.get("device_id") or default_device)
        if allowed_devices and device_id not in allowed_devices:
            raise ValueError(f"unsupported device for this capability: {device_id}")
        return runtime.read(device_id)  # ValueError (unknown) -> {ok:false}
    return handler


_REGIONAL_IN = {
    "type": "object",
    "properties": {
        "device_id": {"type": "string"},
        "west": {"type": "number", "minimum": -180, "maximum": 180},
        "south": {"type": "number", "minimum": -90, "maximum": 90},
        "east": {"type": "number", "minimum": -180, "maximum": 180},
        "north": {"type": "number", "minimum": -90, "maximum": 90},
    },
}


def _regional_read_handler(runtime: GatewayRuntime, device_id: str):
    def handler(data: dict[str, Any]) -> dict[str, Any]:
        if data.get("device_id") not in (None, "", device_id):
            raise ValueError(f"unsupported device for this capability: {data['device_id']}")
        keys = ("west", "south", "east", "north")
        if not any(data.get(key) is not None for key in keys):
            if any(data.get(key) is not None for key in ("offset", "limit", "snapshot_unix", "snapshot_id")):
                raise ValueError("pagination requires the original bounding box")
            return runtime.read(device_id)
        if not all(type(data.get(key)) in (int, float) for key in keys):
            raise ValueError("west, south, east and north must be supplied together as numbers")
        west, south, east, north = (float(data[key]) for key in keys)
        if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
            raise ValueError("invalid bounding box")
        device = runtime.fleet.get(device_id)
        if device_id in {"ndw-ev-charging-01", "bc-wildfire-01", "nifc-wfigs-01"}:
            opts = {key: data[key] for key in ("offset", "limit", "snapshot_unix") if data.get(key) is not None}
            if device_id == "nifc-wfigs-01" and "snapshot_id" in data:
                opts["snapshot_id"] = data["snapshot_id"]
            return runtime.fleet.record_reading(device, device.read_bbox(west, south, east, north, **opts))
        return runtime.fleet.record_reading(device, device.read_bbox(west, south, east, north))

    return handler


# ── A place, not a device id ──────────────────────────────────────────────────
# A buyer's model asks for "weather in Berlin" or passes coordinates; it has never
# seen a fleet device id. Such a call used to fall through to the demo-site
# simulator and came back ok:true with invented numbers under a valid signature.
# Now a place resolves to a live relay, or the call is refused and says why. The
# simulators still answer, but only to their own device_id.

#: How far a city relay may be from the asked-for point and still be its weather.
_NEAREST_RELAY_MAX_KM = 75.0

#: Legacy relays that predate the city mesh: om-wx-01 / om-aq-01 default to Berlin.
_LEGACY_PLACES = (
    {"slug": "berlin", "place": "Berlin", "lat": 52.52, "lon": 13.41,
     "aliases": ["berlin", "берлин", "berlín", "柏林", "ベルリン"]},
)

#: What may follow the comma in "City, …" for each city GAIA relays: the country in the
#: common English and Russian spellings, its ISO codes, and for cities in federations the
#: state or province. "Paris, France" is Paris; "Paris, Texas" is not a place GAIA relays
#: and is refused instead of being answered with France's weather under a valid signature.
_US = ("usa", "us", "united states", "united states of america", "america", "сша")
_CA = ("canada", "ca", "can", "канада")
_AU = ("australia", "au", "aus", "австралия")
_CN = ("china", "cn", "chn", "prc", "китай")
_IN = ("india", "in", "ind", "индия")
_ZA = ("south africa", "za", "zaf", "rsa", "юар")
_CITY_QUALIFIERS: dict[str, tuple[str, ...]] = {
    "berlin": ("germany", "de", "deu", "deutschland", "германия"),
    "ottawa": _CA + ("ontario", "on"), "toronto": _CA + ("ontario", "on"),
    "vancouver": _CA + ("british columbia", "bc"),
    "delhi": _IN, "mumbai": _IN + ("maharashtra",),
    "tokyo": ("japan", "jp", "jpn", "япония"),
    "sydney": _AU + ("new south wales", "nsw"), "melbourne": _AU + ("victoria", "vic"),
    "saopaulo": ("brazil", "brasil", "br", "bra", "sp", "бразилия"),
    "lagos": ("nigeria", "ng", "nga", "нигерия"),
    "cairo": ("egypt", "eg", "egy", "египет"),
    "capetown": _ZA, "johannesburg": _ZA,
    "singapore": ("singapore", "sg", "sgp", "сингапур"),
    "dubai": ("uae", "united arab emirates", "ae", "are", "оаэ"),
    "losangeles": _US + ("california", "ca"), "anchorage": _US + ("alaska", "ak"),
    "newyork": _US + ("new york", "ny", "nyc"), "chicago": _US + ("illinois", "il"),
    "miami": _US + ("florida", "fl"),
    "mexicocity": ("mexico", "méxico", "mx", "mex", "cdmx", "мексика"),
    "moscow": ("russia", "ru", "rus", "russian federation", "россия", "рф"),
    "paris": ("france", "fr", "fra", "франция"),
    "reykjavik": ("iceland", "is", "isl", "исландия"),
    "buenosaires": ("argentina", "ar", "arg", "аргентина"),
    "jakarta": ("indonesia", "id", "idn", "индонезия"),
    "nairobi": ("kenya", "ke", "ken", "кения"),
    "london": ("uk", "united kingdom", "gb", "gbr", "england", "britain", "great britain",
               "великобритания", "англия"),
    "madrid": ("spain", "españa", "es", "esp", "испания"),
    "rome": ("italy", "italia", "it", "ita", "италия"),
    "istanbul": ("turkey", "türkiye", "turkiye", "tr", "tur", "турция"),
    "warsaw": ("poland", "polska", "pl", "pol", "польша"),
    "stockholm": ("sweden", "sverige", "se", "swe", "швеция"),
    "athens": ("greece", "gr", "grc", "греция"),
    "seoul": ("south korea", "korea", "republic of korea", "kr", "kor", "корея", "южная корея"),
    "shanghai": _CN, "beijing": _CN,
    "bangkok": ("thailand", "th", "tha", "таиланд"),
    "manila": ("philippines", "ph", "phl", "филиппины"),
    "hongkong": ("hong kong", "hk", "hkg", "sar") + _CN + ("гонконг",),
    "santiago": ("chile", "cl", "chl", "чили"),
    "lima": ("peru", "pe", "per", "перу"),
    "bogota": ("colombia", "co", "col", "колумбия"),
    "casablanca": ("morocco", "ma", "mar", "марокко"),
    "accra": ("ghana", "gh", "gha", "гана"),
    "addisababa": ("ethiopia", "et", "eth", "эфиопия"),
    "auckland": ("new zealand", "nz", "nzl", "новая зеландия"),
    "riyadh": ("saudi arabia", "sa", "sau", "ksa", "саудовская аравия"),
    "telaviv": ("israel", "il", "isr", "израиль"),
    "almaty": ("kazakhstan", "kz", "kaz", "казахстан"),
}


def _norm(name: str) -> str:
    return " ".join(str(name).casefold().split())


def _all_places():
    from gaia.devices.om_mesh import OM_MESH_CITIES

    return (*_LEGACY_PLACES, *OM_MESH_CITIES)


def _place_coordinate(name: str) -> tuple[float, float, str, str] | None:
    """City name → (lat, lon, place, slug), or None when it is no city GAIA relays.

    Matches the slug, the place or any alias in gaia/config/om_mesh_cities.yaml. A
    qualifier after a comma must name that city's country or state, else the whole
    name is refused: a same-named city elsewhere is not a near miss, it is a wrong answer.
    """
    full = _norm(name)
    head, _, rest = name.partition(",")
    qualifiers = [_norm(q) for q in rest.split(",") if q.strip()] if rest else []
    for city in _all_places():
        names = {_norm(n) for n in (city["slug"], city["place"], *city.get("aliases", []))}
        if full in names:
            return float(city["lat"]), float(city["lon"]), str(city["place"]), str(city["slug"])
        if qualifiers and _norm(head) in names:
            allowed = {_norm(q) for q in _CITY_QUALIFIERS.get(str(city["slug"]), ())}
            if any(q in allowed for q in qualifiers):
                return float(city["lat"]), float(city["lon"]), str(city["place"]), str(city["slug"])
            raise ValueError(
                f"{name.strip()[:80]!r} is not a city GAIA relays: {city['place']} is, but not "
                "with that qualifier. Pass latitude and longitude for any other place."
            )
    return None


def _known_places(limit: int = 12) -> str:
    places = [c["place"] for c in _all_places()]
    more = f", … ({len(places)} cities)" if len(places) > limit else ""
    return ", ".join(places[:limit]) + more


def _requested_location(raw: dict[str, Any], gazetteer: Any = None) -> dict[str, Any] | None:
    """latitude+longitude (lat/lon/lng accepted) or city/place/location, else None.

    Returns {lat, lon, requested, place, slug}: `requested` is what the caller sent,
    verbatim, so the answer can show it next to what it was matched to.

    A name is matched against the cities GAIA relays first (their own relays, their own
    history). Anything else — "Kraków", "Paris, Texas" — goes to the GeoNames gazetteer
    when one is loaded, which also refuses an ambiguous name with the candidates rather
    than guessing; then `place_source` is "geonames" and `geonameid` names the match.
    """
    lat = raw.get("latitude", raw.get("lat"))
    lon = raw.get("longitude", raw.get("lon", raw.get("lng")))
    if (lat is None) != (lon is None):
        raise ValueError("latitude and longitude must be supplied together")
    if lat is not None:
        try:
            lat_f, lon_f = float(lat), float(lon)
        except (TypeError, ValueError) as exc:
            raise ValueError("latitude and longitude must be numbers") from exc
        if not (math.isfinite(lat_f) and math.isfinite(lon_f)
                and -90.0 <= lat_f <= 90.0 and -180.0 <= lon_f <= 180.0):
            raise ValueError("latitude must be in [-90, 90] and longitude in [-180, 180]")
        return {"lat": lat_f, "lon": lon_f, "requested": f"{lat_f:.4f},{lon_f:.4f}",
                "place": None, "slug": None}
    for key in ("city", "place", "location"):
        value = raw.get(key)
        if isinstance(value, str) and value.strip():
            try:
                found = _place_coordinate(value)
            except ValueError:
                if gazetteer is None:
                    raise
                found = None  # "Paris, Texas": not ours, but a real place
            if found is None and gazetteer is not None:
                place = gazetteer.require(value)  # GazetteerError is a ValueError
                return {"lat": place.latitude, "lon": place.longitude,
                        "requested": value.strip()[:120], "place": place.label,
                        "slug": None, "place_source": "geonames",
                        "geonameid": place.geonameid}
            if found is None:
                raise ValueError(
                    f"unknown {key} {value.strip()[:60]!r}: pass latitude and longitude, "
                    f"or a city GAIA relays ({_known_places()}), or an exact device_id"
                )
            lat_f, lon_f, place, slug = found
            return {"lat": lat_f, "lon": lon_f, "requested": value.strip()[:120],
                    "place": place, "slug": slug, "place_source": "gaia-relay-list"}
    return None


def _place_source(where: dict[str, Any]) -> dict[str, Any]:
    """Where a named place came from, for the answer's `resolved` block (and GeoNames'
    CC BY attribution when it came from there). Coordinates carry nothing."""
    source = where.get("place_source")
    if source == "geonames":
        from gaia.gazetteer import ATTRIBUTION

        return {"place_source": source, "geonameid": where.get("geonameid"),
                "place_attribution": ATTRIBUTION}
    return {"place_source": source} if source else {}


def _km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(min(1.0, math.sqrt(h)))


def _runs_live(runtime: GatewayRuntime) -> bool:
    """Any live relay registered — not "any Open-Meteo relay", which a live GAIA can lack."""
    from gaia.devices._live_base import LiveDevice

    return any(isinstance(d, LiveDevice) for d in runtime.fleet.devices())


def _weather_read_handler(runtime: GatewayRuntime, sim_default: str = "ws-01"):
    """gaia.weather.read: exact device_id, else the nearest live city relay to a place."""
    from gaia.devices.live_om import OpenMeteoWeather

    def handler(data: dict[str, Any]) -> dict[str, Any]:
        raw = data if isinstance(data, dict) else {}
        device_id = str(raw.get("device_id") or "").strip()
        if device_id:
            return runtime.read(device_id)
        where = _requested_location(raw, getattr(runtime, "gazetteer", None))
        if not _runs_live(runtime):
            if where is not None:
                raise ValueError(
                    "this GAIA runs simulators only, so it has no weather for a real place; "
                    f"device_id={sim_default} reads the demo-site simulator"
                )
            return runtime.read(sim_default)  # sim-only fleet: the sim is all there is
        if where is None:
            raise ValueError(
                "gaia.weather.read needs a place: latitude and longitude, or city "
                "(e.g. \"Tokyo\"), or an exact device_id. The demo-site simulator "
                f"answers only to device_id={sim_default}."
            )
        relays = [d for d in runtime.fleet.devices() if isinstance(d, OpenMeteoWeather)]
        if not relays:
            raise ValueError(
                "this GAIA has no city weather relays to match a place against; pass an "
                "exact device_id from gaia.fleet.status"
            )
        device, km = min(
            ((d, _km(where["lat"], where["lon"], d.latitude, d.longitude)) for d in relays),
            key=lambda pair: pair[1],
        )
        if km > _NEAREST_RELAY_MAX_KM:
            raise ValueError(
                f"no live weather relay within {_NEAREST_RELAY_MAX_KM:.0f} km of "
                f"{where['requested']}; the nearest is {device.device_id} at {km:.0f} km — pass "
                f"device_id={device.device_id} to read it anyway"
            )
        out = runtime.read(device.device_id)
        return {**out, "resolved": {
            "requested": where["requested"], "matched_place": where["place"],
            **_place_source(where),
            "device_id": device.device_id,
            "relay_latitude": device.latitude, "relay_longitude": device.longitude,
            "distance_km": round(km, 1),
        }}

    return handler


def _air_read_handler(runtime: GatewayRuntime, sim_default: str = "aq-01",
                      point_relay: str = "om-aq-01"):
    """gaia.air.read: exact device_id as before, else live air quality at the place.

    A city GAIA relays reads that city's own relay (om-aq-{slug}, its own history for the
    plausibility checks); any other point reads om-aq-01 moved to that coordinate.
    """
    from gaia.devices.live_om import OpenMeteoAirQuality

    geo = _p4_geo_handler(runtime, sim_default)

    def _city_relay(slug: str | None, lat: float, lon: float) -> str | None:
        if not slug:
            return None
        for candidate in (f"om-aq-{slug}", point_relay):
            try:
                device = runtime.fleet.get(candidate)
            except ValueError:
                continue
            anchor = getattr(device, "_default_coordinate", None)
            if isinstance(device, OpenMeteoAirQuality) and anchor and _km(lat, lon, *anchor) < 5.0:
                return candidate
        return None

    def handler(data: dict[str, Any]) -> dict[str, Any]:
        raw = data if isinstance(data, dict) else {}
        if str(raw.get("device_id") or "").strip():
            return geo(raw)
        where = _requested_location(raw, getattr(runtime, "gazetteer", None))
        try:
            runtime.fleet.get(point_relay)
        except ValueError:
            if where is not None:
                raise ValueError(
                    "this GAIA has no live air-quality relay for an arbitrary place; pass an "
                    "exact device_id from gaia.fleet.status"
                    + ("" if _runs_live(runtime) else f" (device_id={sim_default} is the simulator)")
                ) from None
            if _runs_live(runtime):
                raise ValueError("gaia.air.read needs a place or an exact device_id") from None
            return geo(raw)  # sim-only fleet: the sim is all there is
        if where is None:
            raise ValueError(
                "gaia.air.read needs a place: latitude and longitude, or city "
                "(e.g. \"Delhi\"), or an exact device_id. The demo-site simulator "
                f"answers only to device_id={sim_default}."
            )
        own = _city_relay(where["slug"], where["lat"], where["lon"])
        if own is not None:
            out = geo({"device_id": own})
            resolved = {"device_id": own}
        else:
            out = geo({"device_id": point_relay, "latitude": where["lat"], "longitude": where["lon"]})
            resolved = {"device_id": point_relay}
        return {**out, "resolved": {
            "requested": where["requested"], "matched_place": where["place"], **resolved,
            **_place_source(where),
            "latitude": where["lat"], "longitude": where["lon"],
        }}

    return handler


def _fire_read_handler(runtime: GatewayRuntime, default_device: str):
    """Fire SKU: device_id + optional bbox + packetized hotspots (cursor resume)."""

    def handler(data: dict[str, Any]) -> dict[str, Any]:
        from gaia.devices.hotspot_pages import CursorError, clamp_page_size
        from gaia.devices.live_open import (
            FirmsFireHotspot,
            _clamp_collect_total,
            _clamp_grid_deg,
            _parse_bbox,
        )

        device_id = str(data.get("device_id") or default_device)
        device = runtime.fleet.get(device_id)
        if not isinstance(device, FirmsFireHotspot):
            return runtime.read(device_id)

        raw = data if isinstance(data, dict) else {}
        cursor = str(raw.get("cursor") or "").strip() or None
        page_size = (
            clamp_page_size(raw.get("page_size"))
            if raw.get("page_size") is not None
            else None
        )

        # Resume path — no upstream re-fetch; same cursor is idempotent.
        if cursor:
            try:
                return device.read_page_from_cursor(cursor, page_size=page_size)
            except CursorError as exc:
                raise ValueError(str(exc)) from exc

        bbox = _parse_bbox(raw)
        # Collect ceiling for the ranked session (may span many pages).
        # ``max_total`` preferred; ``limit`` kept for back-compat (= collect max).
        # Explicit ``max_total: null`` must still fall back to ``limit``.
        collect_raw = raw.get("max_total")
        if collect_raw is None:
            collect_raw = raw.get("limit")
        collect_max = (
            _clamp_collect_total(collect_raw) if collect_raw is not None else None
        )
        stratified = bool(raw.get("stratified"))
        densify_mode = str(raw.get("densify_mode") or "").strip().lower()
        if densify_mode == "stratified":
            stratified = True
        grid_deg = _clamp_grid_deg(raw.get("grid_deg"))

        # Gate the whole set→read→clear window: handlers run concurrently
        # (asyncio.to_thread), and interleaved set_query would hand buyer A a
        # reading filtered by buyer B's bbox.
        with device.query_gate:
            device.set_query(
                bbox=bbox,
                collect_max=collect_max,
                page_size=page_size,
                limit=None,
                stratified=stratified,
                grid_deg=grid_deg,
            )
            try:
                return runtime.read(device_id)
            finally:
                device.clear_query()

    return handler


def _argo_read_handler(runtime: GatewayRuntime, default_device: str):
    """Argo SKU: global active-float directory or one addressed WMO profile."""

    def handler(data: dict[str, Any]) -> dict[str, Any]:
        from gaia.devices.live_p0 import ArgoFloat

        raw = data if isinstance(data, dict) else {}
        device_id = str(raw.get("device_id") or default_device)
        wmo = str(raw.get("wmo") or "").strip()
        # Friendly virtual address for agents; the canonical input remains
        # {device_id: argo-01, wmo: 690...} and uses one pinned relay key.
        if not wmo and device_id.startswith("argo-wmo-"):
            wmo = device_id.removeprefix("argo-wmo-")
            device_id = default_device
        if device_id != default_device:
            return runtime.read(device_id)
        device = runtime.fleet.get(default_device)
        if not isinstance(device, ArgoFloat) or not wmo:
            return runtime.read(default_device)
        # Keep set → read → clear atomic across concurrent paid invokes.
        with device.query_gate:
            device.set_wmo(wmo)
            try:
                return runtime.read(default_device)
            finally:
                device.clear_wmo()

    return handler


def _gnss_integrity_handler(runtime: GatewayRuntime, default_device: str):
    """GNSS SKU: official network directory or one exact station id."""

    def handler(data: dict[str, Any]) -> dict[str, Any]:
        from gaia.devices.gnss import EurefGnssIntegrity, GaGnssInventory

        raw = data if isinstance(data, dict) else {}
        device_id = str(raw.get("device_id") or default_device)
        station_id = str(raw.get("station_id") or "").strip().upper()
        if not station_id and device_id.startswith("gnss-station:euref:"):
            station_id = device_id.removeprefix("gnss-station:euref:")
            device_id = "gnss-euref-01"
        elif not station_id and device_id.startswith("gnss-station:ga:"):
            station_id = device_id.removeprefix("gnss-station:ga:")
            device_id = "gnss-ga-01"
        device = runtime.fleet.get(device_id)
        if not isinstance(device, (EurefGnssIntegrity, GaGnssInventory)) or not station_id:
            return runtime.read(device_id)
        with device.query_gate:
            device.set_station(station_id)
            try:
                return runtime.read(device_id)
            finally:
                device.clear_station()

    return handler


def _p4_geo_handler(runtime: GatewayRuntime, default_device: str, *, fixed_devices: tuple[str, ...] = ()):
    """P4 network/grid reads: fixed device by default, complete bbox on demand."""

    def handler(data: dict[str, Any]) -> dict[str, Any]:
        from gaia.devices.live_om import OpenMeteoAirQuality
        from gaia.devices.live_p0 import SensorCommunityAir
        from gaia.devices.live_p4 import (
            CamsAirComposition,
            CopernicusSoilWaterIndex,
            NasaImergPrecipitation,
            NasaPowerSolar,
            NoaaNohrscSnow,
            NoaaNsidcSeaIceIndex,
            UsgsWaterQuality,
        )

        raw = data if isinstance(data, dict) else {}
        device_id = str(raw.get("device_id") or default_device)
        device = runtime.fleet.get(device_id)
        keys = ("west", "south", "east", "north")
        if device_id in fixed_devices and any(raw.get(k) is not None for k in (*keys, "latitude", "longitude")):
            raise ValueError(f"{device_id} is a fixed station; select it by device_id alone")
        bbox_fields = [raw.get(k) is not None for k in keys]
        if any(bbox_fields) and not all(bbox_fields):
            raise ValueError("west, south, east and north must be supplied together")
        if not isinstance(device, UsgsWaterQuality) or not all(bbox_fields):
            point_types = (
                OpenMeteoAirQuality, SensorCommunityAir, CamsAirComposition,
                CopernicusSoilWaterIndex, NasaImergPrecipitation,
                NasaPowerSolar, NoaaNohrscSnow, NoaaNsidcSeaIceIndex,
            )
            has_lat = raw.get("latitude") is not None
            has_lon = raw.get("longitude") is not None
            if has_lat != has_lon:
                raise ValueError("latitude and longitude must be supplied together")
            if not isinstance(device, point_types):
                return runtime.read(device_id)
            if not has_lat:
                # The gate here too: a coordinate read elsewhere moves this device's URL,
                # and an ungated plain read in that window fetched the other city's data.
                with device.query_gate:
                    return runtime.read(device_id)
            lat, lon = float(raw["latitude"]), float(raw["longitude"])
            with device.query_gate:
                home_site = device.site
                device.set_coordinate(lat, lon)
                # Its own site per coordinate, so the verifier's history for this reading
                # is readings of THIS point — never another city's (plausibility.py).
                device.site = f"{home_site}@{lat:.4f},{lon:.4f}"
                try:
                    return runtime.read(device_id)
                finally:
                    device.site = home_site
                    device.clear_coordinate()
        bbox = tuple(float(raw[k]) for k in keys)
        limit = int(raw.get("limit") or 10_000)
        with device.query_gate:
            device.set_query(
                bbox=bbox,
                limit=limit,
                parameters=raw.get("parameters"),
                require_all=bool(raw.get("require_all")),
                max_age_hours=float(raw.get("max_age_hours") or 48.0),
            )
            try:
                return runtime.read(device_id)
            finally:
                device.clear_query()

    return handler


def _window_handler(runtime: GatewayRuntime):
    def handler(data: dict[str, Any]) -> dict[str, Any]:
        device_id = str(data.get("device_id") or "ws-01")
        n = int(data.get("n") or 10)
        if not 1 <= n <= 500:
            raise ValueError("n must be in [1, 500]")
        readings = [runtime.read(device_id) for _ in range(n)]
        return {"device_id": device_id, "count": n, "readings": readings}
    return handler


def _verify_handler(runtime: GatewayRuntime):
    def handler(data: dict[str, Any]) -> dict[str, Any]:
        if isinstance(data.get("actuation"), dict):
            # An actuation bundle: the same evaluate() the escrow slot runs, by the plug's
            # pinned key. Stateless — this diagnostic never advances the settlement mark.
            from gaia.actuation import evaluate

            actuator = str((data["actuation"].get("record") or {}).get("actuator_id", ""))
            try:
                pubkey = runtime.fleet.get(actuator).signer.public_key_b64
            except ValueError:
                raise ValueError(f"{actuator!r} is not an actuator of this GAIA") from None
            return evaluate(data, pubkey=pubkey, plausibility=runtime.verifier).to_dict()
        reading = data.get("reading")
        if not isinstance(reading, dict):
            raise ValueError("input must carry a 'reading' object")
        attestation = data.get("attestation") if isinstance(data.get("attestation"), dict) else None
        min_score = data.get("min_verify_score")
        verdict = runtime.verifier.check(
            reading, attestation,
            min_score=float(min_score) if min_score is not None else None,
        )
        return verdict.to_dict()
    return handler


def _status_handler(runtime: GatewayRuntime):
    def handler(data: dict[str, Any]) -> dict[str, Any]:
        return runtime.fleet.status()
    return handler


# ── Spec assembly ─────────────────────────────────────────────────────────────

_READING_OUT = {
    "type": "object",
    "properties": {
        "reading": {"type": "object", "description": "device_id/model/site/seq/ts/values/units"},
        "attestation": {"type": "object", "description": "Ed25519 device signature over the reading canonical"},
    },
}

_DEVICE_IN = {
    "type": "object",
    "properties": {"device_id": {"type": "string", "description": "fleet device id"}},
}

_ARGO_IN = {
    "type": "object",
    "properties": {
        "device_id": {
            "type": "string",
            "description": "relay id (default argo-01; argo-wmo-{WMO} also accepted)",
        },
        "wmo": {
            "type": "string",
            "pattern": "^[0-9]{5,8}$",
            "description": (
                "optional Argo WMO platform number. Omit for the official global "
                "active-float directory; set it for that float's latest profile"
            ),
        },
    },
}

_GNSS_IN = {
    "type": "object",
    "properties": {
        "device_id": {
            "type": "string",
            "description": (
                "relay id gnss-euref-01 or gnss-ga-01; exact virtual ids "
                "gnss-station:euref:{STATION_ID} and gnss-station:ga:{STATION_ID} "
                "are also accepted"
            ),
        },
        "station_id": {
            "type": "string",
            "pattern": "^[A-Za-z0-9]{4}([A-Za-z0-9]{5})?$",
            "description": "optional source station id; omit for the selected network inventory",
        },
    },
}

_P4_GEO_IN = {
    "type": "object",
    "properties": {
        "device_id": {"type": "string", "description": "fleet device id"},
        "latitude": {
            "type": "number", "minimum": -90, "maximum": 90,
            "description": "optional arbitrary source coordinate",
        },
        "longitude": {
            "type": "number", "minimum": -180, "maximum": 180,
            "description": "optional arbitrary source coordinate",
        },
        "west": {"type": "number", "minimum": -180, "maximum": 180},
        "south": {"type": "number", "minimum": -90, "maximum": 90},
        "east": {"type": "number", "minimum": -180, "maximum": 180},
        "north": {"type": "number", "minimum": -90, "maximum": 90},
        "limit": {
            "type": "integer", "minimum": 1, "maximum": 10000,
            "description": "maximum source rows per parameter in a bbox query",
        },
    },
}

_PLACE_PROPS = {
    "latitude": {"type": "number", "minimum": -90, "maximum": 90},
    "longitude": {"type": "number", "minimum": -180, "maximum": 180},
    "city": {
        "type": "string",
        "description": "city name, e.g. Tokyo / Токио / 東京; add the state or country "
                       "after a comma when the name is shared (\"Paris, Texas\"). GAIAs with "
                       "a gazetteer take any populated place (see gaia.place.resolve@v1)",
        # A default so tools that build example calls from defaults (Hephaestus Studio's
        # example chain) send a place: an empty call is refused on a live GAIA.
        "default": "Berlin",
    },
}

# Every way gaia.weather.read / gaia.air.read accept a place, as JSON Schema alternatives
# (`_requested_location` also takes lat/lon/lng and place/location). Declared only on a GAIA
# that runs live relays: there an empty call is refused ("needs a place"), and without the
# rule a hub cannot tell that refusal from a provider miss — it scored every empty probe from
# MCP scanners as a failed read on the modelmarket.dev live tape. On a simulator-only GAIA an
# empty call is served, so it must not be declared incomplete there.
_PLACE_ALTERNATIVES = [
    {"required": ["latitude", "longitude"]},
    {"required": ["lat", "lon"]},
    {"required": ["lat", "lng"]},
    {"required": ["city"]},
    {"required": ["place"]},
    {"required": ["location"]},
    {"required": ["device_id"]},
]


def _place_schema(schema: dict[str, Any], live: bool) -> dict[str, Any]:
    return {**schema, "anyOf": _PLACE_ALTERNATIVES} if live else schema


_WEATHER_IN = {
    "type": "object",
    "properties": {
        **_PLACE_PROPS,
        "device_id": {
            "type": "string",
            "description": "exact relay id; overrides the place (sim ws-01/ws-02 only this way)",
        },
    },
}

_AIR_IN = {
    **_P4_GEO_IN,
    "properties": {
        **_P4_GEO_IN["properties"],
        **_PLACE_PROPS,
        "device_id": {
            "type": "string",
            "description": "exact relay id; overrides the place (sim aq-01 only this way)",
        },
    },
}

_WATER_QUALITY_IN = {
    **_P4_GEO_IN,
    "properties": {
        **_P4_GEO_IN["properties"],
        "limit": {
            "type": "integer", "minimum": 1, "maximum": 10000,
            "description": (
                "USGS OGC page size per parameter; GAIA follows every next link "
                "and refuses a silently truncated station inventory"
            ),
        },
        "parameters": {
            "type": "array",
            "minItems": 1,
            "uniqueItems": True,
            "items": {
                "type": "string",
                "enum": [
                    "water_temperature_c", "ph", "dissolved_oxygen_mg_l",
                    "specific_conductance_us_cm", "00010", "00400", "00300", "00095",
                ],
            },
            "description": "required USGS parameter fields/codes; omitted means all supported",
        },
        "require_all": {
            "type": "boolean",
            "description": "true keeps only stations currently reporting every requested parameter",
        },
        "max_age_hours": {
            "type": "number", "minimum": 1, "maximum": 720, "default": 48,
            "description": "maximum age of a sellable latest observation; stale series are excluded",
        },
    },
}

_FIRE_IN = {
    "type": "object",
    "properties": {
        "device_id": {
            "type": "string",
            "description": "fleet device id (default firms-fire-01)",
        },
        "west": {"type": "number", "description": "optional bbox west (°lon)"},
        "south": {"type": "number", "description": "optional bbox south (°lat)"},
        "east": {"type": "number", "description": "optional bbox east (°lon)"},
        "north": {"type": "number", "description": "optional bbox north (°lat)"},
        "limit": {
            "type": "integer",
            "description": (
                "max hotspots to collect into the session (1–250000; default "
                "GAIA_FIRMS_COLLECT_MAX). Delivered in pages of page_size; use "
                "next_cursor to resume. Alias of max_total."
            ),
        },
        "max_total": {
            "type": "integer",
            "description": "same as limit — max ranked hotspots kept for paging",
        },
        "page_size": {
            "type": "integer",
            "description": "hotspots per packet (1–2000; default 500)",
        },
        "cursor": {
            "type": "string",
            "description": (
                "opaque continuation from previous next_cursor — idempotent retry "
                "safe; no upstream re-fetch"
            ),
        },
        "stratified": {
            "type": "boolean",
            "description": (
                "when true with a bbox, pick top brightest per grid cell before "
                "global top-N (wide-map geographic spread)"
            ),
        },
        "densify_mode": {
            "type": "string",
            "enum": ["brightest", "stratified"],
            "description": "alias for stratified=true when set to stratified",
        },
        "grid_deg": {
            "type": "number",
            "description": "grid cell size in degrees for stratified mode (0.5–30; default 5)",
        },
    },
}

_FIRE_OUT = {
    "type": "object",
    "properties": {
        "reading": {
            "type": "object",
            "description": (
                "device_id/model/site/seq/ts/values/units plus hotspot packet fields: "
                "hotspots[] (this page), hotspot_count, hotspot_total, hotspot_offset, "
                "hotspot_page_size, next_cursor (null when done), fetch_id, truncated"
            ),
        },
        "attestation": {
            "type": "object",
            "description": "Ed25519 device signature over the reading canonical (values hash)",
        },
    },
}

_GNSS_OUT = {
    "type": "object",
    "properties": {
        "reading": {
            "type": "object",
            "description": (
                "Signed network inventory or exact station reading. hotspots[] exposes stable "
                "point_id, coordinates, network, claim_class, state, cause, source_url and "
                "license; availability/latency are included only when the source publishes them."
            ),
        },
        "attestation": {
            "type": "object",
            "description": "Ed25519 relay signature over the reading canonical values hash",
        },
    },
}


def build_spec(runtime: GatewayRuntime, public_url: str | None = None) -> OracleSpec:
    url = public_url or os.environ.get("GAIA_PUBLIC_URL", "http://localhost:9320")
    product = "gaia.gateway"

    def _has(device_id: str) -> bool:
        try:
            runtime.fleet.get(device_id)
            return True
        except ValueError:
            return False

    live = _runs_live(runtime)
    caps = [
        Capability(
            capability_id="gaia.weather.read@v1",
            description="Current weather (temperature, humidity, pressure, wind) at a place: "
                        "pass latitude+longitude or city (e.g. \"Tokyo\"); GAIA reads the "
                        "nearest live Open-Meteo relay within 75 km, or refuses. "
                        "Ed25519-attested. An exact device_id overrides the place: "
                        "om-wx-01, nws-01, Met Éireann met-ie-01, SMHI MetObs "
                        "smhi-wx-*-01 (CC BY 4.0), MET Norway Frost frost-*-01 "
                        "(in-situ, not METAR), DMI dmi-*-01, Singapore NEA "
                        "sg-wx-*-01 (Open Data Licence), HKO hko-wx-*-01 "
                        "(DATA.GOV.HK attribution), AEMET aemet-wx-*-01 (Fuente: AEMET), "
                        "MeteoSwiss ch-wx-*-01 (CC BY 4.0), CWA cwa-wx-*-01 (OGDL 1.0), "
                        "Météo-France mf-wx-*-01 (Etalab OL 2.0), Estonia ee-wx-*-01 "
                        "(CC BY 4.0), Iceland is-wx-*-01 (ODC-By), GeoSphere Austria "
                        "at-wx-*-01 (CC BY 4.0), Lithuania lt-wx-*-01 (CC BY-SA 4.0), "
                        "Latvia lv-wx-*-01 (CC0-1.0), JMA AMeDAS jp-wx-*-01 "
                        "(Public Data License), CHMU cz-wx-*-01 (CC BY 4.0), "
                        "or KMA kr-wx-*-01 "
                        "(Public Nuri Type 1; needs GAIA_KMA_SERVICE_KEY) when live. "
                        "Demo-site simulators ws-01/ws-02 answer only to their device_id "
                        "(and to an empty call on a simulator-only GAIA).",
            handler=_weather_read_handler(runtime, "ws-01"),
            product_id=product, input_schema=_place_schema(_WEATHER_IN, live), output_schema=_READING_OUT,
            price_per_call_usd=0.001, p50_latency_ms=15,
        ),
        Capability(
            capability_id="gaia.air.read@v1",
            description="Current air quality (PM2.5, PM10, US/EU AQI) at a place: pass "
                        "latitude+longitude or city (e.g. \"Delhi\"); GAIA reads live "
                        "Open-Meteo at that point (om-aq-01). Ed25519-attested. An exact "
                        "device_id overrides the place. "
                        "om-aq-01 accepts any latitude/longitude through the commercial or "
                        "self-hosted Open-Meteo licence gate. sc-01 / sc-{slug} accept "
                        "latitude/longitude as a Sensor.Community area query (ODbL — cite; "
                        "empty area → offline; crowd density ≠ global). Also Singapore PSI "
                        "sg-psi-*-01 (Open Data Licence), IRCELINE be-aq-*-01 (CC BY 4.0), "
                        "Hong Kong EPD AQHI hk-aqhi-*-01 (DATA.GOV.HK; health index, not PM2.5), "
                        "GIOŚ pl-aq-*-01 (CC BY 4.0), UBA de-aq-*-01 (dl-de/by-2.0), and "
                        "ČHMÚ cz-aq-*-01 (CC BY 4.0; Czech in-situ PM2.5, not cz-wx-* weather). "
                        "Other device_ids remain fixed. Demo-site simulator aq-01 answers "
                        "only to its device_id (and to an empty call on a simulator-only GAIA).",
            handler=_air_read_handler(runtime, "aq-01"),
            product_id=product, input_schema=_place_schema(_AIR_IN, live), output_schema=_READING_OUT,
            price_per_call_usd=0.001, p50_latency_ms=15,
        ),
        Capability(
            capability_id="gaia.energy.read@v1",
            description="One attested energy-meter reading (V/A/W + monotonic Wh register). "
                        "Sim device_id=em-01 (no public live grid meter yet).",
            handler=_read_handler(runtime, "em-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.001, p50_latency_ms=15,
        ),
    ]
    # Live-only SKUs: only advertised when the relay device is actually registered
    # (GAIA_ENABLE_LIVE=1). Keeps the deterministic test fleet at six caps.
    from gaia.devices.live_alpine import ENERGINET_AREAS

    energinet_ids = tuple(device_id for device_id in ENERGINET_AREAS if _has(device_id))
    if _has("uk-grid-01") or _has("rte-grid-01") or energinet_ids:
        default_grid = next(d for d in ("uk-grid-01", "rte-grid-01", *energinet_ids) if _has(d))
        energinet_description = (
            "Energinet Energi Data Service five-minute CO₂ intensity per Danish price area "
            f"{', '.join(energinet_ids)} (CC BY 4.0; Energinet's own method). " if energinet_ids else "")
        caps.append(Capability(
            capability_id="gaia.grid.read@v1",
            description="Live grid carbon-intensity relay (gCO₂/kWh): UK National Grid ESO "
                        "Carbon Intensity (uk-grid-01) and/or RTE éCO2mix France national "
                        "production-only CO₂ rte-grid-01 (Etalab OL 2.0; excludes "
                        f"imports/lifecycle). {energinet_description}Default "
                        f"device_id={default_grid}. Ed25519-attested.",
            handler=_read_handler(runtime, default_grid),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.001, p50_latency_ms=80,
        ))
    if (
        _has("usgs-quake-01") or _has("emsc-01") or _has("geonet-01")
        or _has("geoshake-01") or _has("ingv-01") or _has("jma-quake-01")
    ):
        default_quake = (
            "usgs-quake-01" if _has("usgs-quake-01")
            else ("emsc-01" if _has("emsc-01") else ("geonet-01" if _has("geonet-01") else ("geoshake-01" if _has("geoshake-01") else ("ingv-01" if _has("ingv-01") else "jma-quake-01"))))
        )
        caps.append(Capability(
            capability_id="gaia.quake.read@v1",
            description="Live earthquake relay — USGS GeoJSON M≥2.5, EMSC FDSN (CC BY 4.0, "
                        "cite EMSC; preliminary), GeoNet NZ, GeoShake (CC BY 4.0), "
                        "INGV Italy FDSN (CC BY 4.0, cite INGV), and/or JMA official "
                        "list.json jma-quake-01 (Public Data License; cite JMA; not p2pquake). Default "
                        f"device_id={default_quake}. Distinct pins; local catalogs do not replace USGS.",
            handler=_read_handler(runtime, default_quake),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=120,
        ))
    from gaia.devices.live import NDBCBuoy, NOAATideStation, OpenMeteoMarine, USGSRiverGauge
    from gaia.devices.live_arso_hydro import ArsoRiverGauge
    from gaia.devices.live_chmi_hydro import ChmiRiverGauge
    from gaia.devices.live_syke import SykeRiverGauge
    from gaia.devices.live_geonet_coastal import GeonetCoastalGauge
    from gaia.devices.live_kartverket_tide import KartverketTideGauge
    from gaia.devices.live_p1 import UhslcTide
    from gaia.devices.live_p2 import EcccHydrometric, SmhiHydrology
    from gaia.devices.live_p5 import AviationMetar, PegelonlineRiver
    from gaia.devices.live_p6 import EaHydrologyRiver, RwsRiver, UsaceReservoir
    from gaia.devices.live_usbr import UsbrRiseReservoir
    from gaia.devices.live_p7 import NrwRiver, SepaRiver
    from gaia.devices.live_p8 import CdipWave, IcosGhg
    from gaia.devices.live_p9 import EhydRiver, HubEauRiver
    from gaia.devices.live_p11 import BafuRiver
    from gaia.devices.live_p12 import GfmFlood, LhmtRiver, OpwRiver
    from gaia.devices.live_p12_flood import VicFlood
    from gaia.devices.live_rtfi import UsgsFloodImpacts
    from gaia.devices.live_water_ext import EaTideGauge, NwsRiverForecast
    from gaia.devices.live_p12_lv import LvgmcRiver

    tide_ids = [
        d.device_id
        for d in runtime.fleet.devices()
        if isinstance(d, (NOAATideStation, UhslcTide, EaTideGauge))
    ]
    tide_sources = []
    if tide_ids:
        tide_sources.append("NOAA CO-OPS (MLLW metres), UHSLC fast-delivery and UK Environment Agency "
                            "measured 15-minute mean (mAOD) where configured")
    geonet_coastal_ids = [d.device_id for d in runtime.fleet.devices() if isinstance(d, GeonetCoastalGauge)]
    if geonet_coastal_ids:
        tide_ids.extend(geonet_coastal_ids)
        tide_sources.append("GeoNet New Zealand (CC BY 3.0 NZ), water height above the local pressure sensor "
                            f"at {', '.join(geonet_coastal_ids)}")
    kartverket_ids = [d.device_id for d in runtime.fleet.devices() if isinstance(d, KartverketTideGauge)]
    if kartverket_ids:
        tide_ids.extend(kartverket_ids)
        tide_sources.append("Kartverket Norwegian coastal observations (CC BY 4.0), water level in metres "
                            f"relative to NN2000 at {', '.join(kartverket_ids)}")
    if tide_ids:
        caps.append(Capability(
            capability_id="gaia.tide.read@v1",
            description=f"Live tide-gauge relays. {'; '.join(tide_sources)}. "
                        f"Default device_id={tide_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, tide_ids[0]),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.001, p50_latency_ms=100,
        ))

    forecast_ids = tuple(
        d.device_id for d in runtime.fleet.devices() if isinstance(d, NwsRiverForecast)
    )
    if forecast_ids:
        caps.append(Capability(
            capability_id="gaia.river.forecast.read@v1",
            description="NOAA/NWS NWPS official river stage forecast. Peak of available upcoming "
                        "forecast samples in the next 72 hours, in metres above the local gage "
                        "datum. Includes issuance and peak valid times. Forecast only. "
                        f"Default device_id={forecast_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, forecast_ids[0], allowed_devices=forecast_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=300,
        ))

    river_ids = [
        d.device_id
        for d in runtime.fleet.devices()
        if isinstance(
            d,
            (
                USGSRiverGauge, EcccHydrometric, SmhiHydrology, PegelonlineRiver,
                EaHydrologyRiver, RwsRiver, SepaRiver, NrwRiver, HubEauRiver, EhydRiver,
                BafuRiver, LhmtRiver, LvgmcRiver, OpwRiver, ChmiRiverGauge, SykeRiverGauge,
            ),
        )
    ]
    arso_ids = [d.device_id for d in runtime.fleet.devices() if isinstance(d, ArsoRiverGauge)]
    river_ids.extend(arso_ids)
    if river_ids:
        chmi_ids = [device_id for device_id in river_ids if device_id.startswith("chmi-river-")]
        chmi_description = ("Czech Hydrometeorological Institute ČHMÚ (CC BY 4.0), preliminary paired stage "
                            f"and discharge at {', '.join(chmi_ids)}. " if chmi_ids else "")
        arso_description = ("Slovenian Environment Agency ARSO, preliminary paired stage and discharge at "
                            f"{', '.join(arso_ids)}. " if arso_ids else "")
        syke_ids = [device_id for device_id in river_ids if device_id.startswith("syke-")]
        syke_description = (
            "Finnish Environment Institute SYKE Hydrologiarajapinta syke-*-01 (CC BY 4.0 — cite Syke; "
            f"daily provisional discharge at {', '.join(syke_ids)}; not a flood warning). "
            if syke_ids else ""
        )
        caps.append(Capability(
            capability_id="gaia.river.read@v1",
            description="Live river-gauge relay — USGS NWIS, ECCC hydrometric (End-use "
                        "Licence + attribution), SMHI hydroobs (CC BY 4.0), WSV "
                        "PEGELONLINE (DL-DE-Zero-2.0), EA Hydrology (OGL v3), "
                        "Rijkswaterstaat (CC0), SEPA KiWIS (OGL, Scotland), "
                        "NRW River Levels (OGL, Wales), Hub'Eau France (Etalab OL 2.0), "
                        "eHYD Austria (CC BY 4.0), BAFU/FOEN Switzerland "
                        "(OGD-CH Open-Use; geodetic water level, not USGS stage), "
                        "Lithuania LHMT lt-hydro-*-01 (CC BY-SA 4.0), Latvia LVGMC "
                        "lv-hydro-*-01 (CC0-1.0), and/or Ireland OPW ie-river-*-01 "
                        f"(CC BY 4.0; stations >41000 excluded). {chmi_description}{arso_description}"
                        f"{syke_description}"
                        "Discharge (m³/s) + stage when the "
                        f"upstream publishes it. Default device_id={river_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, river_ids[0]),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.001, p50_latency_ms=120,
        ))
    reservoir_ids = [
        d.device_id for d in runtime.fleet.devices()
        if isinstance(d, (UsaceReservoir, UsbrRiseReservoir))
    ]
    if reservoir_ids:
        caps.append(Capability(
            capability_id="gaia.reservoir.read@v1",
            description="Live reservoir pool elevation and storage from USACE CWMS and USBR RISE "
                        "(U.S. public domain). Reservoir elev/storage is not a river stage gauge. "
                        f"Select {', '.join(reservoir_ids)}. Default device_id={reservoir_ids[0]}. "
                        "Ed25519-attested.",
            handler=_read_handler(runtime, reservoir_ids[0], allowed_devices=tuple(reservoir_ids)),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.001, p50_latency_ms=180,
        ))
    if _has("epa-uv-01"):
        caps.append(Capability(
            capability_id="gaia.uv.read@v1",
            description="U.S. EPA Envirofacts hourly UV forecast cluster (U.S. public domain). "
                        "Forecast, not an in-situ pyranometer. device_id=epa-uv-01.",
            handler=_read_handler(runtime, "epa-uv-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=500,
        ))
    from gaia.devices.live_fmi_marine import FmiMarine
    from gaia.devices.live_wave_stations import AodnWaveBuoy, IrishWeatherBuoy, METEOSWISS_POLLEN_STATIONS

    marine_ids = [
        d.device_id
        for d in runtime.fleet.devices()
        if isinstance(d, (NDBCBuoy, OpenMeteoMarine, CdipWave, FmiMarine, IrishWeatherBuoy, AodnWaveBuoy))
    ]
    fmi_marine_ids = [d.device_id for d in runtime.fleet.devices() if isinstance(d, FmiMarine)]
    if marine_ids:
        fmi_description = (
            f"FMI measured waves and sea temperature (CC BY 4.0; credit FMI): {', '.join(fmi_marine_ids)}. "
            if fmi_marine_ids else ""
        )
        station_sources = []
        for adapter, description in (
            (IrishWeatherBuoy, "Irish Marine Institute IWBNetwork measured waves and sea temperature"),
            (AodnWaveBuoy, "AODN IMOS Australian measured wave height, peak period and direction"),
        ):
            ids = [d.device_id for d in runtime.fleet.devices() if isinstance(d, adapter)]
            if ids:
                station_sources.append(f"{description} (CC BY 4.0): {', '.join(ids)}. ")
        caps.append(Capability(
            capability_id="gaia.marine.read@v1",
            description="Live marine relay — wave height (m) from NOAA NDBC, Open-Meteo Marine, "
                        "and/or CDIP ERDDAP West Coast buoys (acknowledge CDIP/Scripps/USACE). "
                        f"{fmi_description}{''.join(station_sources)}Default device_id={marine_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, marine_ids[0]),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.001, p50_latency_ms=120,
        ))
    from gaia.devices.live_smhi_ocean import SMHI_OCEAN_PILOTS

    ocean_ids = tuple(device_id for device_id in SMHI_OCEAN_PILOTS if _has(device_id))
    if ocean_ids:
        caps.append(Capability(
            capability_id="gaia.ocean.observations.read@v1",
            description="SMHI measured Swedish coastal ocean observations (CC BY 4.0). "
                        "Available parameters include currents, salinity and dissolved oxygen. "
                        "Readings identify the station, measurement depth and observed time, up to 3h old. "
                        f"Select {', '.join(ocean_ids)}. Default device_id={ocean_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, ocean_ids[0], allowed_devices=ocean_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=350,
        ))
    ghg_ids = [d.device_id for d in runtime.fleet.devices() if isinstance(d, IcosGhg)]
    if ghg_ids:
        caps.append(Capability(
            capability_id="gaia.ghg.read@v1",
            description="Live atmospheric greenhouse-gas relay — ICOS ATC NRT CO₂ mole fraction "
                        f"(CC BY 4.0 — cite ICOS + object PID). Default device_id={ghg_ids[0]}. "
                        "Not PM2.5 / air-quality. Ed25519-attested.",
            handler=_read_handler(runtime, ghg_ids[0]),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=800,
        ))

    if _has("firms-fire-01"):
        caps.append(Capability(
            capability_id="gaia.fire.read@v1",
            description="Live NASA FIRMS VIIRS active-fire relay — attested headline is the "
                        "brightest non-low hotspot; reading.hotspots[] is the top-N cluster "
                        "from the same fetch (map layer). Optional buyer bbox "
                        "(west/south/east/north) + limit/max_total + page_size; resume with "
                        "cursor (idempotent). No client URLs. device_id=firms-fire-01. "
                        "Cite NASA FIRMS. Ed25519-attested.",
            handler=_fire_read_handler(runtime, "firms-fire-01"),
            product_id=product, input_schema=_FIRE_IN, output_schema=_FIRE_OUT,
            price_per_call_usd=0.002, p50_latency_ms=400,
        ))
    if _has("safecast-01"):
        caps.append(Capability(
            capability_id="gaia.radiation.read@v1",
            description="Live Safecast radiation relay — highest recent CPM near the operator "
                        "anchor (CC0). device_id=safecast-01. Ed25519-attested.",
            handler=_read_handler(runtime, "safecast-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=200,
        ))
    if _has("bfs-odl-01"):
        caps.append(Capability(
            capability_id="gaia.radiation.ambient.read@v1",
            description="BfS Gamma ODL validated hourly ambient gamma dose rates at German stations "
                        "(Datenlizenz Deutschland – Namensnennung 2.0). The signed cluster preserves each "
                        "station coordinate and observation time, up to 2h old. Values in nSv/h. "
                        "Device bfs-odl-01. Ed25519-attested.",
            handler=_read_handler(runtime, "bfs-odl-01", allowed_devices=("bfs-odl-01",)),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=500,
        ))
    if _has("cybernews-jam-01"):
        caps.append(Capability(
            capability_id="gaia.jamming.read@v1",
            description="Live relay of ACTIVE/MONITORING records from the curated CyberNews "
                        "GNSS interference registry (CC BY 4.0 — attribution required). This "
                        "is source-attributed threat intelligence, not raw RF sensing or an "
                        "independently confirmed alert. device_id=cybernews-jam-01. "
                        "Ed25519-attested relay envelope.",
            handler=_read_handler(runtime, "cybernews-jam-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=150,
        ))
    if _has("gnss-euref-01") or _has("gnss-ga-01"):
        gnss_default = "gnss-euref-01" if _has("gnss-euref-01") else "gnss-ga-01"
        caps.append(Capability(
            capability_id="gaia.gnss.integrity.read@v1",
            description=(
                "Commercially-approved GNSS station inventories: EUREF EPN (CC BY 4.0) "
                "and Geoscience Australia (CC BY 3.0 AU), plus source-published EPN "
                "data-path availability/latency when present. Omit station_id for a "
                "network inventory; set device_id + station_id for one exact "
                "stations; set station_id (or use gnss-station:euref:{id}) for one exact "
                "station. Derived degradation means observation delivery degraded; cause "
                "is unestablished and this is not independent proof of RF jamming. "
                "EPN Central Bureau CC BY 4.0. Ed25519-attested relay envelope."
            ),
            handler=_gnss_integrity_handler(runtime, gnss_default),
            product_id=product, input_schema=_GNSS_IN, output_schema=_GNSS_OUT,
            price_per_call_usd=0.002, p50_latency_ms=350,
        ))

    if _has("eonet-01"):
        caps.append(Capability(
            capability_id="gaia.events.read@v1",
            description="Live NASA EONET open natural events (wildfire, volcano, storm, …). "
                        "Headline is the highest-scored geolocated event; hotspots[] is the "
                        "open-event cluster. Cite NASA EONET; no NASA endorsement. "
                        "device_id=eonet-01. Ed25519-attested.",
            handler=_read_handler(runtime, "eonet-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=200,
        ))
    if _has("swpc-01") or _has("swpc-solarwind-01") or _has("swpc-xray-01") or _has("donki-01"):
        default_spacewx = (
            "swpc-01" if _has("swpc-01")
            else (
                "swpc-solarwind-01" if _has("swpc-solarwind-01")
                else ("swpc-xray-01" if _has("swpc-xray-01") else "donki-01")
            )
        )
        caps.append(Capability(
            capability_id="gaia.spacewx.read@v1",
            description="Live space-weather relay — NOAA SWPC planetary Kp + OVATION aurora, "
                        "solar-wind / GOES X-ray summaries (U.S. PD), and/or NASA DONKI "
                        "notifications (open data — cite NASA/CCMC). Default "
                        f"device_id={default_spacewx}. Ed25519-attested.",
            handler=_read_handler(runtime, default_spacewx),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=200,
        ))
    if _has("swpc-drap-01"):
        caps.append(Capability(
            capability_id="gaia.hf.absorption.read@v1",
            description="NOAA SWPC D-RAP global model of the highest HF frequency experiencing at least "
                        "1 dB of absorption (MHz). All 8,100 native 2° × 4° cells are signed with the "
                        "model valid time, up to 15 min old. U.S. public domain. "
                        "Device swpc-drap-01. Ed25519-attested.",
            handler=_read_handler(runtime, "swpc-drap-01", allowed_devices=("swpc-drap-01",)),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=250,
        ))
    if _has("glm-01"):
        caps.append(Capability(
            capability_id="gaia.lightning.read@v1",
            description="Live GOES-19/18 GLM lightning flashes from NOAA Open Data Dissemination "
                        "(U.S. public domain — not Blitzortung). device_id=glm-01. "
                        "Ed25519-attested.",
            handler=_read_handler(runtime, "glm-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=400,
        ))
    if _has("nws-alerts-01") or _has("naad-01"):
        default_alerts = "nws-alerts-01" if _has("nws-alerts-01") else "naad-01"
        caps.append(Capability(
            capability_id="gaia.alerts.read@v1",
            description="Live weather/public alerts — NWS CAP (U.S. PD) and/or Canada NAAD "
                        "Atom CAP-CP (cite issuing authority). Empty ≠ all-clear. Default "
                        f"device_id={default_alerts}. Ed25519-attested.",
            handler=_read_handler(runtime, default_alerts),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=250,
        ))
    if _has("argo-01"):
        caps.append(Capability(
            capability_id="gaia.argo.read@v1",
            description="Official GDAC global directory of active Argo floats (last "
                        "transmission within 30 days), or latest near-surface T/S/P for "
                        "a specific WMO via input.wmo. Unrestricted; cite DOI "
                        "10.17882/42182. device_id=argo-01. Ed25519-attested.",
            handler=_argo_read_handler(runtime, "argo-01"),
            product_id=product, input_schema=_ARGO_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=600,
        ))
    if _has("usgs-geomag-01"):
        caps.append(Capability(
            capability_id="gaia.geomag.read@v1",
            description="Live USGS geomagnetic-observatory network total field F (nT): all "
                        "14 official stations, with source coordinates and observation age. "
                        "U.S. public domain — not INTERMAGNET. Default device_id="
                        "usgs-geomag-01 (BOU); select another usgs-geomag-* fleet id. "
                        "Ed25519-attested.",
            handler=_read_handler(runtime, "usgs-geomag-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=200,
        ))
    flood_ids = [
        d.device_id for d in runtime.fleet.devices() if isinstance(d, (VicFlood, GfmFlood, UsgsFloodImpacts))
    ]
    if _has("nws-flood-01") or _has("ea-flood-01") or flood_ids:
        default_flood = (
            "nws-flood-01" if _has("nws-flood-01")
            else ("ea-flood-01" if _has("ea-flood-01") else flood_ids[0])
        )
        caps.append(Capability(
            capability_id="gaia.flood.read@v1",
            description="Live flood products: NWS CAP (U.S. PD), UK Environment "
                        "Agency OGL (England only — not SEPA/NRW), Vigicrues VIC "
                        "vic-*-01 (Etalab OL 2.0; WARNING, not Hub'Eau; empty ≠ all-clear), "
                        "and/or Copernicus GFM gfm-flood-01 (CC BY 4.0; needs "
                        "GAIA_GFM_TOKEN; not GloFAS WMS), and USGS RT-FI usgs-rtfi-01 "
                        "(provisional threshold exceedances at surveyed locations; U.S. PD). "
                        f"Default device_id={default_flood}. Ed25519-attested.",
            handler=_read_handler(runtime, default_flood),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=250,
        ))
    if _has("effis-01"):
        caps.append(Capability(
            capability_id="gaia.effis.read@v1",
            description="Live Copernicus EFFIS current fires (CC BY 4.0 — cite Copernicus "
                        "EMS / JRC). device_id=effis-01. Ed25519-attested.",
            handler=_read_handler(runtime, "effis-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=300,
        ))
    volcano_ids = tuple(device_id for device_id in ("usgs-volcano-01", "geonet-volcano-01") if _has(device_id))
    if volcano_ids:
        volcano_sources = {
            "usgs-volcano-01": "USGS elevated volcanoes (U.S. public domain)",
            "geonet-volcano-01": "GeoNet New Zealand volcanic alert levels, aviation color codes and timestamped camera snapshots (CC BY 3.0 NZ)",
        }
        caps.append(Capability(
            capability_id="gaia.volcano.read@v1",
            description="Live volcanic alert levels. " + ". ".join(
                f"{volcano_sources[device_id]}: {device_id}" for device_id in volcano_ids
            ) + ". Ed25519-attested.",
            handler=_read_handler(runtime, volcano_ids[0]),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=200,
        ))
    if _has("fintraffic-ais-01") or _has("kystverket-ais-01"):
        default_ais = "fintraffic-ais-01" if _has("fintraffic-ais-01") else "kystverket-ais-01"
        caps.append(Capability(
            capability_id="gaia.ais.public.read@v1",
            description="Live public AIS snapshot: Fintraffic Digitraffic (Finnish waters, "
                        "CC BY 4.0) and/or Kystverket via BarentsWatch (Norwegian waters, "
                        "NLOD 2.0). Geography-bound pins — not one Europe blob, not GFW, not "
                        f"own-edge gaia.ais.read@v1. Default device_id={default_ais}.",
            handler=_read_handler(runtime, default_ais),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=400,
        ))
    if _has("nws-tsunami-01") or _has("ptwc-01"):
        default_tsu = "nws-tsunami-01" if _has("nws-tsunami-01") else "ptwc-01"
        caps.append(Capability(
            capability_id="gaia.tsunami.read@v1",
            description="Live tsunami warning product: NWS CAP (U.S.) and/or PTWC Atom "
                        "(Pacific). Not a tide gauge. Empty feed → offline / no debit. "
                        f"Default device_id={default_tsu}. Ed25519-attested.",
            handler=_read_handler(runtime, default_tsu),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=250,
        ))
    if _has("nhc-cyclone-01") or _has("jma-typhoon-01"):
        default_cyclone = "nhc-cyclone-01" if _has("nhc-cyclone-01") else "jma-typhoon-01"
        caps.append(Capability(
            capability_id="gaia.cyclone.read@v1",
            description="Live tropical cyclone relay — NOAA NHC/CPHC CurrentStorms "
                        "(U.S. PD; Atlantic + East Pacific + Central Pacific; not JTWC) "
                        "and/or JMA typhoon jma-typhoon-01 (Public Data License; NW Pacific "
                        "only; cite JMA; not NHC/JTWC). Empty season → offline / no debit. "
                        f"Default device_id={default_cyclone}. Ed25519-attested.",
            handler=_read_handler(runtime, default_cyclone),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=200,
        ))
    aviation_ids = [
        d.device_id for d in runtime.fleet.devices() if isinstance(d, AviationMetar)
    ]
    if aviation_ids:
        caps.append(Capability(
            capability_id="gaia.aviation.read@v1",
            description="Live airport METAR mesh from NOAA Aviation Weather Center (U.S. public "
                        "domain). Click an airport pin for in-situ instruments — not an NWS land "
                        f"ASOS pin, not a TAF. Default device_id={aviation_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, aviation_ids[0]),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.001, p50_latency_ms=150,
        ))
    road_weather_ids = tuple(
        device_id for device_id in ("fintraffic-road-01", "trafikverket-road-01") if _has(device_id)
    )
    if road_weather_ids:
        road_weather_bits = []
        if "fintraffic-road-01" in road_weather_ids:
            road_weather_bits.append("Fintraffic Digitraffic (CC BY 4.0 — credit Fintraffic; Finland only)")
        if "trafikverket-road-01" in road_weather_ids:
            road_weather_bits.append(
                "Trafikverket WeatherMeasurepoint (CC0; Sweden only; needs GAIA_TRAFIKVERKET_API_KEY)"
            )
        caps.append(Capability(
            capability_id="gaia.road.read@v1",
            description="Live roadside weather station clusters: "
                        f"{'; '.join(road_weather_bits)}. Not AIS, not incident notices. "
                        f"Select {', '.join(road_weather_ids)}. Default device_id={road_weather_ids[0]}. "
                        "Ed25519-attested.",
            handler=_read_handler(runtime, road_weather_ids[0], allowed_devices=road_weather_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=300,
        ))
    finnish_road_ids = ("fintraffic-road-announcements-01", "fintraffic-roadworks-01")
    dutch_road_ids = ("ndw-road-srti-01", "ndw-road-closures-01")
    toronto_road_id = "toronto-road-restrictions-01"
    autobahn_road_id = "autobahn-road-warnings-01"
    road_event_ids = tuple(
        device_id for device_id in (*finnish_road_ids, *dutch_road_ids, toronto_road_id, autobahn_road_id)
        if _has(device_id)
    )
    if road_event_ids:
        providers = []
        if any(device_id in road_event_ids for device_id in finnish_road_ids):
            providers.append("Fintraffic Finnish notices and works (CC BY 4.0; credit Fintraffic Digitraffic)")
        if any(device_id in road_event_ids for device_id in dutch_road_ids):
            providers.append("NDW Dutch safety notices and closures (CC0 1.0)")
        if toronto_road_id in road_event_ids:
            providers.append("City of Toronto reported road restrictions and closures (Open Government Licence – Toronto)")
        if autobahn_road_id in road_event_ids:
            providers.append("BASt German Autobahn congestion/incident warnings (GeoNutzV §2; warning ≠ gauge)")
        caps.append(Capability(
            capability_id="gaia.road.events.read@v1",
            description=f"Road notices within published validity, with source geometry. {'; '.join(providers)}. "
                        f"Select {', '.join(road_event_ids)}. Default device_id={road_event_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, road_event_ids[0], allowed_devices=road_event_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=350,
        ))

    from gaia.devices.live_alpine import SlfAvalanche, VarsomAvalanche
    from gaia.devices.live_travel import CbsaBorderWait, CbpBorderWait, FaaAirportStatus, FrFuelPrices

    def _ids_of(*types: type) -> tuple[str, ...]:
        return tuple(d.device_id for d in runtime.fleet.devices() if isinstance(d, types))

    fuel_ids = _ids_of(FrFuelPrices)
    if fuel_ids:
        caps.append(Capability(
            capability_id="gaia.fuel.price.read@v1",
            description="Pump prices in France from the national Prix des carburants feed (DGCCRF, Licence "
                        "Ouverte 2.0): median and lowest price in EUR per litre for diesel, E10 and SP98 among "
                        "stations within 5 km of a city centre, counting prices updated in the last 7 days. "
                        f"Select {', '.join(fuel_ids)}. Default device_id={fuel_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, fuel_ids[0], allowed_devices=fuel_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=400,
        ))
    airport_ids = _ids_of(FaaAirportStatus)
    if airport_ids:
        caps.append(Capability(
            capability_id="gaia.airport.status.read@v1",
            description="FAA National Airspace System status for a major U.S. airport (U.S. Government work): "
                        "ground stop, ground delay, and arrival and departure delay programs now in effect. "
                        "All zero means the FAA lists no program. Not a per-flight delay. "
                        f"Select {', '.join(airport_ids)}. Default device_id={airport_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, airport_ids[0], allowed_devices=airport_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=300,
        ))
    border_ids = _ids_of(CbpBorderWait, CbsaBorderWait)
    if border_ids:
        caps.append(Capability(
            capability_id="gaia.border.wait.read@v1",
            description="Land-border wait times: CBP estimates for traffic entering the United States "
                        "(U.S. Government work; passenger, commercial and pedestrian standard lanes) and "
                        "CBSA estimates for traffic entering Canada (Open Government Licence – Canada; "
                        "Canada-bound travellers and commercial flows only). "
                        f"Select {', '.join(border_ids)}. Default device_id={border_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, border_ids[0], allowed_devices=border_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=400,
        ))
    avalanche_ids = _ids_of(VarsomAvalanche, SlfAvalanche)
    if avalanche_ids:
        caps.append(Capability(
            capability_id="gaia.avalanche.read@v1",
            description="Regional avalanche danger level on the European scale 1 to 5 from the public "
                        "bulletins of NVE Varsom, Norway (NLOD) and WSL SLF, Switzerland (CC BY 4.0), with "
                        "publication and expiry times; 0 means no rating is published. A regional forecast, "
                        f"not a slope assessment. Select {', '.join(avalanche_ids)}. "
                        f"Default device_id={avalanche_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, avalanche_ids[0], allowed_devices=avalanche_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=400,
        ))

    if _has("ukpn-live-faults-01"):
        caps.append(Capability(
            capability_id="gaia.power.outages.read@v1",
            description="UK Power Networks reported electricity supply interruptions in London, the East and "
                        "South East of England (CC BY 4.0). A current snapshot of operator-published incidents. "
                        "Device ukpn-live-faults-01. Ed25519-attested.",
            handler=_read_handler(runtime, "ukpn-live-faults-01", allowed_devices=("ukpn-live-faults-01",)),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=350,
        ))
    if _has("toronto-bikeshare-01"):
        caps.append(Capability(
            capability_id="gaia.bikeshare.read@v1",
            description="Bike Share Toronto public GBFS stations with available bikes and docks "
                        "(Open Government Licence – Toronto). Station coordinates and availability reports "
                        "up to five minutes old. "
                        "Device toronto-bikeshare-01. Ed25519-attested.",
            handler=_read_handler(runtime, "toronto-bikeshare-01", allowed_devices=("toronto-bikeshare-01",)),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=350,
        ))
    if _has("aoml-drifters-01"):
        caps.append(Capability(
            capability_id="gaia.ocean.drifters.read@v1",
            description="NOAA AOML / OSMC real-time drifting buoys (CC0 1.0). Latest positions and measured "
                        "sea-surface temperatures up to six hours old, plus air pressure where published. "
                        "Device aoml-drifters-01. Ed25519-attested.",
            handler=_read_handler(runtime, "aoml-drifters-01", allowed_devices=("aoml-drifters-01",)),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=400,
        ))
    from gaia.devices.live_noaa_airgap import NOAA_AIR_GAP_PILOTS

    air_gap_ids = tuple(device_id for device_id in NOAA_AIR_GAP_PILOTS if _has(device_id))
    if air_gap_ids:
        caps.append(Capability(
            capability_id="gaia.bridge.clearance.read@v1",
            description="NOAA NOS CO-OPS PORTS measured bridge air gap, vertical distance from the water "
                        "surface to the sensor reference (metres, U.S. public domain). Preliminary measurements "
                        "up to 18 minutes old for situational awareness. Consult official navigation sources. "
                        f"Select {', '.join(air_gap_ids)}. Default device_id={air_gap_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, air_gap_ids[0], allowed_devices=air_gap_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=200,
        ))

    if _has("awc-gairmet-01"):
        caps.append(Capability(
            capability_id="gaia.aviation.hazards.read@v1",
            description="NOAA/NWS AWC CONUS G-AIRMET forecast geometry at the next source snapshot "
                        "time. U.S. public domain. Situational awareness; obtain an official flight briefing. "
                        "Ed25519-attested.",
            handler=_read_handler(runtime, "awc-gairmet-01", allowed_devices=("awc-gairmet-01",)),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=300,
        ))
    for capability, device_id, description, regional in (
        ("gaia.ev.charging.read@v1", "ndw-ev-charging-01",
         "NDW DOT-NL public EV charging locations in the Netherlands (CC0 1.0). Available connectors by type and power. Defaults to a Utrecht pilot; use a bounding box up to 4 square degrees and the returned pagination fields for dense areas.", True),
        ("gaia.fire.perimeters.read@v1", "bc-wildfire-01",
         "BC Wildfire Service British Columbia active wildfire locations and available reported fire perimeters (Open Government Licence – British Columbia). Feed updates and perimeter observation dates are distinct. Optional bounding box and pagination.", True),
        ("gaia.fire.incident.read@v1", "nifc-wfigs-01",
         "NIFC WFIGS current wildfire incident locations for the United States (U.S. public domain): published incident points with reported size and containment. Not FIRMS satellite hotspots and not BC Wildfire perimeters. Optional bounding box and pagination.", True),
        ("gaia.storm.reports.read@v1", "noaa-spc-storm-reports-01",
         "NOAA NWS Storm Prediction Center Local Storm Reports, preliminary tornado, hail and wind events in a rolling 24-hour window (U.S. public domain).", False),
        ("gaia.volcanic.ash.read@v1", "noaa-vaac-ash-01",
         "NOAA Washington Volcanic Ash Advisory Center (VAAC) current advisories and observed or forecast ash polygons with altitude and validity (U.S. public domain). Consult official sources for flight decisions.", False),
        ("gaia.fire.hotspots.read@v1", "dea-hotspots-01",
         "Geoscience Australia Digital Earth Australia (DEA) Hotspots satellite thermal detections, including Himawari-9 (CC BY 4.0). Recent observations with bounding box, count and completeness.", True),
    ):
        if not _has(device_id):
            continue
        schema = _REGIONAL_IN if regional else _DEVICE_IN
        if device_id in {"ndw-ev-charging-01", "bc-wildfire-01", "nifc-wfigs-01"}:
            schema = {**schema, "properties": {**schema["properties"],
                "offset": {"type": "integer", "minimum": 0},
                "limit": {"type": "integer", "minimum": 1, "maximum": 500},
                "snapshot_unix": {"type": "number", "description": "Snapshot token returned on the first page"},
            }}
        if device_id == "nifc-wfigs-01":
            schema["properties"]["snapshot_id"] = {
                "type": "string", "pattern": "^[0-9a-f]{64}$",
                "description": "For subsequent pages send the original bbox, snapshot_unix and snapshot_id.",
            }
        caps.append(Capability(
            capability_id=capability,
            description=f"{description} Device {device_id}. Ed25519-attested.",
            handler=_regional_read_handler(runtime, device_id) if regional else
                    _read_handler(runtime, device_id, allowed_devices=(device_id,)),
            product_id=product, input_schema=schema, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=500,
        ))
    pollen_ids = tuple(device_id for code in METEOSWISS_POLLEN_STATIONS
                       if _has(device_id := f"ch-pollen-{code.lower()}"))
    if pollen_ids:
        caps.append(Capability(
            capability_id="gaia.pollen.read@v1",
            description="MeteoSwiss A7 measured Swiss airborne pollen for seven taxa at hourly resolution "
                        f"(CC BY 4.0). Select {', '.join(pollen_ids)}. Ed25519-attested.",
            handler=_read_handler(runtime, pollen_ids[0], allowed_devices=pollen_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.001, p50_latency_ms=300,
        ))
    rail_ids = tuple(device_id for device_id in ("fintraffic-rail-01", "entur-rail-vyg-01") if _has(device_id))
    if rail_ids:
        rail_sources = []
        if "fintraffic-rail-01" in rail_ids:
            rail_sources.append("Fintraffic Digitraffic Finnish rail (CC BY 4.0, credit Fintraffic)")
        if "entur-rail-vyg-01" in rail_ids:
            rail_sources.append("Entur VYG Norwegian train positions up to five minutes old (NLOD, credit Entur)")
        caps.append(Capability(
            capability_id="gaia.rail.read@v1",
            description=f"Live train-location clusters. {'; '.join(rail_sources)}. "
                        f"Select {', '.join(rail_ids)}. Default device_id={rail_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, rail_ids[0], allowed_devices=rail_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=300,
        ))
    if _has("usdm-01"):
        caps.append(Capability(
            capability_id="gaia.drought.read@v1",
            description="Live U.S. Drought Monitor weekly state statistics (open data — attribute "
                        "NDMC / USDA / NOAA / NASA). Classification product — not in-situ soil "
                        "moisture. device_id=usdm-01. Ed25519-attested.",
            handler=_read_handler(runtime, "usdm-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=400,
        ))
    if _has("hms-smoke-01"):
        caps.append(Capability(
            capability_id="gaia.smoke.read@v1",
            description="Live NOAA/NESDIS HMS qualitative smoke polygons (U.S. public domain). "
                        "Light/medium/heavy polygon centroids; not an in-situ PM2.5 sensor. "
                        "Empty pre-analysis product → offline / no debit. device_id=hms-smoke-01.",
            handler=_read_handler(runtime, "hms-smoke-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=250,
        ))
    from gaia.devices.live_eccc_smoke import ECCC_SMOKE_PILOTS

    smoke_forecast_ids = tuple(device_id for device_id in ECCC_SMOKE_PILOTS if _has(device_id))
    if smoke_forecast_ids:
        caps.append(Capability(
            capability_id="gaia.smoke.forecast.read@v1",
            description="Environment and Climate Change Canada (ECCC) RAQDPS FireWork smoke forecast. "
                        "Next-hour modelled near-surface PM2.5 in a wildfire smoke plume, reported in µg/m³ "
                        "with the model run time, forecast validity and 10 km cell coordinate. "
                        f"Select {', '.join(smoke_forecast_ids)}. Default device_id={smoke_forecast_ids[0]}. "
                        "MSC End-use Licence. Ed25519-attested.",
            handler=_read_handler(runtime, smoke_forecast_ids[0], allowed_devices=smoke_forecast_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=450,
        ))
    if _has("usgs-wq-01"):
        caps.append(Capability(
            capability_id="gaia.water_quality.read@v1",
            description="Live USGS monitoring-locations registry joined to latest-continuous "
                        "(public domain): water temperature, pH, dissolved oxygen and specific "
                        "observations. Pass bbox and optional parameters/require_all; GAIA drains "
                        "every OGC page, keeps only fresh qualified stations (48h default; "
                        "max_age_hours is configurable), and "
                        "returns per-parameter approval_status, qualifiers and timestamps. One "
                        "signed row is one station coordinate. device_id=usgs-wq-01.",
            handler=_p4_geo_handler(runtime, "usgs-wq-01"),
            product_id=product, input_schema=_WATER_QUALITY_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=250,
        ))
    groundwater_ids = tuple(
        device_id for device_id in ("usgs-groundwater-01", "hubeau-groundwater-01") if _has(device_id)
    )
    if groundwater_ids:
        caps.append(Capability(
            capability_id="gaia.groundwater.read@v1",
            description="Signed pilot well coordinates and observations no more than 24h old. "
                        "USGS reports depth below local land surface (U.S. public domain). "
                        "Hub'Eau reports raw depth relative to the measuring reference and water "
                        "elevation on the NGF datum (Etalab Open Licence 2.0; credit BRGM / Hub'Eau). "
                        f"Select from {', '.join(groundwater_ids)}; default={groundwater_ids[0]}.",
            handler=_read_handler(runtime, groundwater_ids[0], allowed_devices=groundwater_ids),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=250,
        ))
    if _has("noaa-dart-01"):
        caps.append(Capability(
            capability_id="gaia.dart.read@v1",
            description="All active NOAA/NDBC DART deep-ocean water-column gauges (public domain; "
                        "gross-error checked real-time data). Gauge observation, not a tsunami "
                        "warning. Select a registered dart-* device; default device_id=noaa-dart-01.",
            handler=_read_handler(runtime, "noaa-dart-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=180,
        ))
    if _has("imerg-01"):
        caps.append(Capability(
            capability_id="gaia.precipitation.read@v1",
            description="NASA GPM IMERG Early Run V07 half-hour precipitation grid samples. "
                        "Pass latitude/longitude for any source cell; preliminary near-real-time "
                        "product. Free Earthdata token required. device_id=imerg-01.",
            handler=_p4_geo_handler(runtime, "imerg-01"),
            product_id=product, input_schema=_P4_GEO_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.003, p50_latency_ms=900,
        ))
    if _has("nexrad-status-01"):
        caps.append(Capability(
            capability_id="gaia.radar.status.read@v1",
            description="Live NOAA/NWS NEXRAD WSR-88D station health: one coordinate per "
                        "radar with Level-II latency, calibration correction, transmitter "
                        "power and status. Not reflectivity pixels. device_id=nexrad-status-01.",
            handler=_read_handler(runtime, "nexrad-status-01"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=300,
        ))
    if _has("cams-berlin"):
        caps.append(Capability(
            capability_id="gaia.atmosphere.read@v1",
            description="CAMS-derived aerosol optical depth, dust and pollen at configured "
                        "coordinates via commercially licensed/self-hosted Open-Meteo. One "
                        "signed point per returned source coordinate; arbitrary latitude/longitude "
                        "is accepted. Default device_id=cams-berlin.",
            handler=_p4_geo_handler(runtime, "cams-berlin"),
            product_id=product, input_schema=_P4_GEO_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=220,
        ))
    if _has("radnet-birmingham"):
        caps.append(Capability(
            capability_id="gaia.radnet.read@v1",
            description="All 140 U.S. EPA RadNet monitor coordinates with approved hourly "
                        "dose-equivalent rate and derived R02–R09 gamma channel total. "
                        "Default device_id=radnet-birmingham.",
            handler=_read_handler(runtime, "radnet-birmingham"),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=350,
        ))
    if _has("soil-berlin"):
        caps.append(Capability(
            capability_id="gaia.soil_moisture.read@v1",
            description="Copernicus CLMS global daily Soil Water Index SWI020 (%) at one "
                        "requested coordinate. Free CDSE OAuth client required; arbitrary "
                        "latitude/longitude is accepted. "
                        "Default device_id=soil-berlin.",
            handler=_p4_geo_handler(runtime, "soil-berlin"),
            product_id=product, input_schema=_P4_GEO_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.003, p50_latency_ms=700,
        ))
    if _has("solar-berlin"):
        caps.append(Capability(
            capability_id="gaia.solar.read@v1",
            description="NASA POWER daily all-sky and clear-sky surface irradiation at one "
                        "requested coordinate. The signed reading includes the "
                        "source observation date. Default device_id=solar-berlin.",
            handler=_p4_geo_handler(runtime, "solar-berlin"),
            product_id=product, input_schema=_P4_GEO_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=450,
        ))
    from gaia.devices.live_snotel import UsdaSnotel

    snotel_ids = tuple(d.device_id for d in runtime.fleet.devices() if isinstance(d, UsdaSnotel))
    from gaia.devices.live_alpine import SlfImisSnow

    imis_ids = tuple(d.device_id for d in runtime.fleet.devices() if isinstance(d, SlfImisSnow))
    has_snodas = _has("snow-rainier")
    if has_snodas or snotel_ids or imis_ids:
        snow_default = "snow-rainier" if has_snodas else (*snotel_ids, *imis_ids)[0]
        snow_sources = []
        if has_snodas:
            snow_sources.append("NOAA/NWS NOHRSC assimilated SNODAS snow depth and snow-water "
                                "equivalent at any requested CONUS coordinate on its exact 1-km model cell.")
        if snotel_ids:
            snow_sources.append("USDA NRCS SNOTEL measured hourly depth and snow-water equivalent "
                                f"at fixed Colorado stations {', '.join(snotel_ids)} (U.S. public domain).")
        if imis_ids:
            snow_sources.append("WSL SLF IMIS measured half-hourly snow depth and air temperature at fixed "
                                f"Swiss alpine stations {', '.join(imis_ids)} (CC BY 4.0; unchecked data).")
        caps.append(Capability(
            capability_id="gaia.snow.read@v1",
            description=f"{' '.join(snow_sources)} Default device_id={snow_default}.",
            handler=_p4_geo_handler(runtime, snow_default, fixed_devices=(*snotel_ids, *imis_ids)),
            product_id=product, input_schema=_P4_GEO_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=400,
        ))
    if _has("nsidc-ice-01"):
        caps.append(Capability(
            capability_id="gaia.sea_ice.read@v1",
            description="Current NOAA/NSIDC Sea Ice Index v4 daily 25-km concentration "
                        "cells. Any requested Arctic coordinate is anchored to the sampled "
                        "EPSG:3411 cell centre; "
                        "not for navigation. device_id=nsidc-ice-01.",
            handler=_p4_geo_handler(runtime, "nsidc-ice-01"),
            product_id=product, input_schema=_P4_GEO_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.003, p50_latency_ms=650,
        ))
    if _has("lst-berlin"):
        caps.append(Capability(
            capability_id="gaia.land_temperature.read@v1",
            description="Copernicus Sentinel-3 SLSTR Level-2 1-km land-surface temperature "
                        "and retrieval uncertainty at any requested coordinate; "
                        "CDSE OAuth required. Default device_id=lst-berlin.",
            handler=_p4_geo_handler(runtime, "lst-berlin"),
            product_id=product, input_schema=_P4_GEO_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.003, p50_latency_ms=750,
        ))
    from gaia.devices.live_p3 import AdsbLolTraffic

    adsb_public_ids = [
        d.device_id for d in runtime.fleet.devices() if isinstance(d, AdsbLolTraffic)
    ]
    if adsb_public_ids:
        caps.append(Capability(
            capability_id="gaia.adsb.public.read@v1",
            description="Live ADSB.lol area snapshot (ODbL 1.0 — cite ADSB.lol; share-alike "
                        "applies to a derived public database). Operator-anchored lat/lon. "
                        "Not own-edge gaia.adsb.read@v1, not OpenSky, not ADSBx. Default "
                        f"device_id={adsb_public_ids[0]}. Ed25519-attested.",
            handler=_read_handler(runtime, adsb_public_ids[0]),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=300,
        ))

    from gaia.devices.feeder import FeederDevice

    adsb_ids = [
        d.device_id for d in runtime.fleet.devices()
        if isinstance(d, FeederDevice) and d.kind == "adsb"
    ]
    ais_ids = [
        d.device_id for d in runtime.fleet.devices()
        if isinstance(d, FeederDevice) and d.kind == "ais"
    ]
    iot_ids = [
        d.device_id for d in runtime.fleet.devices()
        if isinstance(d, FeederDevice) and d.kind == "iot"
    ]
    if adsb_ids:
        adsb_feeder = runtime.fleet.get(adsb_ids[0])
        caps.append(Capability(
            capability_id="gaia.adsb.read@v1",
            description="Own-edge ADS-B feeder reading (operator dump1090 push). Offline until "
                        f"ingest. Default device_id={adsb_ids[0]}. Not a third-party aggregator. "
                        "Ed25519-attested.",
            handler=_read_handler(runtime, adsb_ids[0]),
            available_until=adsb_feeder.available_until,
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=20,
        ))
    if ais_ids:
        caps.append(Capability(
            capability_id="gaia.ais.read@v1",
            description="Own-edge AIS feeder reading (operator AIS receiver push). Offline until "
                        f"ingest. Default device_id={ais_ids[0]}. Not a third-party aggregator. "
                        "Ed25519-attested.",
            handler=_read_handler(runtime, ais_ids[0]),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=20,
        ))
    if iot_ids:
        caps.append(Capability(
            capability_id="gaia.iot.read@v1",
            description="Own-edge IoT feeder (Tasmota / TTN / SenML-like T/RH/P/PM2.5). Offline "
                        f"until ingest. Default device_id={iot_ids[0]}. Not a third-party "
                        "aggregator. Ed25519-attested.",
            handler=_read_handler(runtime, iot_ids[0]),
            product_id=product, input_schema=_DEVICE_IN, output_schema=_READING_OUT,
            price_per_call_usd=0.002, p50_latency_ms=20,
        ))

    caps.extend([
        Capability(
            capability_id="gaia.window@v1",
            description="Bundle of N attested readings from one device in a single invoke "
                        "(micro-billing: clears the hub's 1-cent ledger quantum and the "
                        "Pay-on-Verified price floor).",
            handler=_window_handler(runtime),
            product_id=product,
            input_schema={"type": "object", "properties": {
                "device_id": {"type": "string"},
                "n": {"type": "integer", "minimum": 1, "maximum": 500},
            }},
            output_schema={"type": "object", "properties": {
                "device_id": {"type": "string"}, "count": {"type": "integer"},
                "readings": {"type": "array"},
            }},
            price_per_call_usd=0.05, p50_latency_ms=60,
        ),
        Capability(
            capability_id="gaia.verify@v1",
            description="Statistical plausibility verdict over a GAIA reading "
                        "(bounds, z-score, rate, sibling agreement, attestation) — "
                        "the same math the /v1/verify escrow endpoint serves.",
            handler=_verify_handler(runtime),
            product_id=product,
            input_schema={"type": "object", "properties": {
                "reading": {"type": "object"},
                "attestation": {"type": "object"},
                "min_verify_score": {"type": "number", "minimum": 0, "maximum": 1},
            }, "required": ["reading"]},
            output_schema={"type": "object", "properties": {
                "verified": {"type": "boolean"}, "score": {"type": "number"},
                "summary": {"type": "string"}, "checks": {"type": "array"},
            }},
            price_per_call_usd=0.002, p50_latency_ms=5,
        ),
        Capability(
            capability_id="gaia.fleet.status@v1",
            description="Device registry: models, sites, pinned device pubkeys, fault state.",
            handler=_status_handler(runtime),
            product_id=product,
            output_schema={"type": "object", "properties": {
                "devices": {"type": "array"}, "count": {"type": "integer"},
            }},
            price_per_call_usd=0.0, p50_latency_ms=5,
        ),
    ])
    controller = getattr(runtime, "actuation", None)
    if controller is not None and controller.specs:
        from gaia.actuation_capabilities import (
            ACTUATE_IN, ACTUATE_OUT, ACTUATE_PRICE_USD, CONSUMPTION_IN, CONSUMPTION_OUT,
            CONSUMPTION_PRICE_USD, LIST_OUT, OWNER_COMMAND_IN, OWNER_CONSUMPTION_IN,
            actuate_handler, consumption_read_handler, list_handler, owner_command_handler,
            owner_consumption_handler,
        )

        caps.append(Capability(
            capability_id="gaia.actuator.list@v1",
            description="Free. The operator's actuators (metering smart plugs): commands, "
                        "duration limits, cooldown, current relay state, pinned device keys, "
                        "and whether the operator's kill switch is engaged.",
            handler=list_handler(controller),
            product_id=product, output_schema=LIST_OUT,
            price_per_call_usd=0.0, p50_latency_ms=5,
        ))
        caps.append(Capability(
            capability_id="gaia.actuate@v1",
            description="Switch a device and pay only for the measured effect: 'on' for "
                        "duration_s (the plug turns itself off after it) or 'off'. Returns the "
                        "evidence — signed command, attested meter reading before and after, "
                        "effect expected vs observed. No effect: ok:false, nothing charged. "
                        "Invoke with a verify block to hold payment in escrow until GAIA's "
                        "/v1/verify confirms it.",
            handler=actuate_handler(controller),
            product_id=product, input_schema=ACTUATE_IN, output_schema=ACTUATE_OUT,
            price_per_call_usd=ACTUATE_PRICE_USD, p50_latency_ms=1500,
        ))
        store = getattr(runtime, "consumption", None)
        nonces = getattr(runtime, "owner_nonces", None)
        if store is not None and nonces is not None:
            caps.append(Capability(
                capability_id="gaia.owner.command@v1",
                description="Free, for a plug's owner only: switch your own plug 'on' for "
                            "duration_s or 'off', signed with your wallet (EIP-712 OwnerRequest, "
                            "domain GAIA/1/8453; the owner or a delegate named in the operator's "
                            "file). No hub, no payment. Returns the same evidence as gaia.actuate@v1.",
                handler=owner_command_handler(controller, url.rstrip("/"), nonces),
                product_id=product, input_schema=OWNER_COMMAND_IN, output_schema=ACTUATE_OUT,
                price_per_call_usd=0.0, p50_latency_ms=1500,
            ))
            caps.append(Capability(
                capability_id="gaia.owner.consumption@v1",
                description="Free, for a plug's owner only: your plug's consumption in hourly or "
                            "daily buckets (energy, mean and peak power, minutes on), signed by "
                            "the plug's device key. Request signed with your wallet (EIP-712).",
                handler=owner_consumption_handler(controller, store, url.rstrip("/"), nonces),
                product_id=product, input_schema=OWNER_CONSUMPTION_IN, output_schema=CONSUMPTION_OUT,
                price_per_call_usd=0.0, p50_latency_ms=20,
            ))
            if any(spec.consumption_sale for spec in controller.specs.values()):
                caps.append(Capability(
                    capability_id="gaia.consumption.read@v1",
                    description="A plug's consumption statistics — only where its owner put them "
                                "on sale, no finer than the owner allows (hour or day) and no "
                                "further back than the owner's history limit: energy, mean and "
                                "peak power, minutes on, in whole finished UTC hours or days, "
                                "signed by the plug's device key. Switching a real plug is never "
                                "for sale.",
                    handler=consumption_read_handler(controller, store),
                    product_id=product, input_schema=CONSUMPTION_IN, output_schema=CONSUMPTION_OUT,
                    price_per_call_usd=CONSUMPTION_PRICE_USD, p50_latency_ms=20,
                ))

    from gaia.devices.live_imagery import Sentinel2Point

    if any(isinstance(d, Sentinel2Point) for d in runtime.fleet.devices()):
        from gaia.imagery_capabilities import IMAGERY_IN, IMAGERY_OUT, PRICE_USD, imagery_read_handler

        caps.append(Capability(
            capability_id="gaia.imagery.read@v1",
            description="Latest cloud-free Sentinel-2 view of a point on land, Ed25519-"
                        "attested: NDVI (vegetation), NDWI (water), NBR (burn), NDMI "
                        "(moisture) and five surface reflectances, from the newest scene "
                        "whose pixel there is clear (scene classification). Pass latitude+"
                        "longitude or a city; max_age_days 1-120. Contains modified "
                        "Copernicus Sentinel data.",
            handler=imagery_read_handler(runtime),
            product_id=product, input_schema=IMAGERY_IN, output_schema=IMAGERY_OUT,
            price_per_call_usd=PRICE_USD, p50_latency_ms=5000,
        ))

    from gaia.devices.live_power import SmardDayAheadPrice

    power_zones = [d.zone for d in runtime.fleet.devices() if isinstance(d, SmardDayAheadPrice)]
    if power_zones:
        from gaia.power_capabilities import (
            PRICE_READ_IN, PRICE_READ_OUT, WINDOW_IN, WINDOW_OUT,
            price_read_handler, window_handler,
        )

        zones = ", ".join(power_zones)
        caps.append(Capability(
            capability_id="gaia.power.price.read@v1",
            description="Day-ahead electricity price for a European bidding zone, "
                        "Ed25519-attested: EUR/MWh now (15-min interval), min/mean/max and "
                        "negative intervals over the next 24 h. Pass zone (" + zones + "), a "
                        "one-zone country (\"DE\", \"France\") or a city (\"Lyon\"). "
                        "Bundesnetzagentur | SMARD.de · CC BY 4.0. Wholesale, not a tariff.",
            handler=price_read_handler(runtime),
            product_id=product, input_schema=PRICE_READ_IN, output_schema=PRICE_READ_OUT,
            price_per_call_usd=0.001, p50_latency_ms=120,
        ))
        caps.append(Capability(
            capability_id="gaia.power.window@v1",
            description="When is electricity cheapest? The lowest-price contiguous window of "
                        "duration_hours in the published day-ahead horizon of a bidding "
                        "zone, versus starting now, with the wholesale energy cost for "
                        "load_kw. Returns the quarter-hour prices used and their SHA-256 so "
                        "the answer can be recomputed. SMARD.de · CC BY 4.0.",
            handler=window_handler(runtime),
            product_id=product, input_schema=WINDOW_IN, output_schema=WINDOW_OUT,
            price_per_call_usd=0.002, p50_latency_ms=150,
        ))

    gazetteer = getattr(runtime, "gazetteer", None)  # duck-typed runtimes may lack it
    if gazetteer is not None:
        from gaia.place_resolve import PLACE_RESOLVE_IN, PLACE_RESOLVE_OUT, place_resolve_handler

        caps.append(Capability(
            capability_id="gaia.place.resolve@v1",
            description="Free. Place name → one place: \"Kraków\", \"Paris, Texas\", "
                        "\"Toronto, ON\", \"Москва\", \"東京\" (GeoNames, 171k places of "
                        "1,000+ people, country names in 16 languages); an ambiguous name "
                        "returns the candidates instead of a guess. Or latitude+longitude → "
                        "the nearest place. Says which GAIA weather/air reads cover it. "
                        "GeoNames · CC BY 4.0.",
            handler=place_resolve_handler(runtime, gazetteer),
            product_id=product, input_schema=PLACE_RESOLVE_IN, output_schema=PLACE_RESOLVE_OUT,
            price_per_call_usd=0.0, p50_latency_ms=5,
        ))
    for cap in caps:
        if "device_id" in cap.input_schema.get("properties", {}):
            cap.handler = _scope_device_reads(runtime, cap.capability_id, cap.handler)
    return OracleSpec(
        name="GAIA — physical-world oracle gateway",
        product_id=product,
        description="Virtual IoT devices (weather ×2, air quality, energy) plus live "
                    "public-API relays (Open-Meteo, NWS, UK carbon, USGS, NOAA tides/rivers/"
                    "marine, NASA FIRMS/EONET, SWPC, GOES GLM, NWS CAP, Safecast, CyberNews, "
                    "Sensor.Community, CWOP, Argo, MET Norway, USGS geomag, Copernicus EFFIS, "
                    "optional own-edge ADS-B/AIS/IoT feeders, NHC cyclones, public ADS-B) "
                    "sold as signed AIMarket capabilities, with a Metis-envelope statistical "
                    "verifier for Pay-on-Verified escrow.",
        public_url=url,
        categories=["iot", "sensors", "physical-data", "verification", "weather",
                    "air-quality", "energy", "seismic", "tides", "fire", "radiation",
                    "gnss", "traffic", "space-weather", "lightning", "alerts", "ocean",
                    "geomagnetism", "flood", "volcano", "cyclone", "adsb",
                    "aviation", "road", "rail", "drought", "reservoir", "uv", "geocoding",
                    "electricity-prices", "actuation", "satellite-imagery"],
        capabilities=caps,
        signing_key_path=os.environ.get("GAIA_SIGNING_KEY_PATH", "data/gaia_signing_key"),
        version="0.1.0",
        related=["aimarket-hub", "metis", "oracle-family"],
    )
