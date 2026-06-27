"""SceneController agent — reconfigures the flowBOS digital twin for an event.

The only tool that returns an ``actions`` payload. The frontend applies it:
re-centers the map on the venue, swaps in venue-relative scene markers, re-targets
the congestion curve peak to the event's end time, and updates the scenario label.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict

from tools.event_forecaster import get_event, forecast_demand


def _end_minute(end_iso: str) -> int:
    """Event end as minutes-from-midnight, clamped to the noon→midnight timeline."""
    try:
        t = datetime.fromisoformat(end_iso.replace("Z", "+00:00"))
        m = t.hour * 60 + t.minute
    except Exception:
        m = 22 * 60 + 30
    return max(12 * 60, min(24 * 60, m))


def _markers(lat: float, lon: float, venue: str) -> list[Dict[str, Any]]:
    return [
        {"lngLat": [round(lon - 0.0010, 5), round(lat + 0.0008, 5)],
         "type": "closure", "label": f"{venue} frontage closure"},
        {"lngLat": [round(lon + 0.0012, 5), round(lat + 0.0016, 5)],
         "type": "surge", "label": "Transit demand surge"},
        {"lngLat": [round(lon - 0.0008, 5), round(lat - 0.0011, 5)],
         "type": "closure", "label": "Secondary egress closure"},
    ]


async def set_scenario(event_id: str) -> Dict[str, Any]:
    """Build the scene-update actions for an event and return them."""
    ev = get_event(event_id)
    if not ev:
        return {"error": f"unknown event_id {event_id}. Call find_events first."}

    demand = await forecast_demand(event_id)
    end_min = _end_minute(ev["end_iso"])

    action = {
        "type": "set_scenario",
        "scenario_name": ev["name"],
        "venue": ev["venue"],
        "label": f"{ev['name']} · {ev['venue']} · {ev['start_local']}",
        "start_local": ev["start_local"],
        "center": [ev["lon"], ev["lat"]],
        "zoom": 14.5,
        "pitch": 52,
        "event_end_min": end_min,
        "peak_intensity": demand["egress_burst"],
        "network_pressure": demand["network_pressure_est"],
        "category": ev.get("category", "Event"),
        "markers": _markers(ev["lat"], ev["lon"], ev["venue"]),
    }
    return {
        "event_id": event_id,
        "applied": True,
        "summary": f"Scene set to {ev['name']} at {ev['venue']}; peak egress ~{end_min // 60:02d}:{end_min % 60:02d}.",
        "actions": [action],
    }
