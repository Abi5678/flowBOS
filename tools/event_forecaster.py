"""EventForecaster agent — live Boston events via Ticketmaster Discovery API.

Falls back to a curated Boston-venue event list when no TICKETMASTER_API_KEY is
set, so flowBOS runs identically with or without a key. Every event is normalized
to one shape and cached by id so downstream tools (forecast_demand, set_scenario)
can look it up without the model re-echoing every field.
"""

from __future__ import annotations

import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

import httpx

TICKETMASTER_URL = "https://app.ticketmaster.com/discovery/v2/events.json"

# ── Boston-area venues: lat/lon + seating capacity ────────────────────
# Capacity drives expected attendance (Ticketmaster does not return it).
VENUE_CAPACITY: Dict[str, Dict[str, Any]] = {
    # ── Existing Boston venues ──────────────────────────────────────
    "fenway park":          {"lat": 42.3467, "lon": -71.0972, "cap": 37755, "kind": "baseball"},
    "td garden":            {"lat": 42.3662, "lon": -71.0621, "cap": 19580, "kind": "arena"},
    "mgm music hall":       {"lat": 42.3458, "lon": -71.0982, "cap": 5000,  "kind": "concert"},
    "house of blues":       {"lat": 42.3456, "lon": -71.0955, "cap": 2425,  "kind": "concert"},
    "agganis arena":        {"lat": 42.3526, "lon": -71.1175, "cap": 7200,  "kind": "arena"},
    "symphony hall":        {"lat": 42.3426, "lon": -71.0857, "cap": 2625,  "kind": "concert"},
    "citizens bank opera house": {"lat": 42.3520, "lon": -71.0640, "cap": 2677, "kind": "theater"},
    "citizens opera house": {"lat": 42.3520, "lon": -71.0640, "cap": 2677, "kind": "theater"},
    "wang theatre":         {"lat": 42.3438, "lon": -71.0648, "cap": 3500,  "kind": "theater"},
    "gillette stadium":     {"lat": 42.0909, "lon": -71.2643, "cap": 65878, "kind": "stadium"},
    "big night live":       {"lat": 42.3533, "lon": -71.0475, "cap": 3000,  "kind": "concert"},
    # ── FIFA 2026 World Cup venues ──────────────────────────────────
    # City Hall Plaza is the official FIFA Fan Festival site for Boston 2026
    "city hall plaza":         {"lat": 42.3598, "lon": -71.0594, "cap": 45000, "kind": "outdoor"},
    "fifa fan festival":       {"lat": 42.3598, "lon": -71.0594, "cap": 45000, "kind": "outdoor"},
    "fan festival":            {"lat": 42.3598, "lon": -71.0594, "cap": 45000, "kind": "outdoor"},
    # Seaport fan zone (secondary outdoor viewing area)
    "seaport fan zone":        {"lat": 42.3508, "lon": -71.0450, "cap": 18000, "kind": "outdoor"},
    "seaport world trade":     {"lat": 42.3508, "lon": -71.0436, "cap": 5000,  "kind": "concert"},
    # Gillette Stadium (FIFA 2026 match host venue, Foxborough)
    "gillette":                {"lat": 42.0909, "lon": -71.2643, "cap": 65878, "kind": "stadium"},
}

# Typical event duration (minutes) by venue kind → used to estimate end time.
_DURATION = {"baseball": 190, "stadium": 200, "arena": 150, "concert": 165,
             "theater": 150, "outdoor": 300, "soccer": 120}
_DEFAULT_DURATION = 165

# Module-level cache: id -> normalized event (populated by find_events).
_EVENT_CACHE: Dict[str, Dict[str, Any]] = {}


def _match_venue(name: str) -> Optional[Dict[str, Any]]:
    n = (name or "").lower()
    for key, meta in VENUE_CAPACITY.items():
        if key in n:
            return {"name": name, **meta}
    return None


def _normalize(eid: str, name: str, venue_name: str, start_iso: str,
               lat: float, lon: float, cap: int, kind: str, category: str) -> Dict[str, Any]:
    try:
        start = datetime.fromisoformat(start_iso.replace("Z", "+00:00"))
    except Exception:
        start = datetime.utcnow()
    dur = _DURATION.get(kind, _DEFAULT_DURATION)
    end = start + timedelta(minutes=dur)
    ev = {
        "id": eid,
        "name": name,
        "venue": venue_name,
        "lat": round(lat, 5),
        "lon": round(lon, 5),
        "start_iso": start.isoformat(),
        "end_iso": end.isoformat(),
        "start_local": start.strftime("%a %b %d · %H:%M"),
        "capacity": cap,
        "kind": kind,
        "category": category,
    }
    _EVENT_CACHE[eid] = ev
    return ev


def get_event(event_id: str) -> Optional[Dict[str, Any]]:
    """Look up a previously fetched event by id."""
    return _EVENT_CACHE.get(event_id)


def _fallback_events(days: int) -> List[Dict[str, Any]]:
    """Curated Boston events relative to today (used when no TM key).

    FIFA 2026 World Cup events appear first — Boston is a host city
    (Gillette Stadium) and the FIFA Fan Festival occupies City Hall Plaza.
    """
    base = datetime.now().replace(minute=0, second=0, microsecond=0)
    seed = [
        # ── FIFA 2026 World Cup ─────────────────────────────────────────────
        ("FIFA Fan Festival — USA vs Portugal (Group C)",
                                      "FIFA Fan Festival",           0, 12, "FIFA"),
        ("FIFA Fan Festival — BRA vs ARG Watch Party",
                                      "FIFA Fan Festival",           1, 14, "FIFA"),
        ("FIFA World Cup — USA vs Mexico @ Gillette",
                                      "Gillette Stadium",            2, 17, "FIFA"),
        ("FIFA Fan Festival — Round of 16 Screening",
                                      "FIFA Fan Festival",           3, 15, "FIFA"),
        ("FIFA Official Watch Party — Quarterfinal",
                                      "TD Garden",                   4, 19, "FIFA"),
        ("FIFA Fan Festival — Semifinal",
                                      "FIFA Fan Festival",           5, 18, "FIFA"),
        # ── Other Boston events ─────────────────────────────────────────────
        ("Red Sox vs. Yankees",       "Fenway Park",                 1, 19, "Sports"),
        ("Zach Bryan — Quittin Time", "Fenway Park",                 3, 19, "Music"),
        ("Celtics Summer Showcase",   "TD Garden",                   2, 19, "Sports"),
        ("Hozier — Unreal Tour",      "MGM Music Hall",              4, 20, "Music"),
        ("Boston Pops Summer Night",  "Symphony Hall",               5, 20, "Arts"),
    ]
    out = []
    for i, (name, venue, day_off, hour, cat) in enumerate(seed):
        if day_off > days:
            continue
        meta = _match_venue(venue)
        if meta is None:
            continue
        start = (base + timedelta(days=day_off)).replace(hour=hour, minute=0)
        out.append(_normalize(
            f"fb_{i}", name, venue, start.isoformat(),
            meta["lat"], meta["lon"], meta["cap"], meta["kind"], cat,
        ))
    return out


def _parse_tm_events(raw: list, fallback_start_iso: str) -> List[Dict[str, Any]]:
    """Normalize a list of raw Ticketmaster event dicts."""
    events: List[Dict[str, Any]] = []
    for e in raw:
        venues = e.get("_embedded", {}).get("venues", [])
        if not venues:
            continue
        v = venues[0]
        vname = v.get("name", "")
        loc = v.get("location", {}) or {}
        matched = _match_venue(vname)
        if matched:
            lat, lon, cap, kind = matched["lat"], matched["lon"], matched["cap"], matched["kind"]
        else:
            lat = float(loc.get("latitude", 42.3601))
            lon = float(loc.get("longitude", -71.0589))
            cap, kind = 5000, "concert"
        name = e.get("name", "Event")
        # Classify FIFA/World Cup events explicitly so the frontend can badge them
        seg = (e.get("classifications") or [{}])[0].get("segment", {}).get("name", "Event")
        if any(kw in name.upper() for kw in ("FIFA", "WORLD CUP", "FAN FESTIVAL", "WATCH PARTY")):
            seg = "FIFA"
        start_iso = e.get("dates", {}).get("start", {}).get("dateTime", fallback_start_iso)
        events.append(_normalize(
            e.get("id", f"tm_{len(events)}"), name, vname,
            start_iso, lat, lon, cap, kind, seg,
        ))
    return events


async def find_events(city: str = "Boston", days: int = 7) -> Dict[str, Any]:
    """Find upcoming events in `city` within the next `days` days.

    Runs two Ticketmaster queries in parallel:
      1. General Boston events (top 20 by date)
      2. FIFA / World Cup keyword search (stateCode MA, broader radius)
    FIFA events are prepended so they always surface first.
    Falls back to the curated seed list when no API key is set.
    """
    key = os.environ.get("TICKETMASTER_API_KEY", "").strip()
    if not key:
        return {"source": "fallback", "city": city, "events": _fallback_events(days)}

    start = datetime.utcnow()
    end = start + timedelta(days=days)
    base_params = {
        "apikey": key,
        "sort": "date,asc",
        "startDateTime": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
        "endDateTime":   end.strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    # Query 1: general Boston events
    q1 = {**base_params, "city": city, "size": "20"}
    # Query 2: FIFA / World Cup events in MA (fan festivals + watch parties)
    q2 = {**base_params, "keyword": "FIFA World Cup", "stateCode": "MA", "countryCode": "US", "size": "10"}
    q3 = {**base_params, "keyword": "FIFA Fan Festival", "stateCode": "MA", "countryCode": "US", "size": "10"}

    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            r1, r2, r3 = await asyncio.gather(
                client.get(TICKETMASTER_URL, params=q1),
                client.get(TICKETMASTER_URL, params=q2),
                client.get(TICKETMASTER_URL, params=q3),
                return_exceptions=True,
            )

        def _raw(resp) -> list:
            if isinstance(resp, Exception) or resp.status_code != 200:
                return []
            return resp.json().get("_embedded", {}).get("events", [])

        start_iso = start.isoformat()
        general_events = _parse_tm_events(_raw(r1), start_iso)
        fifa_events    = _parse_tm_events(_raw(r2) + _raw(r3), start_iso)

        # Deduplicate by TM id; FIFA events go first
        seen: set = set()
        merged: List[Dict[str, Any]] = []
        for ev in fifa_events + general_events:
            if ev["id"] not in seen:
                seen.add(ev["id"])
                merged.append(ev)

        if not merged:
            return {"source": "fallback", "city": city, "events": _fallback_events(days)}

        # Prepend hardcoded FIFA Fan Festival entries if none were found via TM
        has_festival = any("Fan Festival" in e["name"] or e["category"] == "FIFA" for e in merged)
        if not has_festival:
            merged = [e for e in _fallback_events(days) if e["category"] == "FIFA"] + merged

        return {"source": "ticketmaster", "city": city, "events": merged}
    except Exception as exc:
        return {"source": "fallback", "city": city, "error": str(exc),
                "events": _fallback_events(days)}


async def forecast_demand(event_id: str) -> Dict[str, Any]:
    """Forecast egress demand profile for a cached event."""
    ev = get_event(event_id)
    if not ev:
        return {"error": f"unknown event_id {event_id}. Call find_events first."}
    cap = ev["capacity"]
    # Egress intensity: outdoor festivals trickle out over hours; stadiums dump all at once.
    burst = {"baseball": 0.95, "stadium": 0.95, "arena": 0.9,
             "concert": 0.85, "theater": 0.7, "outdoor": 0.6, "soccer": 0.90}
    intensity = burst.get(ev["kind"], 0.85)
    # Network pressure: outdoor FIFA festival near downtown hits Government Center corridors hard.
    pressure = round(min(0.98, 0.35 + (cap / 40000) * 0.55), 2)
    egress_window = 45 if cap > 20000 else 30
    return {
        "event_id": event_id,
        "event": ev["name"],
        "venue": ev["venue"],
        "attendance_est": cap,
        "egress_burst": intensity,
        "egress_window_min": egress_window,
        "network_pressure_est": pressure,
        "peak_iso": ev["end_iso"],
        "note": "Peak load occurs at event end as attendees exit simultaneously.",
    }
