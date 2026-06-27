"""WeatherAnalyst agent — Open-Meteo forecast (free, no API key).

Maps the forecast at the venue + event hour into traffic/transit demand
modifiers: rain pushes people from walking/biking into cars and transit, wind
and cold amplify it. Degrades to a seasonal note if the event is beyond the
~16-day forecast horizon.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

import httpx

OPEN_METEO_URL = "https://api.open-meteo.com/v1/forecast"


def _mods(precip_mm: float, precip_prob: float, wind_mph: float, temp_f: float) -> Dict[str, Any]:
    """Demand modifiers (multipliers vs. fair-weather baseline) + advisory."""
    rainy = precip_mm >= 0.4 or precip_prob >= 50
    windy = wind_mph >= 22
    cold = temp_f <= 38
    drive = 1.0 + (0.15 if rainy else 0) + (0.05 if cold else 0)
    walk = 1.0 - (0.30 if rainy else 0) - (0.10 if windy else 0) - (0.10 if cold else 0)
    transit = 1.0 + (0.12 if rainy else 0) + (0.05 if cold else 0)
    if rainy:
        advisory = "Rain expected — expect higher car + transit demand and reduced walk/bike egress. Pre-stage at garages and boost Green Line headways."
    elif windy:
        advisory = "Windy — minor shift away from walking; otherwise nominal."
    elif cold:
        advisory = "Cold — slight uplift in transit/car demand."
    else:
        advisory = "Fair conditions — baseline mode split; walking egress relieves road load."
    return {
        "drive_modifier": round(drive, 2),
        "walk_modifier": round(max(0.5, walk), 2),
        "transit_modifier": round(transit, 2),
        "advisory": advisory,
    }


async def get_weather(lat: float, lon: float, datetime_iso: str) -> Dict[str, Any]:
    """Forecast conditions at (lat, lon) for the hour of `datetime_iso`."""
    try:
        target = datetime.fromisoformat(datetime_iso.replace("Z", "+00:00"))
    except Exception:
        target = datetime.utcnow()
    target_hour = target.strftime("%Y-%m-%dT%H:00")

    params = {
        "latitude": lat,
        "longitude": lon,
        "hourly": "temperature_2m,precipitation,precipitation_probability,wind_speed_10m",
        "temperature_unit": "fahrenheit",
        "wind_speed_unit": "mph",
        "precipitation_unit": "mm",
        "timezone": "America/New_York",
        "forecast_days": 16,
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.get(OPEN_METEO_URL, params=params)
        if resp.status_code != 200:
            return {"available": False, "reason": f"open-meteo {resp.status_code}",
                    "advisory": "Weather unavailable — plan for fair-weather baseline."}
        h = resp.json().get("hourly", {})
        times = h.get("time", [])
        # Match the event hour, else nearest available index, else first.
        idx = next((i for i, t in enumerate(times) if t.startswith(target_hour)), None)
        if idx is None:
            return {"available": False, "reason": "beyond forecast horizon",
                    "advisory": "Event is beyond the 16-day forecast — use seasonal baseline; re-check closer to date."}
        temp = h["temperature_2m"][idx]
        precip = h["precipitation"][idx]
        prob = h.get("precipitation_probability", [0] * len(times))[idx] or 0
        wind = h["wind_speed_10m"][idx]
        return {
            "available": True,
            "when": times[idx],
            "temp_f": temp,
            "precip_mm": precip,
            "precip_prob": prob,
            "wind_mph": wind,
            **_mods(precip, prob, wind, temp),
        }
    except Exception as exc:
        return {"available": False, "reason": str(exc),
                "advisory": "Weather unavailable — plan for fair-weather baseline."}
