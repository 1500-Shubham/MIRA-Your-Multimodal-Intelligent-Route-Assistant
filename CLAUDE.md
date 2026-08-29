# MIRA - working agreement

MIRA is an agentic travel planner: FastAPI backend, LangGraph orchestration, MCP tools, Gemini for language and imagery. Read [docs/PROJECT.md](docs/PROJECT.md) before any non-trivial change - it is the single source of truth for scope, architecture and status.

## Layout

```
backend/
  main.py           FastAPI entrypoint
  config/           all global setup - settings, llm, langsmith, checkpointer, logging
  api/              routes
  agents/
    graph/          state and the LangGraph graphs
    tools/          tools the model calls, plus MCP client wiring
    rag/            retrieval over destination knowledge
  utils/            small pure helpers
  notebooks/        created per agent, on demand
  data/             fixtures, checkpoints, generated artifacts
```

Keep it flat. Add a folder only when a real file needs it - do not pre-create structure for work that has not started.

## Non-negotiables

**Comments are one line.** Every comment in this repo is a single line. No block comments, no multi-line docstrings, no banner separators, no commented-out code. One `#` line where the name does not already say it. If it needs a paragraph, it belongs in `docs/PROJECT.md`.

**Notebook first.** Every agent is prototyped in `backend/notebooks/` before it becomes a module. Build it there until it works, move it into `agents/`, import it back into the notebook and re-run to confirm nothing changed.

**One agent, one file.** An agent keeps its state, nodes and graph together in a single readable module under `agents/graph/`. Split only when the file genuinely stops being readable.

**Global setup lives in `config/`.** Model clients, tracing, checkpointer, settings and logging are declared once there and imported everywhere. Never construct an LLM client, a checkpointer or a tracer inside a node or a route.

**Update the doc.** Any change to the graph, state, tools or phase status updates `docs/PROJECT.md` in the same change. Architectural choices get a Decision Log row.

**No LLM in scoring or validation.** The model extracts preference weights and writes explanations. Ranking options and deciding whether an itinerary is feasible is deterministic, testable code.

**Fixtures are the default.** `MIRA_PROVIDER_MODE=fixture` must always run the whole pipeline with zero travel API credentials. Never write a path that only works against a live API.

**Backend only for now.** No frontend work until the backend and agents are done.

## Conventions

- Async for anything doing IO - tools, routes, MCP calls.
- Money as integer paise, never floats. Datetimes timezone-aware.
- State keys written by parallel branches need a reducer, or the run fails at runtime.
- Raw provider payloads stay out of graph state - keep ids and summaries.
- New settings go in `config/settings.py` and `backend/.env.example` together.
- Routes parse and delegate; they hold no planning logic.

## Commands

```bash
make install     # pip install -r backend/requirements.txt
make run         # uvicorn on :8000
make notebook    # jupyter lab in backend/notebooks
```
