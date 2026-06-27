---
name: transit-ops
description: Recommends MBTA service adjustments (serving lines, key stations, headways) for an event's egress, applying the §5.2 25,000-attendee surge threshold and tightening headways further in rain.
---

# TransitOps

Plans the rail side of egress.

## Tool
- `transit_plan(event_id, transit_modifier=1.0)` → `{ serving_line, key_stations, qualifies_for_surge, target_headway_min, recommendation, bylaw }`.

## Logic
- Maps the venue to its serving rapid-transit line and stations (e.g. Fenway → Green Line B/C/D at Kenmore / Fenway / St. Paul St; TD Garden → Green & Orange at North Station).
- **MBTA Service Guidelines § 5.2**: events > 25,000 attendees qualify for added event service → tighten headways from ~6 min toward ~3–4 min for the egress window and pre-position spare trainsets.
- `transit_modifier` from WeatherAnalyst (>1 in rain) tightens target headway further.
