"""FogCast weather intelligence service backed by real Open-Meteo API.

Keeps weather exposure strictly separate from confirmed operational delays.
Gracefully caches and falls back when offline.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from backend.config import settings
from backend.schemas.models import DataMode

_WEATHER_CACHE: dict[str, tuple[float, dict[str, Any]]] = {}

WMO_CODES = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Slight rain",
    63: "Moderate rain",
    65: "Heavy rain",
    71: "Slight snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    77: "Snow grains",
    80: "Rain showers",
    82: "Violent rain showers",
    85: "Snow showers",
    95: "Thunderstorm",
}


def compute_weather_exposure(
    visibility_m: Optional[float],
    snowfall_cm: Optional[float],
    precip_mm: Optional[float],
    wind_kmh: Optional[float],
    weather_code: Optional[int],
) -> tuple[float, str, list[str]]:
    score = 5.0
    drivers: list[str] = []

    if weather_code in {45, 48}:
        score += 45.0
        drivers.append("Fog/rime fog reported")
    elif weather_code in {71, 73, 75, 77, 85}:
        score += 40.0
        drivers.append("Snowfall condition reported")
    elif weather_code in {95}:
        score += 50.0
        drivers.append("Thunderstorm reported")
    elif weather_code in {63, 65, 82}:
        score += 28.0
        drivers.append("Heavy precipitation reported")

    if visibility_m is not None:
        if visibility_m < 500:
            score += 40.0
            drivers.append(f"Very low visibility ({visibility_m:.0f} m)")
        elif visibility_m < 1500:
            score += 25.0
            drivers.append(f"Reduced visibility ({visibility_m:.0f} m)")
        elif visibility_m < 4000:
            score += 10.0
            drivers.append(f"Moderate haze ({visibility_m:.0f} m)")

    if snowfall_cm is not None and snowfall_cm > 0:
        score += min(30.0, snowfall_cm * 12.0)
        drivers.append(f"Active snowfall ({snowfall_cm:.1f} cm)")
    if precip_mm is not None and precip_mm > 2:
        score += min(20.0, precip_mm * 3.0)
        drivers.append(f"Precipitation ({precip_mm:.1f} mm)")
    if wind_kmh is not None and wind_kmh > 30:
        score += min(20.0, (wind_kmh - 30) * 0.8)
        drivers.append(f"Strong winds ({wind_kmh:.0f} km/h)")

    score = min(100.0, round(score, 1))
    level = "HIGH" if score >= 65 else "MODERATE" if score >= 35 else "LOW"
    return score, level, drivers


async def fetch_weather(lat: float, lon: float, location_name: str = "") -> dict[str, Any]:
    cache_key = f"{lat:.2f},{lon:.2f}"
    now_ts = time.time()
    cached = _WEATHER_CACHE.get(cache_key)
    if cached and (now_ts - cached[0]) < settings.weather_cache_seconds:
        payload = dict(cached[1])
        payload["data_mode"] = DataMode.CACHED.value
        return payload

    params = {
        "latitude": lat,
        "longitude": lon,
        "current": "temperature_2m,relative_humidity_2m,precipitation,snowfall,weather_code,wind_speed_10m,visibility",
        "timezone": "auto",
    }
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            resp = await client.get(settings.open_meteo_base_url, params=params)
            resp.raise_for_status()
            data = resp.json()
        cur = data.get("current", {})
        wmo = cur.get("weather_code")
        vis = cur.get("visibility")
        snow = cur.get("snowfall")
        precip = cur.get("precipitation")
        wind = cur.get("wind_speed_10m")
        score, level, drivers = compute_weather_exposure(vis, snow, precip, wind, wmo)
        result = {
            "location": location_name or f"{lat:.2f}, {lon:.2f}",
            "lat": lat,
            "lon": lon,
            "status": "AVAILABLE",
            "source": "Open-Meteo",
            "data_mode": DataMode.LIVE.value,
            "temperature_c": cur.get("temperature_2m"),
            "humidity_pct": cur.get("relative_humidity_2m"),
            "visibility_m": vis,
            "precipitation_mm": precip,
            "snowfall_cm": snow,
            "wind_speed_kmh": wind,
            "weather_code": wmo,
            "condition": WMO_CODES.get(wmo, "Unknown"),
            "exposure_score": score,
            "exposure_level": level,
            "exposure_drivers": drivers,
            "observed_at": cur.get("time") or datetime.now(timezone.utc).isoformat(),
            "note": "Weather exposure is independent from confirmed transport delays.",
        }
        _WEATHER_CACHE[cache_key] = (now_ts, result)
        return result
    except Exception as exc:
        return {
            "location": location_name or f"{lat:.2f}, {lon:.2f}",
            "lat": lat,
            "lon": lon,
            "status": "UNAVAILABLE",
            "source": "Open-Meteo (unreachable)",
            "data_mode": DataMode.ESTIMATED.value,
            "temperature_c": None,
            "humidity_pct": None,
            "visibility_m": None,
            "precipitation_mm": None,
            "snowfall_cm": None,
            "wind_speed_kmh": None,
            "weather_code": None,
            "condition": "Live weather unavailable — fallback mode",
            "exposure_score": 45.0,
            "exposure_level": "MODERATE",
            "exposure_drivers": [f"Weather provider unavailable: {type(exc).__name__}"],
            "observed_at": datetime.now(timezone.utc).isoformat(),
            "note": "Operational decisions remain valid; confirm local weather separately.",
        }
