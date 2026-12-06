"""GAIA FastAPI app — oracle-core surface + verifier + WoT + sim control."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any, Optional

import hmac

from fastapi import FastAPI, Header, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse
from oracle_core import create_app
from oracle_core.app import client_key
from oracle_core.ratelimit import RateLimiter
from pydantic import BaseModel, Field

from gaia import __version__
from gaia.actuation_capabilities import ACTUATE_PRICE_USD
from gaia.capabilities import GatewayRuntime, build_spec
from gaia.devices.base import DeviceOffline
from gaia.middleware import ProviderSignatureMiddleware
from gaia.wot import device_to_td


def _truthy(val: str) -> bool:
    return val.strip().lower() in ("1", "true", "yes", "on")


def production() -> bool:
    """AIFACTORY_PROD set to any true value. It was compared with "1" alone, so "true" ran as a dev box:
    /sim/* mounted and /v1/verify open."""
    return _truthy(os.environ.get("AIFACTORY_PROD", ""))


def sim_control_enabled() -> bool:
    """Whether the /sim/* control plane is mounted.

    Fail-closed in production (AIFACTORY_PROD=1) per the ecosystem convention,
    on otherwise (this is a simulator satellite). An explicit GAIA_SIM_CONTROL
    always wins so a demo can force it on, or a hardened dev box off."""
    explicit = os.environ.get("GAIA_SIM_CONTROL", "").strip()
    if explicit:
        return _truthy(explicit)
    return not production()


def verify_token() -> str:
    """Shared secret required on the ESCROW verify slot, when configured."""
    return os.environ.get("GAIA_VERIFY_TOKEN", "").strip()


def verify_token_required() -> bool:
    """Is an unauthenticated POST /v1/verify refused?

    Yes in production. /v1/verify is not a read-only diagnostic: a passing verdict
    advances the per-device anti-replay high-water (gaia/verifier.py), and every
    reading with a lower seq afterwards comes back "replay rejected" -- which the
    hub's Pay-on-Verified worker settles as a genuine provider failure (refund the
    buyer, record a verify_failed reputation event, feed the slash ladder). An
    endpoint that can do that to every pending settlement in the ecosystem cannot
    be open to the internet, and iot.modelmarket.dev proxies /v1/ with no auth at
    all. Same fail-closed-in-prod convention as /sim/* and /feeder/v1/ingest.
    """
    if production():
        return True   # GAIA_VERIFY_AUTH=0 does not open it in production
    return _truthy(os.environ.get("GAIA_VERIFY_AUTH", ""))

_READ_CAP_BY_TYPE = {
    "WeatherStationSim": "gaia.weather.read@v1",
    "AirQualitySim": "gaia.air.read@v1",
    "EnergyMeterSim": "gaia.energy.read@v1",
    "NWSStation": "gaia.weather.read@v1",
    "OpenSenseMapBox": "gaia.air.read@v1",
    "SensorThingsDatastream": "gaia.air.read@v1",
    "OpenMeteoWeather": "gaia.weather.read@v1",
    "OpenMeteoAirQuality": "gaia.air.read@v1",
    "UKCarbonIntensity": "gaia.grid.read@v1",
    "USGSEarthquake": "gaia.quake.read@v1",
    "NOAATideStation": "gaia.tide.read@v1",
    "EaTideGauge": "gaia.tide.read@v1",
    "GeonetCoastalGauge": "gaia.tide.read@v1",
    "KartverketTideGauge": "gaia.tide.read@v1",
    "NoaaAirGap": "gaia.bridge.clearance.read@v1",
    "NwsRiverForecast": "gaia.river.forecast.read@v1",
    "OpenAQLocation": "gaia.air.read@v1",
    "USGSRiverGauge": "gaia.river.read@v1",
    "ChmiRiverGauge": "gaia.river.read@v1",
    "ArsoRiverGauge": "gaia.river.read@v1",
    "UsgsGroundwater": "gaia.groundwater.read@v1",
    "HubEauGroundwater": "gaia.groundwater.read@v1",
    "NDBCBuoy": "gaia.marine.read@v1",
    "OpenMeteoMarine": "gaia.marine.read@v1",
    "FmiMarine": "gaia.marine.read@v1",
    "IrishWeatherBuoy": "gaia.marine.read@v1",
    "AodnWaveBuoy": "gaia.marine.read@v1",
    "MeteoSwissPollen": "gaia.pollen.read@v1",
    "GeonetVolcano": "gaia.volcano.read@v1",
    "NdwEvCharging": "gaia.ev.charging.read@v1",
    "BcWildfireService": "gaia.fire.perimeters.read@v1",
    "SpcStormReports": "gaia.storm.reports.read@v1",
    "WashingtonVaacAsh": "gaia.volcanic.ash.read@v1",
    "DeaHotspots": "gaia.fire.hotspots.read@v1",
    "SmhiOcean": "gaia.ocean.observations.read@v1",
    "AomlDrifters": "gaia.ocean.drifters.read@v1",
    "UsdaSnotel": "gaia.snow.read@v1",
    "UsgsGeomag": "gaia.geomag.read@v1",
    "EcccHydrometric": "gaia.river.read@v1",
    "SmhiHydrology": "gaia.river.read@v1",
    "FmiWeather": "gaia.weather.read@v1",
    "FintrafficAis": "gaia.ais.public.read@v1",
    "KystverketAis": "gaia.ais.public.read@v1",
    "NwsTsunamiAlerts": "gaia.tsunami.read@v1",
    "PtwcTsunamiAlerts": "gaia.tsunami.read@v1",
    "NhcCyclone": "gaia.cyclone.read@v1",
    "EmscQuake": "gaia.quake.read@v1",
    "EaFloodWarnings": "gaia.flood.read@v1",
    "AdsbLolTraffic": "gaia.adsb.public.read@v1",
    "GeoNetQuake": "gaia.quake.read@v1",
    "NwsFloodAlerts": "gaia.flood.read@v1",
    "UsgsFloodImpacts": "gaia.flood.read@v1",
    "FirmsFireHotspot": "gaia.fire.read@v1",
    "SafecastRadiation": "gaia.radiation.read@v1",
    "BfsGammaOdl": "gaia.radiation.ambient.read@v1",
    "CyberNewsJamming": "gaia.jamming.read@v1",
    "EurefGnssIntegrity": "gaia.gnss.integrity.read@v1",
    "GaGnssInventory": "gaia.gnss.integrity.read@v1",
    "FeederDevice": "gaia.adsb.read@v1",  # overridden per-kind in wot when needed
    # P5
    "PegelonlineRiver": "gaia.river.read@v1",
    "AviationMetar": "gaia.aviation.read@v1",
    "AwcGairmet": "gaia.aviation.hazards.read@v1",
    "DigitrafficRoadWeather": "gaia.road.read@v1",
    "TrafikverketRoadWeather": "gaia.road.read@v1",
    "DigitrafficRoadNotices": "gaia.road.events.read@v1",
    "NdwRoadNotices": "gaia.road.events.read@v1",
    "TorontoRoadRestrictions": "gaia.road.events.read@v1",
    "AutobahnRoadWarnings": "gaia.road.events.read@v1",
    "SykeRiverGauge": "gaia.river.read@v1",
    "ChmiAir": "gaia.air.read@v1",
    "TorontoBikeShare": "gaia.bikeshare.read@v1",
    "UkpnLiveFaults": "gaia.power.outages.read@v1",
    "FrFuelPrices": "gaia.fuel.price.read@v1",
    "FaaAirportStatus": "gaia.airport.status.read@v1",
    "CbpBorderWait": "gaia.border.wait.read@v1",
    "CbsaBorderWait": "gaia.border.wait.read@v1",
    "NifcWfigsIncidents": "gaia.fire.incident.read@v1",
    "VarsomAvalanche": "gaia.avalanche.read@v1",
    "SlfAvalanche": "gaia.avalanche.read@v1",
    "SlfImisSnow": "gaia.snow.read@v1",
    "EnerginetGrid": "gaia.grid.read@v1",
    "DigitrafficRail": "gaia.rail.read@v1",
    "EnturRail": "gaia.rail.read@v1",
    "UsDroughtMonitor": "gaia.drought.read@v1",
    "GeoShakeQuake": "gaia.quake.read@v1",
    "NaadAlerts": "gaia.alerts.read@v1",
    "SwpcSolarWind": "gaia.spacewx.read@v1",
    "SwpcDRap": "gaia.hf.absorption.read@v1",
    "EcccSmokeForecast": "gaia.smoke.forecast.read@v1",
    "SwpcGoesXray": "gaia.spacewx.read@v1",
    "NasaDonki": "gaia.spacewx.read@v1",
    # P6
    "EaHydrologyRiver": "gaia.river.read@v1",
    "RwsRiver": "gaia.river.read@v1",
    "UsaceReservoir": "gaia.reservoir.read@v1",
    "UsbrRiseReservoir": "gaia.reservoir.read@v1",
    "EpaUvIndex": "gaia.uv.read@v1",
    "MetEireannObs": "gaia.weather.read@v1",
    # P7
    "MetNorwayFrost": "gaia.weather.read@v1",
    "DmiMetObs": "gaia.weather.read@v1",
    "SepaRiver": "gaia.river.read@v1",
    "NrwRiver": "gaia.river.read@v1",
    # P8
    "IngvQuake": "gaia.quake.read@v1",
    "CdipWave": "gaia.marine.read@v1",
    "IcosGhg": "gaia.ghg.read@v1",
    # P9
    "HubEauRiver": "gaia.river.read@v1",
    "EhydRiver": "gaia.river.read@v1",
    "SmhiMetObs": "gaia.weather.read@v1",
    # P10
    "SgNeaWeather": "gaia.weather.read@v1",
    "SgNeaPsiAir": "gaia.air.read@v1",
    "HkoWeather": "gaia.weather.read@v1",
    "IrcelineAir": "gaia.air.read@v1",
    "GiosAir": "gaia.air.read@v1",
    "UbaAir": "gaia.air.read@v1",
    # P11
    "AemetWeather": "gaia.weather.read@v1",
    "MeteoSwissWeather": "gaia.weather.read@v1",
    "BafuRiver": "gaia.river.read@v1",
    "CwaWeather": "gaia.weather.read@v1",
    "MeteoFranceWeather": "gaia.weather.read@v1",
    "EstoniaWeather": "gaia.weather.read@v1",
    "IcelandWeather": "gaia.weather.read@v1",
    "HkAqhiAir": "gaia.air.read@v1",
    # P12
    "GeosphereWeather": "gaia.weather.read@v1",
    "LhmtWeather": "gaia.weather.read@v1",
    "LhmtRiver": "gaia.river.read@v1",
    "LvgmcWeather": "gaia.weather.read@v1",
    "LvgmcRiver": "gaia.river.read@v1",
    "VicFlood": "gaia.flood.read@v1",
    "RteGrid": "gaia.grid.read@v1",
    "OpwRiver": "gaia.river.read@v1",
    "JmaAmedasWeather": "gaia.weather.read@v1",
    "JmaQuake": "gaia.quake.read@v1",
    "JmaTyphoon": "gaia.cyclone.read@v1",
    "InmetWeather": "gaia.weather.read@v1",
    "ChmuWeather": "gaia.weather.read@v1",
    "KmaAsosWeather": "gaia.weather.read@v1",
    "GfmFlood": "gaia.flood.read@v1",
    "SmardDayAheadPrice": "gaia.power.price.read@v1",
    "Sentinel2Point": "gaia.imagery.read@v1",
    # A plug's meter reads like any energy meter; switching it is gaia.actuate@v1 (WoT actions).
    "SmartPlugSim": "gaia.energy.read@v1",
    "TasmotaPlug": "gaia.energy.read@v1",
    "ShellyPlug": "gaia.energy.read@v1",
    "HomeAssistantPlug": "gaia.energy.read@v1",
    "OcppCharger": "gaia.energy.read@v1",
}


class VerifyRequest(BaseModel):
    """Metis-compatible verify body (route accepted for compatibility, unused)."""

    input: Any = Field(..., description="Hub-composed audit string, or {reading, attestation}.")
    route: Optional[str] = None
    min_verify_score: Optional[float] = Field(None, ge=0.0, le=1.0)


class FaultRequest(BaseModel):
    device_id: str
    kind: str = Field(..., pattern="^(none|stuck|spike|drift|dropout)$")
    fields: list[str] = Field(default_factory=list)
    magnitude: float = 0.0


class ClockRequest(BaseModel):
    advance_s: float = Field(..., gt=0, le=86_400 * 365)


class FeederIngestRequest(BaseModel):
    device_id: str = Field(..., min_length=3, max_length=64)
    fields: dict[str, float]
    observed_at: Optional[float] = Field(
        None, description="Unix epoch seconds of the observation (default: ingest time)"
    )


def _read_cap_for(device: Any) -> str:
    from gaia.devices.feeder import FeederDevice

    if isinstance(device, FeederDevice):
        return "gaia.adsb.read@v1" if device.kind == "adsb" else "gaia.ais.read@v1"
    return _READ_CAP_BY_TYPE.get(type(device).__name__, "gaia.weather.read@v1")


def build_app(runtime: GatewayRuntime | None = None,
              public_url: str | None = None) -> FastAPI:
    runtime = runtime or GatewayRuntime(
        key_dir=os.environ.get("GAIA_KEY_DIR", "data/devices"),
        tick_s=float(os.environ.get("GAIA_TICK_S", "60")),
    )
    spec = build_spec(runtime, public_url)

    # Per-client limiters for the GAIA-added routes (oracle-core only rate-limits
    # /ai-market/v2/invoke). The verify endpoint runs real (if cheap) work and the
    # trace store is finite, so cap both; sim control gets a tighter bucket.
    verify_limiter = RateLimiter(int(os.environ.get("GAIA_VERIFY_RATE_LIMIT", "120")))
    aux_limiter = RateLimiter(int(os.environ.get("GAIA_AUX_RATE_LIMIT", "240")))
    sim_limiter = RateLimiter(int(os.environ.get("GAIA_SIM_RATE_LIMIT", "30")))
    sim_token = os.environ.get("GAIA_SIM_TOKEN", "").strip()

    def _limit(limiter: RateLimiter, request: Request) -> None:
        if not limiter.allow(client_key(request)):
            raise HTTPException(status_code=429, detail="rate limited")

    def extra(app: FastAPI, proto) -> None:
        app.state.runtime = runtime

        @app.exception_handler(DeviceOffline)
        async def device_offline(request: Request, exc: DeviceOffline) -> JSONResponse:
            # 503 (a provider fault) — the hub maps provider 5xx to 502 and never
            # debits the buyer: an offline sensor costs nothing.
            return JSONResponse(status_code=503, content={"detail": str(exc)})

        @app.get("/health")
        async def health() -> dict[str, Any]:
            return {"status": "ok", "service": "gaia", "version": __version__,
                    "devices": len(runtime.fleet.devices()),
                    "sim_control": sim_control_enabled()}

        @app.get("/debug/memtrace")
        async def memtrace(request: Request,
                           authorization: str | None = Header(default=None)) -> dict[str, Any]:
            """Where memory is still GROWING, for chasing a slow leak.

            Off unless GAIA_MEMTRACE=1 (tracing costs ~1.5-2x on allocation, so it is not something
            to leave on). Gated by its OWN secret, GAIA_MEMTRACE_TOKEN, rather than reusing
            GAIA_VERIFY_TOKEN: that one is unset in production, and setting it to unlock a debug
            endpoint would newly require Authorization on the paid /v1/verify slot and break the
            hub's pay-on-verified calls. Fail-closed without a token — the report names internal
            file paths and line numbers, which is not something to hand to an anonymous caller even
            though it holds no secrets."""
            _limit(aux_limiter, request)
            token = os.environ.get("GAIA_MEMTRACE_TOKEN", "").strip()
            if not token:
                raise HTTPException(
                    status_code=503,
                    detail="memtrace requires GAIA_MEMTRACE_TOKEN to authenticate the caller")
            if not (authorization and hmac.compare_digest(authorization, f"Bearer {token}")):
                raise HTTPException(status_code=401, detail="invalid or missing Authorization")
            import asyncio

            from gaia import memtrace as _memtrace

            # In a thread even though the report is now cheap. Snapshot cost scales with the traced
            # heap, and this endpoint must never be able to stall the event loop on a service that
            # is also answering paid invokes — the first version blocked for over 75 seconds.
            # The runtime is passed in so the census can measure GAIA's OWN containers by
            # name — the only approach that can see a leak made of dicts of scalars, which
            # CPython untracks and gc.get_objects() therefore cannot find.
            return await asyncio.to_thread(_memtrace.report, runtime)

        # ── Verifier (Pay-on-Verified escrow slot) ──────────────────────────

        @app.post("/v1/verify")
        async def verify(
            body: VerifyRequest,
            request: Request,
            authorization: str | None = Header(default=None),
        ) -> dict[str, Any]:
            _limit(verify_limiter, request)
            token = verify_token()
            if token:
                expected = f"Bearer {token}"
                if not (authorization and hmac.compare_digest(authorization, expected)):
                    raise HTTPException(
                        status_code=401, detail="invalid or missing Authorization"
                    )
            elif verify_token_required():
                raise HTTPException(
                    status_code=503,
                    detail="verify requires GAIA_VERIFY_TOKEN",
                )
            return runtime.service.verify(body.input, body.min_verify_score)

        @app.get("/v1/traces/{trace_id}")
        async def trace(trace_id: str, request: Request) -> dict[str, Any]:
            _limit(aux_limiter, request)
            rec = runtime.service.trace(trace_id)
            if rec is None:
                raise HTTPException(status_code=404, detail="Trace not found")
            return rec

        # ── W3C WoT Thing Descriptions ──────────────────────────────────────

        # The catalogue's own prices, not one figure for every device: most reads are
        # $0.002-0.003 and a plug's switch is $0.05, and a TD importer bills what it reads.
        prices = {c.capability_id: float(c.price_per_call_usd or 0.0) for c in spec.capabilities}

        def _td(device: Any) -> dict[str, Any]:
            cap = _read_cap_for(device)
            # The hubs GAIA's price gate names (oracle_core.price_gate, absent in a core
            # older than 0.5): with the gate on, priced forms point at them, since GAIA
            # sells priced calls only through them.
            gate = getattr(app.state, "price_gate", None)
            hubs = list(gate.hubs) if gate is not None and gate.mode != "off" else []
            return device_to_td(device, spec.public_url, cap, prices.get(cap, 0.001),
                                hubs=hubs, product_id=spec.product_id,
                                action_price_usd=prices.get("gaia.actuate@v1", ACTUATE_PRICE_USD))

        @app.get("/wot")
        async def wot_directory(request: Request) -> dict[str, Any]:
            _limit(aux_limiter, request)
            things = [_td(d) for d in runtime.fleet.devices()]
            return {"things": things, "count": len(things)}

        @app.get("/wot/{device_id}")
        async def wot_thing(device_id: str, request: Request) -> dict[str, Any]:
            _limit(aux_limiter, request)
            try:
                device = runtime.fleet.get(device_id)
            except ValueError:
                raise HTTPException(status_code=404, detail="Unknown device") from None
            return _td(device)

        # ── Actuation: public status + evidence, operator kill switch ───────

        def _controller():
            controller = getattr(runtime, "actuation", None)
            if controller is None:
                raise HTTPException(status_code=404,
                                    detail="actuation is not enabled on this GAIA")
            return controller

        def _operator(authorization: str | None) -> None:
            token = os.environ.get("GAIA_ACTUATION_TOKEN", "").strip()
            if not token:
                raise HTTPException(status_code=503,
                                    detail="the kill switch API requires GAIA_ACTUATION_TOKEN")
            if not (authorization and hmac.compare_digest(authorization, f"Bearer {token}")):
                raise HTTPException(status_code=401, detail="invalid or missing Authorization")

        # The owner's page: a plug's owner connects a wallet and switches their own plugs and reads
        # their consumption, each request an EIP-712 signature (gaia.owner.*@v1). Static, same
        # origin as the invoke API, no inline script (the CSP below allows only these two files).
        owner_dir = Path(__file__).resolve().parent / "owner_page"
        owner_csp = {"Content-Security-Policy": "default-src 'self'; script-src 'self'; "
                     "style-src 'self' 'unsafe-inline'; connect-src 'self'; img-src 'self' data:; "
                     "frame-ancestors 'none'; base-uri 'none'; form-action 'none'",
                     "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
                     "Cache-Control": "no-cache"}

        @app.get("/owner", include_in_schema=False)
        @app.get("/owner/", include_in_schema=False)
        async def owner_page() -> FileResponse:
            return FileResponse(owner_dir / "index.html", media_type="text/html; charset=utf-8",
                                headers=owner_csp)

        @app.get("/owner/owner.js", include_in_schema=False)
        async def owner_script() -> FileResponse:
            return FileResponse(owner_dir / "owner.js",
                                media_type="text/javascript; charset=utf-8", headers=owner_csp)

        # OCPP 1.6J: the operator's EV chargers dial in here (gaia/ocpp.py). Only when the actuators file lists
        # one; otherwise the path refuses every connection. Expose it as wss:// only (Basic auth, Profile 1).
        @app.websocket("/ocpp/{cp_id}")
        async def ocpp_socket(websocket: WebSocket, cp_id: str) -> None:
            from gaia.ocpp import SUBPROTOCOL

            controller = getattr(runtime, "actuation", None)
            central = getattr(controller, "ocpp_central", None)
            offered = list(websocket.scope.get("subprotocols") or [])
            if (central is None or SUBPROTOCOL not in offered
                    or not central.authenticate(cp_id, websocket.headers.get("authorization"))):
                await websocket.close(code=1008)  # before accept: the handshake is refused (HTTP 403)
                return
            await websocket.accept(subprotocol=SUBPROTOCOL)
            session = await central.attach(cp_id, websocket.send_text)
            try:
                while True:
                    reply = await central.on_message(session, await websocket.receive_text())
                    if reply is not None:
                        await websocket.send_text(reply)
            except WebSocketDisconnect:
                pass
            finally:
                central.detach(session)

        @app.get("/actuation/v1/status")
        async def actuation_status(request: Request) -> dict[str, Any]:
            _limit(aux_limiter, request)
            return _controller().status()

        @app.get("/actuation/v1/evidence/{command_id}")
        async def actuation_evidence(command_id: str, request: Request) -> dict[str, Any]:
            _limit(aux_limiter, request)
            found = _controller().evidence(command_id)
            if found is None:
                raise HTTPException(status_code=404,
                                    detail="no recent evidence under that command id")
            return found

        @app.post("/actuation/v1/kill")
        async def actuation_kill(request: Request,
                                 authorization: str | None = Header(default=None)) -> dict[str, Any]:
            _limit(sim_limiter, request)
            _operator(authorization)
            import asyncio

            return await asyncio.to_thread(_controller().kill, "operator API")

        @app.post("/actuation/v1/resume")
        async def actuation_resume(request: Request,
                                   authorization: str | None = Header(default=None)) -> dict[str, Any]:
            _limit(sim_limiter, request)
            _operator(authorization)
            return _controller().resume()

        # ── Edge feeder ingest (own dump1090 / AIS) ─────────────────────────

        @app.post("/feeder/v1/ingest")
        async def feeder_ingest(
            body: FeederIngestRequest,
            request: Request,
            authorization: str | None = Header(default=None),
        ) -> dict[str, Any]:
            _limit(aux_limiter, request)
            from gaia.devices.feeder import FeederDevice, feeder_token, ingest

            # A device with a token of its own takes only that one; the shared token then writes
            # only the devices that have none.
            token = feeder_token(body.device_id)
            if not token:
                raise HTTPException(
                    status_code=503,
                    detail="feeder ingest requires GAIA_FEEDER_TOKEN",
                )
            expected = f"Bearer {token}"
            if not (authorization and hmac.compare_digest(authorization, expected)):
                raise HTTPException(status_code=401, detail="invalid or missing Authorization")
            feeders = {
                d.device_id: d
                for d in runtime.fleet.devices()
                if isinstance(d, FeederDevice)
            }
            if not feeders:
                raise HTTPException(
                    status_code=503,
                    detail="no feeder devices registered (set GAIA_FEEDER_ENABLED=1)",
                )
            try:
                rec = ingest(
                    body.device_id,
                    body.fields,
                    observed_at=body.observed_at,
                    allowed_devices=feeders,
                )
            except KeyError as exc:
                raise HTTPException(status_code=404, detail=str(exc)) from None
            except ValueError as exc:
                raise HTTPException(status_code=400, detail=str(exc)) from None
            return {"ok": True, "device_id": rec["device_id"],
                    "observed_at": rec["observed_at"], "fields": rec["fields"]}

        # ── Simulation control ───────────────────────────────────────────────
        # Steerable physics is the point of a SIMULATOR gateway, but these routes
        # mutate the shared runtime (fault-inject, skew time) that also backs the
        # PAID read/verify capabilities — so they are fail-closed in production and
        # optionally shared-secret gated. A real-hardware GAIA sets AIFACTORY_PROD
        # (or GAIA_SIM_CONTROL=0) and they are never mounted.

        def _sim_guard(request: Request, x_sim_token: str | None) -> None:
            _limit(sim_limiter, request)
            if not sim_token:
                raise HTTPException(
                    status_code=503,
                    detail="sim control requires GAIA_SIM_TOKEN",
                )
            if not (x_sim_token and hmac.compare_digest(x_sim_token, sim_token)):
                raise HTTPException(status_code=401, detail="invalid or missing X-Sim-Token")

        if sim_control_enabled():
            @app.post("/sim/fault")
            async def sim_fault(body: FaultRequest, request: Request,
                                x_sim_token: str | None = Header(default=None, alias="X-Sim-Token")) -> dict[str, Any]:
                _sim_guard(request, x_sim_token)
                try:
                    device = runtime.fleet.get(body.device_id)
                except ValueError:
                    raise HTTPException(status_code=404, detail="Unknown device") from None
                if body.kind == "none":
                    device.clear_fault()
                else:
                    device.inject_fault(body.kind, fields=body.fields or None,
                                        magnitude=body.magnitude)
                return {"device_id": body.device_id, "fault": device.fault.kind}

            @app.post("/sim/clock")
            async def sim_clock(body: ClockRequest, request: Request,
                                x_sim_token: str | None = Header(default=None, alias="X-Sim-Token")) -> dict[str, Any]:
                _sim_guard(request, x_sim_token)
                runtime.clock.advance(body.advance_s)
                return {"now": runtime.clock.iso()}

    # Fail closed. The default was "*", which let any page on the internet read a
    # device's readings from a visitor's browser — and, once that visitor held a key,
    # spend their allowance. Both deployments (gaia/docker-compose.yml and
    # docker-compose.everything.yml) already pass a real allowlist, so this only bites a
    # bare `python -m gaia`, where the answer is to name the origin you actually serve.
    # Server-to-server callers (ATLAS, the hub) never send Origin and are unaffected.
    app = create_app(spec, cors_origins=os.environ.get("GAIA_CORS_ORIGINS", ""), extra=extra)
    # Sign invoke responses with the gateway key (hub supply-security handshake).
    app.add_middleware(ProviderSignatureMiddleware, signer=app.state.protocol.signer)
    if getattr(runtime, "actuation", None) is not None:
        # Who is commanding a device: the payer a trusted hub vouched for on this call
        # (the hubs the price gate pins), or nobody. See gaia/payer_identity.py.
        from gaia.payer_identity import PayerIdentityMiddleware, PayerVerifier

        app.state.payer_verifier = PayerVerifier.from_env(spec.public_url)
        app.add_middleware(PayerIdentityMiddleware, verifier=app.state.payer_verifier,
                           capabilities=["gaia.actuate@v1"])
    return app
