# MIRA

Multimodal Intelligent Travel Assistant - an agentic trip planner that researches real transport, stay and activity options, optimises them against stated constraints, and produces a day-wise itinerary plus an illustrated travel guide.

Full specification, architecture and current status live in [docs/PROJECT.md](docs/PROJECT.md). That document is the single source of truth and is kept up to date as the project evolves.

## What it looks like

![The MIRA landing screen](docs/screenshots/01-where-to.png)

Tell it where you are starting from, where you are going, when, and how many of you. It checks the roads, the weather and the stays before it writes anything down - and it asks for whatever is missing rather than guessing.

![A structured plan and its exported PDF](docs/screenshots/02-itinerary-pdf.png)

The plan is **data first** - the card and the PDF are both rendered from one structured itinerary, never parsed back out of prose. That `BLR → DEL · Air India AI2802 · ₹23,102` leg is a real fare from Kiwi's MCP server, and cities are resolved to IATA codes before searching, which is why "Goa" cannot quietly become Genoa. What was not verified is stated rather than filled in: **`NOT CHECKED · price_inr_per_night is null as no accommodation was searched`**.

**Every booking link lands in the one PDF.** MIRA cannot ticket, so the nearest useful thing is handing over the operators' own pages - collected into a single *"Book these yourself"* section, deduplicated so a return trip booked as one itinerary is listed once. Export it and you never have to search for those flights again.

![The approval gate](docs/screenshots/03-approval-pdf.png)

The graph pauses on an `interrupt()` before anything financial. Accept it, ask for a change, or ask for a PDF - with the rework budget shown, and the plan itself never touched until you answer.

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
