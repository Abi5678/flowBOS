"""Unit tests for the flowBOS agent tools. No network: httpx is mocked and
fallback paths are exercised directly. Run: .venv/bin/python -m pytest tests/ -q
"""

import asyncio
import json

import httpx

from tools import dispatch, TOOL_SCHEMAS
from tools import event_forecaster, weather_analyst, scene_controller


def run(coro):
    return asyncio.get_event_loop().run_until_complete(coro)


# ── Registry ──────────────────────────────────────────────────────
def test_registry_has_six_tools():
    names = {t["name"] for t in TOOL_SCHEMAS}
    assert names == {"find_events", "forecast_demand", "get_weather",
                     "propose_interventions", "transit_plan", "set_scenario"}


def test_dispatch_unknown_tool():
    out = run(dispatch("nope", {}))
    assert "error" in out


# ── EventForecaster (fallback path, no TM key) ────────────────────
def test_find_events_fallback(monkeypatch):
    monkeypatch.setenv("TICKETMASTER_API_KEY", "")
    out = run(event_forecaster.find_events(city="Boston", days=7))
    assert out["source"] == "fallback"
    assert len(out["events"]) >= 1
    e = out["events"][0]
    for k in ("id", "name", "venue", "lat", "lon", "start_iso", "end_iso", "capacity"):
        assert k in e


def test_forecast_demand_for_cached_event():
    run(event_forecaster.find_events(days=7))  # populate cache
    ev_id = next(iter(event_forecaster._EVENT_CACHE))
    d = run(event_forecaster.forecast_demand(ev_id))
    assert d["attendance_est"] > 0
    assert 0 < d["network_pressure_est"] <= 1


def test_forecast_demand_unknown():
    d = run(event_forecaster.forecast_demand("does-not-exist"))
    assert "error" in d


# ── WeatherAnalyst ────────────────────────────────────────────────
def test_weather_modifiers_rain():
    m = weather_analyst._mods(precip_mm=2.0, precip_prob=80, wind_mph=10, temp_f=55)
    assert m["drive_modifier"] > 1.0
    assert m["walk_modifier"] < 1.0
    assert m["transit_modifier"] > 1.0


def test_weather_modifiers_fair():
    m = weather_analyst._mods(precip_mm=0.0, precip_prob=5, wind_mph=5, temp_f=70)
    assert m["drive_modifier"] == 1.0
    assert m["walk_modifier"] == 1.0


def test_get_weather_parses_mocked_open_meteo(monkeypatch):
    payload = {"hourly": {
        "time": ["2026-06-28T19:00", "2026-06-28T20:00"],
        "temperature_2m": [60.0, 58.0],
        "precipitation": [1.5, 0.0],
        "precipitation_probability": [70, 10],
        "wind_speed_10m": [12.0, 9.0],
    }}

    class FakeResp:
        status_code = 200
        def json(self): return payload

    class FakeClient:
        def __init__(self, *a, **k): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *a): return False
        async def get(self, url, params=None): return FakeResp()

    monkeypatch.setattr(httpx, "AsyncClient", FakeClient)
    w = run(weather_analyst.get_weather(42.3467, -71.0972, "2026-06-28T19:00:00"))
    assert w["available"] is True
    assert w["temp_f"] == 60.0
    assert w["precip_prob"] == 70
    assert w["drive_modifier"] > 1.0  # rain hour


# ── SceneController ───────────────────────────────────────────────
def test_set_scenario_action_shape():
    run(event_forecaster.find_events(days=7))
    ev_id = next(iter(event_forecaster._EVENT_CACHE))
    out = run(scene_controller.set_scenario(ev_id))
    assert out["applied"] is True
    a = out["actions"][0]
    assert a["type"] == "set_scenario"
    assert len(a["center"]) == 2
    assert 720 <= a["event_end_min"] <= 1440  # clamped to noon→midnight
    assert len(a["markers"]) == 3
    for m in a["markers"]:
        assert m["type"] in ("closure", "surge")
        assert len(m["lngLat"]) == 2


def test_set_scenario_unknown():
    out = run(scene_controller.set_scenario("nope"))
    assert "error" in out


# ── dispatch result is JSON-serializable (tool_result content) ────
def test_dispatch_results_json_serializable():
    run(event_forecaster.find_events(days=7))
    ev_id = next(iter(event_forecaster._EVENT_CACHE))
    for name, inp in [("forecast_demand", {"event_id": ev_id}),
                      ("propose_interventions", {"event_id": ev_id}),
                      ("transit_plan", {"event_id": ev_id}),
                      ("set_scenario", {"event_id": ev_id})]:
        out = run(dispatch(name, inp))
        json.dumps(out)  # must not raise
