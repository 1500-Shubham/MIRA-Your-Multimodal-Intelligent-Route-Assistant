# MIRA

Multimodal Intelligent Travel Assistant - an agentic trip planner that researches real transport, stay and activity options, optimises them against stated constraints, and produces a day-wise itinerary plus an illustrated travel guide.

Full specification, architecture and current status live in [docs/PROJECT.md](docs/PROJECT.md). That document is the single source of truth and is kept up to date as the project evolves.

## What it looks like

![Streaming chat with checkpointed threads](docs/screenshots/01-chat.png)

Threads down the left, each checkpointed by id so history survives a restart. Weather comes back as a **historical average and says so** - MIRA never presents an average as a forecast, and never quotes a number that did not come from a tool call.

![Live flight search with real fares and booking links](docs/screenshots/02-flights.png)

Real fares in INR from Kiwi's MCP server, direct and one-stop side by side. It asks for dates and traveller count first, resolves cities to IATA codes before searching - the reason "Goa" cannot quietly become Genoa - and every option carries the operator's own booking link, because MIRA hands off rather than ticketing.

![A researched day-by-day plan](docs/screenshots/03-plan.png)

A plan is only written once origin, destination, dates and traveller count are known. The 301.5 km / 3.5 h figure is a real OSRM road route and the hotels are real OpenStreetMap places - and because that source carries no pricing, MIRA says prices need checking directly rather than inventing a rate.

![The approval gate and the exported PDF](docs/screenshots/04-approval-pdf.png)

The graph pauses on an `interrupt()` before anything financial. Accept it, ask for a change, or ask for a PDF - and the export renders inline, straight from the structured plan.

## Requirements

Python 3.12+, Node 20+, and a [Google AI Studio](https://aistudio.google.com/apikey) API key. Nothing else - no travel API credentials, no database to provision.

## Quick start

Two processes: the API, and the web UI that talks to it.

### 1. Configure

```bash
cp backend/.env.example .env      # note: the repo ROOT, not backend/
```

Put your key in `GOOGLE_API_KEY`. Every other value already has a working default in the example.

`config/settings.py` is a typed contract over `.env` with **no defaults in code** - a missing or misspelled key fails at startup with a `ValidationError` naming the field, rather than silently falling back.

### 2. Backend

```bash
make install                      # pip install -r backend/requirements.txt
make run                          # http://127.0.0.1:3000/docs
```

The graph is compiled once at startup, which loads the MCP tools - allow a couple of seconds before the first request. `GET /health` reports the model, the MCP servers and the revision cap. Conversations are checkpointed to SQLite at `backend/data/mira.sqlite`, so threads survive restarts.

### 3. Frontend

In a second terminal:

```bash
make ui-install                   # npm install
make ui                          # http://localhost:5173
```

The UI proxies `/api` to the backend, so the browser only ever sees one origin.

## Ports

`MIRA_PORT=3000` is assumed in three places: the Vite dev proxy, `bruno/environments/local.bru`, and `.env`. If you change it, change all three - or start the UI with `MIRA_API=http://127.0.0.1:<port> npm run dev`. To skip the proxy entirely, set `VITE_API_BASE` to the backend URL and add that origin to `MIRA_CORS_ORIGINS`.

If port 5173 is taken, Vite silently moves to 5174 and the `MIRA_CORS_ORIGINS` entry no longer matches - harmless behind the proxy, but check the port Vite actually prints.

## Data sources

Four of the seven sources run with **zero credentials**: flights via Kiwi's public MCP server, and our own MCP servers over Nominatim/OSRM (maps), Open-Meteo (weather) and OpenStreetMap Overpass (stays). Trains need a key, buses are blocked, activities are not started - see [docs/PROJECT.md](docs/PROJECT.md) section 9.

Tool calls therefore hit live public APIs and need network access. `MIRA_PROVIDER_MODE` is reported on `/health` but is **not yet wired to a fixture path**, so there is currently no offline mode.

MIRA never books anything. Kiwi returns a `bookingUrl` per itinerary, which is carried through to the reply and the PDF for the traveller to complete themselves.

## Exercising the API

`bruno/` is a [Bruno](https://usebruno.com) collection - plain `.bru` text files, so requests diff and review like code. Open the folder in the Bruno app and pick the `local` environment, or run it headless:

```bash
cd bruno && npx @usebruno/cli run --env local -r
```

## Notebooks

```bash
make notebook                     # jupyter lab in backend/notebooks
```

Every agent is prototyped in a notebook before it becomes a module, and each notebook is a **self-contained replica** - state, prompts, helpers, tools, nodes and routers are all declared inline rather than imported from `agents/`, so any piece can be edited in place and re-run. The last cell is a drift check that imports the modules purely to assert the replica still matches.

## Layout

```
backend/
  main.py       FastAPI entrypoint
  config/       settings, logging
  api/          routes
  agents/       graph/ · tools/ · prompts.py
  mcp_servers/  the MCP servers MIRA owns - maps · weather · stays
  utils/        shared helpers
  notebooks/    per-agent prototyping
  data/         checkpoints and generated artifacts, created on first run
frontend/       Vite + React UI - streaming chat, thread sidebar, HITL gate, inline PDF viewer
bruno/          API collection
docs/           living project documentation
.claude/skills/ project skills
```

## Troubleshooting

| Symptom | Cause |
| --- | --- |
| `ValidationError` naming a field on startup | `.env` is missing that key, or is in `backend/` instead of the repo root |
| Startup hangs or throws before `/health` answers | An MCP server is unreachable; the remote flights server is the usual suspect |
| UI shows "Cannot reach the MIRA backend" | Backend is not up, or is on a port the proxy is not pointed at |
| `ImportError: Install grandalf` in a notebook | `make install` again - it is in the dev block of `requirements.txt` |
