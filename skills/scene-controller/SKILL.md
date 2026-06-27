---
name: scene-controller
description: Reconfigures the flowBOS digital twin to a chosen event — re-centers the 3D map on the venue, places egress markers, and re-targets the congestion-curve peak to the event's end time. The only agent that emits UI actions.
---

# SceneController

The bridge between reasoning and the live twin. Call it whenever the active scenario should change on the planner's screen.

## Tool
- `set_scenario(event_id)` → `{ applied, summary, actions[] }`.

## Action shape
```json
{
  "type": "set_scenario",
  "scenario_name": "...", "venue": "...", "label": "...",
  "center": [lon, lat], "zoom": 14.5, "pitch": 52,
  "event_end_min": 1340,
  "peak_intensity": 0.95, "network_pressure": 0.87,
  "markers": [{ "lngLat": [lon, lat], "type": "closure|surge", "label": "..." }]
}
```

The frontend applies this: `flyTo` the venue, swap scene markers, set `EVENT_END_MIN` (which re-shapes the congestion curve and clock readout), and update the scenario labels. `event_end_min` is clamped to the noon→midnight timeline.
