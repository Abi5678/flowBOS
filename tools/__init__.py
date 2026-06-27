"""flowBOS agent tools — Claude tool-use registry + dispatcher.

Each entry in TOOL_SCHEMAS is an Anthropic tool definition; dispatch() routes a
tool_use call to the backing async implementation. Five agents:
  event_forecaster · weather_analyst · traffic_strategist · transit_ops · scene_controller
"""

from __future__ import annotations

from typing import Any, Dict

from tools import event_forecaster, weather_analyst, traffic_strategist, transit_ops, scene_controller

TOOL_SCHEMAS = [
    {
        "name": "find_events",
        "description": "Find upcoming live events (sports, concerts, shows) in a city within the next N days. Returns each event's venue, start/end time, location, and estimated attendance. Call this first when the planner asks about events or wants to load a scenario.",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "City name, e.g. Boston"},
                "days": {"type": "integer", "description": "Look-ahead window in days (default 7)"},
            },
        },
    },
    {
        "name": "forecast_demand",
        "description": "Forecast the egress demand profile (attendance, burst intensity, network pressure, peak time) for a previously found event. Pass the event_id from find_events.",
        "input_schema": {
            "type": "object",
            "properties": {"event_id": {"type": "string"}},
            "required": ["event_id"],
        },
    },
    {
        "name": "get_weather",
        "description": "Get the weather forecast at a lat/lon for a specific ISO datetime and the resulting traffic/transit demand modifiers (rain shifts demand from walking to cars/transit). Use the lat, lon, and start_iso from a find_events result.",
        "input_schema": {
            "type": "object",
            "properties": {
                "lat": {"type": "number"},
                "lon": {"type": "number"},
                "datetime_iso": {"type": "string", "description": "ISO 8601 event start time"},
            },
            "required": ["lat", "lon", "datetime_iso"],
        },
    },
    {
        "name": "propose_interventions",
        "description": "Propose ranked traffic interventions for an event's egress, each citing the relevant Boston/MBTA bylaw and a quantified impact estimate. Pass event_id; optionally pass network_pressure and weather_advisory.",
        "input_schema": {
            "type": "object",
            "properties": {
                "event_id": {"type": "string"},
                "network_pressure": {"type": "number"},
                "weather_advisory": {"type": "string"},
            },
            "required": ["event_id"],
        },
    },
    {
        "name": "transit_plan",
        "description": "Recommend MBTA service adjustments (lines, stations, headways) for an event, applying the §5.2 25,000-attendee surge threshold. Pass event_id and optionally transit_modifier from get_weather.",
        "input_schema": {
            "type": "object",
            "properties": {
                "event_id": {"type": "string"},
                "transit_modifier": {"type": "number"},
            },
            "required": ["event_id"],
        },
    },
    {
        "name": "set_scenario",
        "description": "Reconfigure the flowBOS map and timeline to a specific event: re-centers the map on the venue, places egress markers, and re-targets the congestion peak to the event's end time. Call this when the planner wants to LOAD or SWITCH the active scenario. Pass event_id.",
        "input_schema": {
            "type": "object",
            "properties": {"event_id": {"type": "string"}},
            "required": ["event_id"],
        },
    },
]

_HANDLERS = {
    "find_events": event_forecaster.find_events,
    "forecast_demand": event_forecaster.forecast_demand,
    "get_weather": weather_analyst.get_weather,
    "propose_interventions": traffic_strategist.propose_interventions,
    "transit_plan": transit_ops.transit_plan,
    "set_scenario": scene_controller.set_scenario,
}


async def dispatch(name: str, tool_input: Dict[str, Any]) -> Dict[str, Any]:
    """Route a tool_use call to its implementation."""
    handler = _HANDLERS.get(name)
    if handler is None:
        return {"error": f"unknown tool {name}"}
    try:
        return await handler(**(tool_input or {}))
    except TypeError as exc:
        return {"error": f"bad arguments for {name}: {exc}"}
    except Exception as exc:
        return {"error": f"{name} failed: {exc}"}
