"""Statistical plausibility verifier for physical readings.

Deterministic, sub-millisecond, no LLM: physics bounds, robust z-scores
against the device's own recent history, rate-of-change limits, co-located
sibling agreement, stuck-sensor detection, and (for energy) register
monotonicity. Produces a score in [0, 1] plus named checks, which the HTTP
layer wraps into a Metis-compatible ``/v1/verify`` envelope — so the hub's
Pay-on-Verified escrow can point at GAIA exactly as it points at Metis.

Honesty note (also in the docs): thresholds below are calibrated to the GAIA
simulators; a real deployment calibrates per sensor datasheet, and the
verifier should run on an operator SEPARATE from the data seller — a provider
verifying its own goods is a conflict of interest. This module demonstrates
the interface and the math, not a trust topology.
"""

from __future__ import annotations

import statistics
from dataclasses import dataclass, field, replace
from typing import Any

from gaia.attestation import verify_reading
from gaia.fleet import Fleet

# Field physics: hard bounds, jitter floor (allowed step regardless of dt),
# max slope per minute, minimum std used for z-scores (avoids div-by-noise-free),
# and whether the field is continuous enough for stuck detection.
@dataclass(frozen=True)
class FieldPhysics:
    lo: float
    hi: float
    jitter_floor: float
    slope_per_min: float | None
    z_floor: float = 0.1
    stuck_check: bool = False
    monotonic: bool = False
    # z-scores are wrong for legitimately bursty processes (appliance loads,
    # wind gusts) — an honest kettle would be convicted by statistics.
    z_check: bool = True


PHYSICS: dict[str, FieldPhysics] = {
    "temperature_c": FieldPhysics(-60.0, 60.0, 1.0, 0.5, 0.15, stuck_check=True),
    "humidity_pct": FieldPhysics(0.0, 100.0, 6.0, 3.0, 1.0, stuck_check=True),
    "pressure_hpa": FieldPhysics(870.0, 1085.0, 1.5, 0.5, 0.2, stuck_check=True),
    "wind_mps": FieldPhysics(0.0, 75.0, 8.0, None, 0.5, z_check=False),
    "pm2_5_ugm3": FieldPhysics(0.0, 1000.0, 8.0, 6.0, 1.0, stuck_check=True),
    "pm10_ugm3": FieldPhysics(0.0, 2000.0, 14.0, 10.0, 1.5),
    "co2_ppm": FieldPhysics(350.0, 10_000.0, 60.0, 40.0, 10.0, stuck_check=True),
    "voc_index": FieldPhysics(0.0, 500.0, 40.0, None, 5.0),
    "voltage_v": FieldPhysics(180.0, 260.0, 4.0, 3.0, 0.5, stuck_check=True),
    "current_a": FieldPhysics(0.0, 64.0, 6.0, None, 0.05, z_check=False),
    "power_w": FieldPhysics(0.0, 15_000.0, 1500.0, None, 10.0, z_check=False),
    "energy_wh": FieldPhysics(0.0, 1e12, 0.0, None, monotonic=True),
    # A switched socket's relay state (smart plugs, gaia/devices/plug.py): 0 or 1.
    "relay_on": FieldPhysics(0.0, 1.0, 1.0, None, 0.1, z_check=False),
    # Live relays beyond indoor sensors — event / grid / coastal series.
    # z_check off: half-hour grid steps and earthquake events are not OU noise.
    "carbon_intensity_gco2_kwh": FieldPhysics(0.0, 1500.0, 80.0, None, 5.0, z_check=False),
    # Day-ahead exchange prices (SMARD). Bounds are the SDAC harmonised clearing limits
    # with headroom: the floor is -500 EUR/MWh and the cap (4000) rises automatically
    # after a spike, so 10000 leaves room for a crisis without convicting it. Prices jump
    # tenfold between quarter-hours honestly; no rate or z statistics apply.
    "price_eur_mwh": FieldPhysics(-500.0, 10_000.0, 10_500.0, None, 1.0, z_check=False),
    "price_min_24h_eur_mwh": FieldPhysics(-500.0, 10_000.0, 10_500.0, None, 1.0, z_check=False),
    "price_mean_24h_eur_mwh": FieldPhysics(-500.0, 10_000.0, 10_500.0, None, 1.0, z_check=False),
    "price_max_24h_eur_mwh": FieldPhysics(-500.0, 10_000.0, 10_500.0, None, 1.0, z_check=False),
    "negative_intervals_24h": FieldPhysics(0.0, 200.0, 200.0, None, 1.0, z_check=False),
    "interval_start_unix": FieldPhysics(1.6e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "horizon_end_unix": FieldPhysics(1.6e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "resolution_min": FieldPhysics(1.0, 60.0, 60.0, None, 1.0, z_check=False),
    # Sentinel-2 L2A at a point. Indices are bounded ratios; reflectance may dip a little
    # below 0 over dark water where an older processing baseline subtracts its offset,
    # and exceeds 1 only over snow and glint. A pixel's next look can be a different
    # season, so no rate or z statistics apply.
    "ndvi": FieldPhysics(-1.0, 1.0, 2.0, None, 0.05, z_check=False),
    "ndwi": FieldPhysics(-1.0, 1.0, 2.0, None, 0.05, z_check=False),
    "nbr": FieldPhysics(-1.0, 1.0, 2.0, None, 0.05, z_check=False),
    "ndmi": FieldPhysics(-1.0, 1.0, 2.0, None, 0.05, z_check=False),
    "reflectance_green": FieldPhysics(-0.1, 1.6, 2.0, None, 0.01, z_check=False),
    "reflectance_red": FieldPhysics(-0.1, 1.6, 2.0, None, 0.01, z_check=False),
    "reflectance_nir": FieldPhysics(-0.1, 1.6, 2.0, None, 0.01, z_check=False),
    "reflectance_swir16": FieldPhysics(-0.1, 1.6, 2.0, None, 0.01, z_check=False),
    "reflectance_swir22": FieldPhysics(-0.1, 1.6, 2.0, None, 0.01, z_check=False),
    "scene_class": FieldPhysics(0.0, 11.0, 11.0, None, 1.0, z_check=False),
    "scene_cloud_pct": FieldPhysics(0.0, 100.0, 100.0, None, 1.0, z_check=False),
    "observation_unix": FieldPhysics(1.43e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "source_published_unix": FieldPhysics(1.43e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "source_expires_unix": FieldPhysics(1.43e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "forecast_issued_unix": FieldPhysics(1.43e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "forecast_run_unix": FieldPhysics(1.43e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "forecast_valid_unix": FieldPhysics(1.43e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "forecast_stage_m": FieldPhysics(-31.0, 305.0, 336.0, None, 0.0001, z_check=False),
    "forecast_smoke_pm2_5_ugm3": FieldPhysics(0.0, 100_000.0, 100_000.0, None, 0.0001, z_check=False),
    "drap_frequency_mhz": FieldPhysics(0.0, 100.0, 100.0, None, 0.01, z_check=False),
    "water_level_maod": FieldPhysics(-20.0, 20.0, 40.0, None, 0.001, z_check=False),
    "water_level_nn2000_m": FieldPhysics(-20.0, 20.0, 40.0, None, 0.001, z_check=False),
    "coastal_water_height_m": FieldPhysics(0.0, 30.0, 30.0, None, 0.001, z_check=False),
    "air_gap_m": FieldPhysics(0.0, 150.0, 150.0, None, 0.001, z_check=False),
    "air_gap_sigma_m": FieldPhysics(0.0, 150.0, 150.0, None, 0.001, z_check=False),
    "air_gap_outlier_count": FieldPhysics(0.0, 360.0, 360.0, None, 1.0, z_check=False),
    "air_gap_flat_flag": FieldPhysics(0.0, 0.0, 0.0, None, 1.0, z_check=False),
    "air_gap_rate_flag": FieldPhysics(0.0, 0.0, 0.0, None, 1.0, z_check=False),
    "air_gap_limit_flag": FieldPhysics(0.0, 0.0, 0.0, None, 1.0, z_check=False),
    "observation_age_days": FieldPhysics(0.0, 400.0, 400.0, None, 1.0, z_check=False),
    "magnitude": FieldPhysics(0.0, 10.0, 10.0, None, 0.1, z_check=False, stuck_check=False),
    "depth_km": FieldPhysics(-5.0, 800.0, 50.0, None, 1.0, z_check=False),
    "latitude": FieldPhysics(-90.0, 90.0, 180.0, None, 0.01, z_check=False, stuck_check=False),
    "longitude": FieldPhysics(-180.0, 180.0, 360.0, None, 0.01, z_check=False, stuck_check=False),
    "water_level_m": FieldPhysics(-5.0, 20.0, 0.5, 0.15, 0.02, stuck_check=True),
    # Rivers / marine (USGS NWIS, NOAA NDBC, Open-Meteo Marine)
    "discharge_m3s": FieldPhysics(0.0, 200_000.0, 500.0, None, 0.1, z_check=False),
    # USGS gage datum is typically < 50 m; ECCC hydrometric LEVEL can be geodetic.
    "gage_height_m": FieldPhysics(-5.0, 200.0, 0.8, 0.25, 0.02, stuck_check=True),
    "flood_gage_level_m": FieldPhysics(-500.0, 5000.0, 5500.0, None, 0.0001, z_check=False),
    "flood_threshold_m": FieldPhysics(-500.0, 5000.0, 5500.0, None, 0.0001, z_check=False),
    "flood_exceedance_m": FieldPhysics(0.0, 500.0, 500.0, None, 0.0001, z_check=False),
    "wave_height_m": FieldPhysics(0.0, 30.0, 2.0, None, 0.05, z_check=False),
    "wave_direction_deg": FieldPhysics(0.0, 360.0, 360.0, None, 1.0, z_check=False),
    "sst_c": FieldPhysics(-2.0, 40.0, 1.5, 0.5, 0.1, stuck_check=True),
    # Free-to-commercialize event / feeder series (not OU noise).
    "brightness_k": FieldPhysics(200.0, 600.0, 50.0, None, 1.0, z_check=False, stuck_check=False),
    "confidence": FieldPhysics(0.0, 100.0, 100.0, None, 1.0, z_check=False, stuck_check=False),
    "cpm": FieldPhysics(0.0, 1_000_000.0, 500.0, None, 1.0, z_check=False),
    "severity_score": FieldPhysics(0.0, 100.0, 100.0, None, 1.0, z_check=False, stuck_check=False),
    "radius_km": FieldPhysics(0.0, 5_000.0, 100.0, None, 1.0, z_check=False),
    "altitude_m": FieldPhysics(-500.0, 20_000.0, 500.0, None, 10.0, z_check=False),
    "speed_mps": FieldPhysics(0.0, 400.0, 50.0, None, 1.0, z_check=False),
    # Maritime bound, not the AIS encoding range: 102.2 kn is the "or higher"
    # bucket, which in practice only ever means a broken encoder. Relays drop
    # those rather than widening the envelope to admit them.
    "sog_knots": FieldPhysics(0.0, 60.0, 5.0, None, 0.1, z_check=False),
    "cog_deg": FieldPhysics(0.0, 360.0, 360.0, None, 1.0, z_check=False, stuck_check=False),
    # NHC intensity is knots; keep separate from weather wind_mps (75 m/s cap).
    "intensity_kn": FieldPhysics(0.0, 200.0, 20.0, None, 1.0, z_check=False, stuck_check=False),
    # P0/P1 extras — event scores and in-situ geophysics (not OU noise).
    "kp_index": FieldPhysics(0.0, 9.0, 9.0, None, 0.1, z_check=False, stuck_check=False),
    "aurora_pct": FieldPhysics(0.0, 100.0, 100.0, None, 1.0, z_check=False, stuck_check=False),
    "energy_j": FieldPhysics(0.0, 1e-3, 1e-6, None, 0.0, z_check=False, stuck_check=False),
    "energy_fj": FieldPhysics(0.0, 1e9, 1e6, None, 0.0, z_check=False, stuck_check=False),
    "field_nt": FieldPhysics(20_000.0, 70_000.0, 500.0, None, 10.0, z_check=False),
    "salinity_psu": FieldPhysics(0.0, 45.0, 1.0, None, 0.01, z_check=False),
    "current_speed_mps": FieldPhysics(0.0, 20.0, 20.0, None, 0.0001, z_check=False),
    "current_direction_deg": FieldPhysics(0.0, 360.0, 360.0, None, 0.01, z_check=False),
    "measurement_depth_m": FieldPhysics(0.0, 1000.0, 1000.0, None, 0.001, z_check=False),
    "dissolved_oxygen_ml_l": FieldPhysics(0.0, 30.0, 30.0, None, 0.01, z_check=False),
    "rail_position_count": FieldPhysics(0.0, 100_000.0, 100_000.0, None, 1.0, z_check=False),
    "pressure_dbar": FieldPhysics(0.0, 11_000.0, 50.0, None, 0.1, z_check=False),
    "demand_mw": FieldPhysics(0.0, 1_000_000.0, 50_000.0, None, 1.0, z_check=False),
    # UK Daily Air Quality Index: 1 (low) … 10 (very high).
    "air_quality_index": FieldPhysics(
        1.0, 10.0, 9.0, None, 1.0, z_check=False, stuck_check=False
    ),
    "us_aqi": FieldPhysics(0.0, 500.0, 500.0, None, 1.0, z_check=False, stuck_check=False),
    "european_aqi": FieldPhysics(0.0, 500.0, 500.0, None, 1.0, z_check=False, stuck_check=False),
    "water_temperature_c": FieldPhysics(-2.0, 45.0, 2.0, 1.0, 0.1, stuck_check=True),
    "ph": FieldPhysics(0.0, 14.0, 1.0, 0.5, 0.05, stuck_check=True),
    "dissolved_oxygen_mg_l": FieldPhysics(0.0, 25.0, 2.0, 1.0, 0.05, stuck_check=True),
    "specific_conductance_us_cm": FieldPhysics(0.0, 100_000.0, 500.0, None, 1.0, z_check=False),
    "groundwater_depth_m": FieldPhysics(-500.0, 12_000.0, 12_500.0, None, 0.01, z_check=False),
    "groundwater_reference_depth_m": FieldPhysics(-500.0, 12_000.0, 12_500.0, None, 0.01, z_check=False),
    "groundwater_level_ngf_m": FieldPhysics(-500.0, 9_000.0, 9_500.0, None, 0.01, z_check=False),
    "water_column_height_m": FieldPhysics(0.0, 12_000.0, 5.0, None, 0.01, z_check=False),
    "measurement_type": FieldPhysics(1.0, 3.0, 2.0, None, 1.0, z_check=False),
    "precipitation_mm_h": FieldPhysics(0.0, 500.0, 100.0, None, 0.1, z_check=False),
    "radar_latency_s": FieldPhysics(0.0, 86_400.0, 60.0, None, 0.01, z_check=False),
    "reflectivity_calibration_db": FieldPhysics(-20.0, 20.0, 5.0, None, 0.01, z_check=False),
    "transmitter_power_w": FieldPhysics(0.0, 5_000.0, 500.0, None, 1.0, z_check=False),
    "aerosol_optical_depth": FieldPhysics(0.0, 10.0, 1.0, None, 0.01, z_check=False),
    "dust_ugm3": FieldPhysics(0.0, 100_000.0, 500.0, None, 1.0, z_check=False),
    "alder_pollen_grains_m3": FieldPhysics(0.0, 100_000.0, 500.0, None, 1.0, z_check=False),
    "birch_pollen_grains_m3": FieldPhysics(0.0, 100_000.0, 500.0, None, 1.0, z_check=False),
    "grass_pollen_grains_m3": FieldPhysics(0.0, 100_000.0, 500.0, None, 1.0, z_check=False),
    "dose_equivalent_nsv_h": FieldPhysics(0.0, 10_000_000.0, 1_000.0, None, 1.0, z_check=False),
    "gamma_count_total_cpm": FieldPhysics(0.0, 10_000_000.0, 10_000.0, None, 1.0, z_check=False),
    "soil_water_index_pct": FieldPhysics(0.0, 100.0, 20.0, None, 0.1, z_check=False),
    "solar_irradiation_kwh_m2_day": FieldPhysics(0.0, 20.0, 10.0, None, 0.01, z_check=False),
    "clear_sky_irradiation_kwh_m2_day": FieldPhysics(0.0, 20.0, 10.0, None, 0.01, z_check=False),
    "solar_observation_yyyymmdd": FieldPhysics(19810101.0, 21001231.0, 400.0, None, 1.0, z_check=False),
    "snow_depth_cm": FieldPhysics(0.0, 2_000.0, 300.0, None, 0.01, z_check=False),
    "snow_water_equivalent_cm": FieldPhysics(0.0, 1_000.0, 100.0, None, 0.001, z_check=False),
    "snow_observation_yyyymmdd": FieldPhysics(20030930.0, 21001231.0, 400.0, None, 1.0, z_check=False),
    "sea_ice_concentration_pct": FieldPhysics(0.0, 100.0, 50.0, None, 0.1, z_check=False),
    "sea_ice_observation_yyyymmdd": FieldPhysics(19781026.0, 21001231.0, 400.0, None, 1.0, z_check=False),
    "land_surface_temperature_c": FieldPhysics(-100.0, 100.0, 30.0, None, 0.01, z_check=False),
    "land_surface_temperature_uncertainty_k": FieldPhysics(0.0, 50.0, 10.0, None, 0.01, z_check=False),
    # P5
    "dewpoint_c": FieldPhysics(-80.0, 40.0, 2.0, 1.0, 0.1, stuck_check=True),
    "speed_kmh": FieldPhysics(0.0, 350.0, 40.0, None, 0.01, z_check=False),
    "drought_pct": FieldPhysics(0.0, 100.0, 20.0, None, 0.01, z_check=False),
    "solar_wind_kms": FieldPhysics(200.0, 1200.0, 100.0, None, 0.01, z_check=False),
    "bt_nt": FieldPhysics(0.0, 100.0, 10.0, None, 0.01, z_check=False),
    "xray_flux": FieldPhysics(0.0, 1e-3, 1e-4, None, 0.0, z_check=False),
    # P6 reservoirs and forecast UV.
    "pool_elev_m": FieldPhysics(-100.0, 5_000.0, 10.0, None, 0.01, z_check=False),
    "storage_m3": FieldPhysics(0.0, 1e14, 1e8, None, 1.0, z_check=False),
    "uv_index": FieldPhysics(0.0, 30.0, 10.0, None, 0.1, z_check=False),
    "transport_notice_count": FieldPhysics(0.0, 5_000.0, 5_000.0, None, 1.0, z_check=False),
    "power_outage_count": FieldPhysics(0.0, 5_000.0, 5_000.0, None, 1.0, z_check=False),
    "customers_affected": FieldPhysics(0.0, 10_000_000.0, 10_000_000.0, None, 1.0, z_check=False),
    "bikes_available": FieldPhysics(0.0, 10_000.0, 10_000.0, None, 1.0, z_check=False),
    "ebikes_available": FieldPhysics(0.0, 10_000.0, 10_000.0, None, 1.0, z_check=False),
    "docks_available": FieldPhysics(0.0, 10_000.0, 10_000.0, None, 1.0, z_check=False),
    "is_renting": FieldPhysics(0.0, 1.0, 1.0, None, 1.0, z_check=False),
    "is_returning": FieldPhysics(0.0, 1.0, 1.0, None, 1.0, z_check=False),
    "bikeshare_station_count": FieldPhysics(0.0, 5_000.0, 5_000.0, None, 1.0, z_check=False),
    "sea_level_pressure_hpa": FieldPhysics(800.0, 1100.0, 300.0, None, 0.1, z_check=False),
    "rainfall_mm": FieldPhysics(0.0, 1_000.0, 100.0, None, 0.01, z_check=False),
    # Pump prices (EUR per litre) near a city centre
    **{
        f"{stem}{suffix}_eur_l": FieldPhysics(0.3, 5.0, 4.7, None, 0.001, z_check=False)
        for stem in ("diesel", "petrol_e10", "petrol_sp98") for suffix in ("", "_min")
    },
    "fuel_station_count": FieldPhysics(1.0, 100.0, 100.0, None, 1.0, z_check=False),
    # FAA airport programs
    "delay_program_active": FieldPhysics(0.0, 1.0, 1.0, None, 1.0, z_check=False),
    "ground_stop": FieldPhysics(0.0, 1.0, 1.0, None, 1.0, z_check=False),
    **{
        name: FieldPhysics(0.0, 1_440.0, 1_440.0, None, 1.0, z_check=False)
        for name in ("ground_delay_avg_min", "ground_delay_max_min", "arrival_delay_max_min",
                     "departure_delay_max_min", "passenger_delay_min", "commercial_delay_min",
                     "pedestrian_delay_min")
    },
    # CBP land crossings
    "port_open": FieldPhysics(0.0, 1.0, 1.0, None, 1.0, z_check=False),
    **{
        name: FieldPhysics(0.0, 100.0, 100.0, None, 1.0, z_check=False)
        for name in ("passenger_lanes_open", "commercial_lanes_open", "pedestrian_lanes_open")
    },
    # Regional avalanche danger, European scale; 0 = no rating published
    "avalanche_danger_level": FieldPhysics(0.0, 5.0, 5.0, None, 1.0, z_check=False),
    "avalanche_danger_level_tomorrow": FieldPhysics(0.0, 5.0, 5.0, None, 1.0, z_check=False),
    "snapshot_unix": FieldPhysics(1.43e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "source_retrieved_unix": FieldPhysics(1.43e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "ignition_unix": FieldPhysics(1.43e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "perimeter_observation_unix": FieldPhysics(1.43e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "perimeter_published_unix": FieldPhysics(1.43e9, 4.2e9, 1e9, None, 1.0, z_check=False),
    "wave_period_s": FieldPhysics(0.0, 60.0, 60.0, None, 0.01, z_check=False),
    "wave_qc_flag": FieldPhysics(0.0, 1.0, 1.0, None, 1.0, z_check=False),
    "sea_temperature_c": FieldPhysics(-3.0, 45.0, 48.0, None, 0.01, z_check=False),
    "wind_direction_deg": FieldPhysics(0.0, 360.0, 360.0, None, 1.0, z_check=False),
    "volcanic_alert_level": FieldPhysics(0.0, 5.0, 5.0, None, 1.0, z_check=False),
    "coverage_complete": FieldPhysics(0.0, 1.0, 1.0, None, 1.0, z_check=False),
    "inventory_total": FieldPhysics(0.0, 250_000.0, 250_000.0, None, 1.0, z_check=False),
    "page_offset": FieldPhysics(0.0, 250_000.0, 250_000.0, None, 1.0, z_check=False),
    "next_offset": FieldPhysics(-1.0, 250_000.0, 250_001.0, None, 1.0, z_check=False),
    "hotspot_matched": FieldPhysics(0.0, 250_000.0, 250_000.0, None, 1.0, z_check=False),
    "charging_station_count": FieldPhysics(0.0, 250_000.0, 250_000.0, None, 1.0, z_check=False),
    "wildfire_incident_count": FieldPhysics(0.0, 2_000.0, 2_000.0, None, 1.0, z_check=False),
    "percent_contained": FieldPhysics(0.0, 100.0, 100.0, None, 0.1, z_check=False),
    "storm_report_count": FieldPhysics(0.0, 5_000.0, 5_000.0, None, 1.0, z_check=False),
    "ash_shape_count": FieldPhysics(0.0, 5_000.0, 5_000.0, None, 1.0, z_check=False),
    "available_count": FieldPhysics(0.0, 100_000.0, 100_000.0, None, 1.0, z_check=False),
    "connector_count": FieldPhysics(0.0, 100_000.0, 100_000.0, None, 1.0, z_check=False),
    "max_power_kw": FieldPhysics(0.0, 5_000.0, 5_000.0, None, 1.0, z_check=False),
    "area_ha": FieldPhysics(0.0, 100_000_000.0, 100_000_000.0, None, 1.0, z_check=False),
    "perimeter_area_ha": FieldPhysics(0.0, 100_000_000.0, 100_000_000.0, None, 1.0, z_check=False),
    "hail_size_mm": FieldPhysics(0.0, 304.8, 304.8, None, 0.1, z_check=False),
    "base_ft": FieldPhysics(0.0, 80_000.0, 80_000.0, None, 1.0, z_check=False),
    "top_ft": FieldPhysics(0.0, 80_000.0, 80_000.0, None, 1.0, z_check=False),
    "forecast_hour": FieldPhysics(0.0, 24.0, 24.0, None, 0.1, z_check=False),
    "bbox_west_deg": FieldPhysics(-180.0, 180.0, 360.0, None, 0.01, z_check=False),
    "bbox_east_deg": FieldPhysics(-180.0, 180.0, 360.0, None, 0.01, z_check=False),
    "bbox_south_deg": FieldPhysics(-90.0, 90.0, 180.0, None, 0.01, z_check=False),
    "bbox_north_deg": FieldPhysics(-90.0, 90.0, 180.0, None, 0.01, z_check=False),
}
for _taxon in ("alder", "ash", "beech", "birch", "grass", "hazel", "oak"):
    PHYSICS.setdefault(f"{_taxon}_pollen_grains_m3", FieldPhysics(0.0, 100_000.0, 100_000.0, None, 0.01, z_check=False))

# Frequent reads repeat the same half-hour ARSO observation, while consecutive
# AOML cluster headlines can come from buoys in different oceans.
_SOURCE_FIELD_PHYSICS = {
    "arso_hydrometry": {
        name: replace(PHYSICS[name], slope_per_min=None, stuck_check=False, z_check=False)
        for name in ("gage_height_m", "water_temperature_c")
    },
    "noaa_aoml_drifters": {"sst_c": FieldPhysics(-2.5, 40.0, 42.5, None, 0.1, z_check=False)},
    # Frequent reads repeat the same half-hourly IMIS measurement.
    "slf_imis": {
        "temperature_c": replace(PHYSICS["temperature_c"], slope_per_min=None, stuck_check=False, z_check=False),
    },
    "dea_hotspots": {"brightness_k": FieldPhysics(100.0, 1500.0, 1400.0, None, 0.1, z_check=False)},
    "noaa_spc_storm_reports": {"wind_mps": FieldPhysics(0.0, 135.0, 135.0, None, 0.1, z_check=False)},
    # An EV charger (gaia/devices/ocpp_charger.py): up to 63 A on three phases, and its power steps from 0 to the
    # car's full draw within seconds of a start.
    "ocpp_evse": {"power_w": FieldPhysics(0.0, 43_500.0, 43_500.0, None, 10.0, z_check=False)},
}

# Hard checks disqualify their field outright: physics violations (bounds,
# register rollback) and the dead-sensor signature (a continuous field frozen
# to 4 decimals) are not statistical judgement calls.
_HARD_FAMILIES = ("bounds", "monotonic", "stuck", "schema")

#: One 16 A socket at 230 V: the most a plug's register can gain per hour.
_SOCKET_MAX_W = 3680.0
#: What an open relay may still meter (the plug's own electronics, sensor offset).
_RELAY_OFF_MAX_W = 25.0

# Sibling agreement tolerances — only fields where two co-located same-model
# sensors genuinely measure one shared truth.
SIBLING_TOLERANCE: dict[str, float] = {
    "temperature_c": 3.0,
    "humidity_pct": 12.0,
    "pressure_hpa": 2.5,
    "wind_mps": 6.0,
}

_Z_LIMIT = 5.0
_Z_MIN_HISTORY = 24
_Z_WINDOW = 64
_STUCK_RUN = 6
_SIBLING_MAX_AGE_S = 600.0


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"name": self.name, "ok": self.ok, "detail": self.detail}


@dataclass
class Verdict:
    verified: bool
    score: float
    checks: list[Check] = field(default_factory=list)
    summary: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "verified": self.verified,
            "score": self.score,
            "summary": self.summary,
            "checks": [c.to_dict() for c in self.checks],
        }


def _parse_ts(iso: str) -> float:
    import calendar
    import time as _time
    try:
        return calendar.timegm(_time.strptime(iso, "%Y-%m-%dT%H:%M:%SZ"))
    except (ValueError, TypeError):
        return 0.0


class PlausibilityVerifier:
    def __init__(self, fleet: Fleet, threshold: float = 0.7):
        self.fleet = fleet
        self.threshold = threshold

    # ── Entry point ─────────────────────────────────────────────────────────

    def check(self, reading: dict[str, Any], attestation: dict[str, Any] | None = None,
              min_score: float | None = None, *, require_attestation: bool = True) -> Verdict:
        threshold = self.threshold if min_score is None else min_score
        checks: list[Check] = []

        device_id = str(reading.get("device_id", ""))
        try:
            device = self.fleet.get(device_id)
        except ValueError:
            return Verdict(False, 0.0, [Check("known_device", False, f"unknown device {device_id!r}")],
                           f"unknown device {device_id!r}")
        checks.append(Check("known_device", True, device.model))

        # Identity is decisive and FAIL-CLOSED. spec §4.3: every reading MUST carry a
        # device attestation. A missing attestation is not "unverified, score the
        # numbers" — it is a hard failure, exactly like a bad one: plausible numbers
        # from an unproven sensor are worth nothing, and omitting the field must never
        # be cheaper than forging it. require_attestation=False is reserved for callers
        # that verify identity out-of-band (there are none on the escrow path).
        if require_attestation and not isinstance(attestation, dict):
            checks.append(Check("device_attestation", False,
                                "no device attestation supplied (spec §4.3: every reading MUST carry one)"))
            return Verdict(False, 0.0, checks, "missing device attestation")
        if isinstance(attestation, dict):
            ok = verify_reading(reading, attestation, expected_pubkey=device.signer.public_key_b64)
            checks.append(Check("device_attestation", ok,
                                "signature verifies against the fleet-pinned device key" if ok
                                else "attestation does not verify against the pinned device key"))
            if not ok:
                return Verdict(False, 0.0, checks, "attestation failure")

        values = reading.get("values") or {}
        history = self._prior_history(device_id, reading)
        prev = history[-1] if history else None
        profile = getattr(device, "physics_profile", None) or getattr(device, "policy_id", None)
        source_physics = _SOURCE_FIELD_PHYSICS.get(profile, {})

        for fname, value in values.items():
            phys = source_physics.get(fname, PHYSICS.get(fname))
            if phys is None:
                checks.append(Check(f"schema:{fname}", False, "field not in physics table"))
                continue
            if not isinstance(value, (int, float)):
                checks.append(Check(f"schema:{fname}", False, "non-numeric value"))
                continue
            checks.append(self._bounds(fname, float(value), phys))
            if phys.monotonic and prev is not None:
                checks.append(self._monotonic(fname, float(value), prev))
                continue  # a register has no meaningful z/rate/jitter stats
            z = self._zscore(fname, float(value), phys, history)
            if z is not None:
                checks.append(z)
            r = self._rate(fname, float(value), phys, prev, reading)
            if r is not None:
                checks.append(r)
            if phys.stuck_check:
                s = self._stuck(fname, float(value), history)
                if s is not None:
                    checks.append(s)

        sib = self._siblings(device_id, values, reading)
        checks.extend(sib)

        checks.extend(self._electrical_consistency(
            values, prev, reading, max_power_w=float(getattr(device, "max_power_w", _SOCKET_MAX_W))))

        # Round FIRST, then compare. The rounded number is the one that leaves this
        # process (envelope `verify_score` / `delivery_verdict.score`), and the hub's
        # escrow re-checks `score >= threshold` against it: deciding `verified` on the
        # unrounded value let the two disagree by up to 5e-5, and an envelope that
        # says fulfils=true with a score under the bar is rejected as
        # `delivery_verdict_inconsistent` — a forced refund for an honest reading.
        score = round(self._score(checks), 4)
        failed = [c.name for c in checks if not c.ok and ":" in c.name]
        summary = ("all plausibility checks passed" if not failed
                   else f"failed: {', '.join(failed[:6])}")
        return Verdict(score >= threshold, score, checks, summary)

    @staticmethod
    def _score(checks: list[Check]) -> float:
        """Per-field scoring, overall = MIN over fields.

        A sensor lies one field at a time; averaging across fields would let
        three honest channels launder one fabricated one. Within a field: any
        HARD check failure zeroes it; soft checks (zscore/rate/sibling)
        average; a field with only passing hard checks scores 1.0.
        """
        by_field: dict[str, list[Check]] = {}
        for c in checks:
            if ":" not in c.name:
                continue
            by_field.setdefault(c.name.split(":", 1)[1], []).append(c)
        if not by_field:
            return 0.0
        field_scores: list[float] = []
        for fchecks in by_field.values():
            if any(not c.ok and c.name.split(":", 1)[0] in _HARD_FAMILIES for c in fchecks):
                field_scores.append(0.0)
                continue
            soft = [c for c in fchecks if c.name.split(":", 1)[0] not in _HARD_FAMILIES]
            field_scores.append(sum(1 for c in soft if c.ok) / len(soft) if soft else 1.0)
        return min(field_scores)

    # ── Individual checks ────────────────────────────────────────────────────

    def _prior_history(self, device_id: str, reading: dict[str, Any]) -> list[dict[str, Any]]:
        """History strictly BEFORE the reading under audit (drop it and anything
        newer by seq, so a reading is never judged against itself)."""
        seq = reading.get("seq", 0)
        # Same site only: a coordinate-queried relay reads many places under one id, and
        # its Berlin history says nothing about whether a Delhi reading is plausible.
        site = reading.get("site")
        return [h for h in self.fleet.history(device_id)
                if h.get("seq", 0) < seq and h.get("site") == site]

    @staticmethod
    def _bounds(fname: str, value: float, phys: FieldPhysics) -> Check:
        ok = phys.lo <= value <= phys.hi
        return Check(f"bounds:{fname}", ok,
                     f"{value} within [{phys.lo}, {phys.hi}]" if ok
                     else f"{value} outside physical bounds [{phys.lo}, {phys.hi}]")

    @staticmethod
    def _monotonic(fname: str, value: float, prev: dict[str, Any]) -> Check:
        prev_v = prev.get("values", {}).get(fname)
        if not isinstance(prev_v, (int, float)):
            return Check(f"monotonic:{fname}", True, "no prior register value")
        ok = value >= float(prev_v) - 1e-9
        return Check(f"monotonic:{fname}", ok,
                     "register is non-decreasing" if ok
                     else f"register went backwards: {prev_v} -> {value}")

    @staticmethod
    def _zscore(fname: str, value: float, phys: FieldPhysics,
                history: list[dict[str, Any]]) -> Check | None:
        if not phys.z_check:
            return None  # bursty-by-nature field — statistics would convict honesty
        series = [h["values"][fname] for h in history[-_Z_WINDOW:]
                  if isinstance(h.get("values", {}).get(fname), (int, float))]
        if len(series) < _Z_MIN_HISTORY:
            return None  # not enough evidence — abstain rather than guess
        mean = statistics.fmean(series)
        std = max(statistics.pstdev(series), phys.z_floor)
        z = abs(value - mean) / std
        ok = z <= _Z_LIMIT
        return Check(f"zscore:{fname}", ok, f"|z|={z:.2f} vs window mean {mean:.2f}")

    @staticmethod
    def _rate(fname: str, value: float, phys: FieldPhysics,
              prev: dict[str, Any] | None, reading: dict[str, Any]) -> Check | None:
        if prev is None or phys.slope_per_min is None:
            return None
        prev_v = prev.get("values", {}).get(fname)
        if not isinstance(prev_v, (int, float)):
            return None
        dt_min = max(0.0, (_parse_ts(reading.get("ts", "")) - _parse_ts(prev.get("ts", ""))) / 60.0)
        allowed = phys.jitter_floor + phys.slope_per_min * dt_min
        delta = abs(value - float(prev_v))
        ok = delta <= allowed
        return Check(f"rate:{fname}", ok,
                     f"Δ={delta:.2f} over {dt_min:.1f} min (allowed {allowed:.2f})")

    @staticmethod
    def _stuck(fname: str, value: float, history: list[dict[str, Any]]) -> Check | None:
        tail = [h["values"][fname] for h in history[-(_STUCK_RUN - 1):]
                if isinstance(h.get("values", {}).get(fname), (int, float))]
        if len(tail) < _STUCK_RUN - 1:
            return None
        ok = not all(v == value for v in tail)
        return Check(f"stuck:{fname}", ok,
                     "value varies" if ok
                     else f"identical value {value} for {_STUCK_RUN} consecutive readings")

    @staticmethod
    def _electrical_consistency(values: dict[str, Any], prev: dict[str, Any] | None,
                                reading: dict[str, Any], *, max_power_w: float = 3680.0) -> list[Check]:
        """Cross-field physics for the energy meter: the electrical channels must
        agree with each other, so a meter can't fabricate one field within its
        (gross) bounds while the others stay honest. Two invariants:
          power_w ≈ voltage_v · current_a  (within a plausible power-factor band)
          Δenergy_wh ≈ power_w · Δt_hours   (the register integrates real power)
        Only emitted when the relevant fields are present, so non-meter devices
        are unaffected."""
        out: list[Check] = []
        v, i, p = values.get("voltage_v"), values.get("current_a"), values.get("power_w")
        if all(isinstance(x, (int, float)) for x in (v, i, p)):
            apparent = float(v) * float(i)  # VA
            # Real power ≤ apparent power; power factor realistically ≥ 0.4 for
            # household loads. Allow a small additive slack for rounding/noise.
            hi = apparent + 25.0
            lo = 0.4 * apparent - 25.0
            ok = lo <= float(p) <= hi
            out.append(Check("consistency:power", ok,
                             f"power {float(p):.1f}W vs V·I={apparent:.1f}VA (pf-band [{max(0.0,lo):.0f},{hi:.0f}])"))
        relay = values.get("relay_on")
        if isinstance(relay, (int, float)) and isinstance(p, (int, float)):
            # An open relay passes no load: a plug that says "off" while metering a
            # heater's draw is lying in one of the two fields.
            ok = float(relay) >= 0.5 or float(p) <= _RELAY_OFF_MAX_W
            out.append(Check("consistency:relay", ok,
                             f"relay {'on' if float(relay) >= 0.5 else 'off'} at {float(p):.1f} W"
                             + ("" if ok else f" (an open relay passes ≤ {_RELAY_OFF_MAX_W:g} W)")))
        e = values.get("energy_wh")
        if (prev is not None and isinstance(relay, (int, float)) and isinstance(e, (int, float))):
            # A switched socket's power steps whenever it is switched, so the register
            # cannot be checked against the present power times the gap: on for ten
            # minutes of the last three hours is honest. It can still be checked against
            # what the socket could physically have passed in that time.
            prev_e = prev.get("values", {}).get("energy_wh")
            if isinstance(prev_e, (int, float)):
                dt_h = max(0.0, (_parse_ts(reading.get("ts", "")) - _parse_ts(prev.get("ts", ""))) / 3600.0)
                delta = float(e) - float(prev_e)
                cap = max_power_w * dt_h + 5.0
                ok = delta <= cap
                out.append(Check("consistency:energy", ok,
                                 f"Δenergy {delta:.2f}Wh vs socket maximum {cap:.2f}Wh"))
            return out
        if prev is not None and isinstance(e, (int, float)) and isinstance(p, (int, float)):
            prev_e = prev.get("values", {}).get("energy_wh")
            if isinstance(prev_e, (int, float)):
                dt_h = max(0.0, (_parse_ts(reading.get("ts", "")) - _parse_ts(prev.get("ts", ""))) / 3600.0)
                if dt_h > 0:
                    expected = float(p) * dt_h
                    delta = float(e) - float(prev_e)
                    # Power can move between the two samples; allow the register
                    # delta to sit within a wide band around p·Δt (+ absolute slack).
                    tol = max(50.0 * dt_h, 0.75 * abs(expected)) + 5.0
                    ok = abs(delta - expected) <= tol
                    out.append(Check("consistency:energy", ok,
                                     f"Δenergy {delta:.2f}Wh vs power·Δt {expected:.2f}Wh (tol {tol:.1f})"))
        return out

    def _siblings(self, device_id: str, values: dict[str, Any],
                  reading: dict[str, Any]) -> list[Check]:
        out: list[Check] = []
        ts = _parse_ts(reading.get("ts", ""))
        for sib in self.fleet.siblings(device_id):
            last = self.fleet.last_reading(sib.device_id)
            if not last or abs(ts - _parse_ts(last.get("ts", ""))) > _SIBLING_MAX_AGE_S:
                continue
            for fname, tol in SIBLING_TOLERANCE.items():
                mine = values.get(fname)
                theirs = last.get("values", {}).get(fname)
                if isinstance(mine, (int, float)) and isinstance(theirs, (int, float)):
                    delta = abs(float(mine) - float(theirs))
                    ok = delta <= tol
                    out.append(Check(f"sibling:{fname}", ok,
                                     f"Δ={delta:.2f} vs {sib.device_id} (tol {tol})"))
        return out
