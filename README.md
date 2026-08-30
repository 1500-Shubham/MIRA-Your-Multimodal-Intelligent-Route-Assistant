# MIRA

Multimodal Intelligent Travel Assistant - an agentic trip planner that researches real transport, stay and activity options, optimises them against stated constraints, and produces a day-wise itinerary plus an illustrated travel guide.

Full specification, architecture and current status live in [docs/PROJECT.md](docs/PROJECT.md). That document is the single source of truth and is kept up to date as the project evolves.

## Quick start

Two processes: the API, and the web UI that talks to it.

```bash
# 1. API
make install
cp backend/.env.example .env   # note: the repo ROOT, which is where settings.py reads it from
                               # add GOOGLE_API_KEY, then set MIRA_PORT to taste
make run                       # http://127.0.0.1:$MIRA_PORT/docs

# 2. UI, in a second terminal
make ui-install
make ui                        # http://localhost:5173
```

`MIRA_PROVIDER_MODE=fixture` is the default, so the pipeline runs offline without travel API credentials.

The UI proxies `/api` to the backend, so the browser only ever sees one origin. The proxy target
defaults to `http://127.0.0.1:3000` - if `MIRA_PORT` is anything else, start the UI with
`MIRA_API=http://127.0.0.1:<port> npm run dev`, or set `MIRA_CORS_ORIGINS` and point
`VITE_API_BASE` straight at the backend instead.

## Layout

```
backend/
  main.py       FastAPI entrypoint
  config/       settings, llm, langsmith, checkpointer, logging
  api/          routes
  agents/       graph/ · tools/ · rag/
  utils/        shared helpers
  notebooks/    per-agent prototyping, created on demand
  data/         fixtures, checkpoints, artifacts
frontend/       Vite + React UI - streaming chat, thread sidebar, HITL gate, inline PDF viewer
bruno/          API collection (Bruno) - open the folder, or `npx @usebruno/cli run --env local`
docs/           living project documentation
.claude/skills/ project skills
```
