"""TrafficStrategist agent — intervention options grounded in Boston bylaws.

Returns structured intervention options (with citations + quantified impact) for
the orchestrator to synthesize. Knowledge ported from the original flowBOS system
prompt: BTD Traffic Policy, MBTA Service Guidelines, Boston Municipal Code.
"""

from __future__ import annotations

from typing import Any, Dict, Optional

from tools.event_forecaster import get_event, forecast_demand


async def propose_interventions(event_id: str, network_pressure: Optional[float] = None,
                                weather_advisory: str = "") -> Dict[str, Any]:
    """Propose ranked traffic interventions for an event's egress."""
    ev = get_event(event_id)
    if not ev:
        return {"error": f"unknown event_id {event_id}. Call find_events first."}

    demand = await forecast_demand(event_id)
    pressure = network_pressure if network_pressure is not None else demand["network_pressure_est"]
    big = ev["capacity"] >= 20000

    interventions = [
        {
            "action": f"Contraflow on the primary {ev['venue']} egress artery during the {demand['egress_window_min']}-min peak",
            "rationale": "Doubles outbound capacity on the dominant exit corridor immediately after event end.",
            "bylaw": "BTD Traffic Policy 2.4.1 — Event Traffic Management (contraflow permitted under BTD permit, 72h notice)",
            "est_impact": "reduces primary-corridor pressure ~30%",
        },
        {
            "action": "Temporary closure of the venue frontage streets to through traffic",
            "rationale": "Creates a pedestrian release valve and prevents pickup gridlock at the gates.",
            "bylaw": "Boston Municipal Code 16-12.4 — Temporary road closure (event closures exempt from 90-day notice)",
            "est_impact": "cuts gate-area conflict points ~40%",
        },
        {
            "action": "Signal retiming to favor outbound phases on exit corridors",
            "rationale": "Extends green time on the dominant egress direction for the peak window.",
            "bylaw": "BTD Traffic Policy 2.6 — Adaptive signal timing for special events",
            "est_impact": "improves outbound throughput ~12–18%",
        },
    ]
    if big:
        interventions.insert(1, {
            "action": "MBTA Green Line service surge (extra trainsets, shortened headways)",
            "rationale": f"{ev['capacity']:,} attendees exceeds the 25,000 threshold for added event service.",
            "bylaw": "MBTA Service Guidelines § 5.2 — Extra service for events >25,000 attendees",
            "est_impact": "absorbs ~20% of egress demand onto rail",
        })

    return {
        "event_id": event_id,
        "event": ev["name"],
        "venue": ev["venue"],
        "network_pressure": pressure,
        "gridlock_threshold": 0.85,
        "at_risk": pressure >= 0.85,
        "weather_note": weather_advisory,
        "interventions": interventions,
        "constraints": [
            "Contraflow requires BTD permit with 72h notice (waivable for recurring event plans).",
            "Closures must preserve emergency-vehicle access lanes at all times.",
        ],
    }
