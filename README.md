# flowBOS — Boston Traffic AI

**Real-time city traffic operations, powered by five specialist AI agents and a voice copilot.**

> Agents & Skills Hackathon · Track 3: Best Multi-Agent / Skill Composition · June 27, 2026

---

## What it does

- **Forecasts traffic impact** before major events — Red Sox, concerts, and FIFA World Cup matches — by orchestrating EventForecaster, WeatherAnalyst, TrafficStrategist, TransitOps, and SceneController in sequence
- **Updates a live 3D map** of Boston in real time as each agent completes its step, showing congestion corridors, intervention overlays, and MBTA headway changes
- **Lets you talk to the city** via Vera, a voice AI that listens, plans, and speaks — and stops the moment you interrupt her

---

## Demo — Match Day Double Pressure

USA vs Mexico at Gillette Stadium (65k) **+** FIFA Fan Festival at City Hall Plaza (45k), simultaneously.

1. Open `http://localhost:4321/app.html` → select **FIFA Fan Festival** from the event list
2. Click **Vera** and say: *"Plan for tonight — Gillette and the fan festival are running at the same time"*
3. Watch five agents fire in sequence in the copilot panel
4. The map goes red on Congress St, Cambridge St, and I-93
5. Interrupt mid-answer: *"What about the Foxborough commuter rail?"* — Vera stops instantly and responds

---

## Architecture

```
Browser
  ├─ POST /api/copilot/stream ──► Claude Sonnet 4.6  ─┐
  └─ WS   /ws/voice ───────────► Gemini 2.5 Flash    ─┤
                                                        │  shared tool registry
                               EventForecaster  ◄───────┤
                               WeatherAnalyst   ◄───────┤
                               TrafficStrategist ◄──────┤
                               TransitOps       ◄───────┤
                               SceneController  ◄───────┘
```

| Agent | Tools | Role |
|---|---|---|
| EventForecaster | `find_events`, `forecast_demand` | Live Ticketmaster events + egress demand model |
| WeatherAnalyst | `get_weather` | Open-Meteo forecast → drive / walk / transit modifiers |
| TrafficStrategist | `propose_interventions` | BTD intervention ranking with bylaw citations |
| TransitOps | `transit_plan` | MBTA headway recommendations by line and station |
| SceneController | `set_scenario` | Updates the 3D map, congestion curve, and warnings panel |

---

## Vera — voice copilot

Vera runs on Gemini 2.5 Flash Native Audio (`BidiGenerateContent` WebSocket). She has full tool access — the same five tools as the text copilot. Key behaviors:

- **Proactive greeting** on session open — she introduces herself before you say anything
- **Barge-in** — interrupt mid-sentence; she stops all queued audio instantly
- **Guardrailed** — off-topic questions get: *"I'm Vera, your Boston traffic and city planning copilot. I can only help with Boston traffic operations and planning."*

---

## Skills

Each agent is defined as an [`agentskills.io`](https://agentskills.io)-compatible `SKILL.md` under `skills/`. The orchestrator skill (`skills/flowbos-orchestrator/SKILL.md`) describes how the five agents compose.

---

## Quick start

```bash
git clone https://github.com/Abi5678/flowBOS
cd flowBOS
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # fill in ANTHROPIC_API_KEY, GEMINI_API_KEY, TICKETMASTER_API_KEY
python server.py       # → http://localhost:4321/app.html
```

---

## Stack

| | |
|---|---|
| Text copilot | Claude Sonnet 4.6 · tool-use loop · SSE streaming |
| Voice copilot | Gemini 2.5 Flash Native Audio · BidiGenerateContent WebSocket |
| Backend | Python · FastAPI · uvicorn |
| Map | MapLibre GL JS · OSM road geometry via Overpass API |
| Events | Ticketmaster Discovery API |
| Weather | Open-Meteo (no key required) |

---

## Team

**Abishek Muralikrishna** · abishekmuralikrishna@gmail.com
