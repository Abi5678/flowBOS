"""TransitOps agent — MBTA service recommendation for event egress.

Applies the MBTA Service Guidelines §5.2 threshold (25,000 attendees) and adjusts
for weather (rain shifts riders onto rail).
"""

from __future__ import annotations

from typing import Any, Dict

from tools.event_forecaster import get_event

# Nearest rapid-transit service by venue.
_VENUE_LINES = {
    "fenway park":   ("Green Line (B/C/D)", ["Kenmore", "Fenway", "St. Paul St"]),
    "td garden":     ("Green & Orange Lines", ["North Station"]),
    "mgm music hall": ("Green Line (D)", ["Fenway", "Kenmore"]),
    "agganis arena": ("Green Line (B)", ["Pleasant St", "St. Paul St"]),
    "symphony hall": ("Green Line (E) / Orange", ["Symphony", "Mass Ave"]),
}


async def transit_plan(event_id: str, transit_modifier: float = 1.0) -> Dict[str, Any]:
    """Recommend MBTA service adjustments for an event."""
    ev = get_event(event_id)
    if not ev:
        return {"error": f"unknown event_id {event_id}. Call find_events first."}

    vname = ev["venue"].lower()
    line, stations = next(((l, s) for k, (l, s) in _VENUE_LINES.items() if k in vname),
                          ("nearest rapid-transit line", []))
    qualifies = ev["capacity"] >= 25000
    base_headway = 6
    # Rain (transit_modifier>1) tightens headways further.
    target_headway = max(3, round(base_headway / (1.4 if qualifies else 1.0) / transit_modifier))

    return {
        "event_id": event_id,
        "event": ev["name"],
        "serving_line": line,
        "key_stations": stations,
        "qualifies_for_surge": qualifies,
        "bylaw": "MBTA Service Guidelines § 5.2 — Extra service for events >25,000 attendees",
        "recommendation": (
            f"Add event service on the {line}: tighten headways from ~{base_headway} to ~{target_headway} min "
            f"for the 60-min egress window; pre-position spare trainsets at {', '.join(stations) or 'the nearest yard'}."
            if qualifies else
            f"Standard service on the {line} is sufficient; stage one spare set in case of crowding."
        ),
        "target_headway_min": target_headway,
    }
