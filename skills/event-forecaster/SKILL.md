---
name: event-forecaster
description: Discovers real upcoming Boston events (sports, concerts, shows) via the Ticketmaster Discovery API and forecasts each event's egress demand profile from venue capacity. Falls back to a curated Boston-venue list when no API key is configured.
---

# EventForecaster

Turns "what's happening in Boston" into structured, demand-sized events the rest of the system can plan around.

## Tools
- `find_events(city="Boston", days=7)` → `{ source, city, events[] }`. Each event: `id, name, venue, lat, lon, start_iso, end_iso, start_local, capacity, kind, category`. Events are cached by `id` for downstream lookup.
- `forecast_demand(event_id)` → `{ attendance_est, egress_burst, egress_window_min, network_pressure_est, peak_iso }`.

## Data sources
- **Ticketmaster Discovery API** (`TICKETMASTER_API_KEY`) — live events; venue location + classification.
- **VENUE_CAPACITY map** — Fenway 37,755 · TD Garden 19,580 · Gillette 65,878 · MGM Music Hall · House of Blues · Agganis · Symphony Hall, etc. Supplies seating capacity (Ticketmaster does not) → attendance estimate.
- **Fallback** — a curated week of Boston events when no key is set, so the system runs identically offline.

## Notes
Peak network load is modeled at event end (simultaneous egress). Burst intensity is higher for sports/stadium than theater.
