---
name: weather-analyst
description: Fetches the Open-Meteo forecast at a venue and event time (no API key required) and translates conditions into traffic/transit demand modifiers — rain shifts demand from walking and biking onto cars and transit.
---

# WeatherAnalyst

Grounds egress planning in the actual forecast for the venue and hour.

## Tool
- `get_weather(lat, lon, datetime_iso)` → `{ available, temp_f, precip_mm, precip_prob, wind_mph, drive_modifier, walk_modifier, transit_modifier, advisory }`.

## Source
**Open-Meteo** `/v1/forecast` — free, keyless, 16-day hourly horizon (`temperature_2m, precipitation, precipitation_probability, wind_speed_10m`), timezone `America/New_York`.

## Demand mapping
- Rain (precip ≥ 0.4 mm or prob ≥ 50%): drive ×1.15, transit ×1.12, walk ×0.70 → pre-stage garages, boost Green Line headways.
- Wind ≥ 22 mph / cold ≤ 38 °F: minor shifts off walking.
- Beyond the 16-day horizon → returns `available:false` with a seasonal-baseline advisory.
