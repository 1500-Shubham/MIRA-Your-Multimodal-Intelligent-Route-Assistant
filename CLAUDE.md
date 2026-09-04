# MIRA - working agreement

MIRA is an agentic travel planner: FastAPI backend, LangGraph orchestration, MCP tools, Gemini for language and imagery. Read [docs/PROJECT.md](docs/PROJECT.md) before any non-trivial change - it is the single source of truth for scope, architecture and status.

## Layout

```
backend/
  main.py           FastAPI entrypoint
  config/           settings and logging - only what is genuinely global
  api/              routes
  agents/
    graph/          state, typed boundary payloads, and the LangGraph graphs
    tools/          tools the model calls, plus MCP client wiring
    rag/            retrieval over destination knowledge
  utils/            small pure helpers
  notebooks/        created per agent, on demand
  data/             fixtures, checkpoints, generated artifacts
bruno/              API collection - one .bru file per request
```

Keep it flat. Add a folder only when a real file needs it - do not pre-create structure for work that has not started.

## Non-negotiables

**Comments are one line.** Every comment in this repo is a single line. No block comments, no multi-line docstrings, no banner separators, no commented-out code. One `#` line where the name does not already say it. If it needs a paragraph, it belongs in `docs/PROJECT.md`.

**Notebook first.** Every agent is prototyped in `backend/notebooks/` before it becomes a module. Build it there until it works, then move it into `agents/`.

**A notebook is a self-contained replica, never a thin client over the package.** State, prompts, helpers, tools, nodes and routers are all declared in the notebook itself. It must not `import` from `agents/`, `utils/` or `config/` - a notebook that imports the modules can only watch the graph, and the point of the notebook is to be able to edit any piece of it in place and re-run. Configuration still comes from `.env`, and the MCP servers under `mcp_servers/` still run as real subprocesses; those are separate processes, not imports.

The trade is drift, so pay for it explicitly: the last cell is a drift check that imports the modules purely to assert the replica still matches - prompt text, state field names, and pure-helper output on the same input. Everything above it stays import-free. When the module and the notebook disagree, the module wins and the notebook gets reconciled in the same change.

**One agent, one file.** An agent keeps its state, nodes and graph together in a single readable module under `agents/graph/`. Split only when the file genuinely stops being readable.

**`.env` is the only place configuration is declared.** `config/settings.py` is a typed contract over it, not a second copy of it: every field is required and **no field has a default**. A value that appears in both the class and `.env` is a bug waiting to happen. Adding a setting means adding it to `settings.py` and `backend/.env.example` and your own `.env`.

`load_dotenv` runs at import there too, so every value also lands in `os.environ` and anything that self-configures from the environment - LangSmith above all - needs no wiring code. Never write a module whose job is to copy settings into `os.environ`.

**`config/` holds only what is genuinely global** - settings and logging. The model and the checkpointer belong to the agent that uses them, declared at the top of that agent's own file, because different agents want different models, temperatures and persistence. Import `settings` for the defaults; override per agent where it matters.

**Never construct a model client inside a node function.** Declare it once at module level in the agent file. A client built per invocation re-reads credentials and re-establishes transport on every turn.

**Update the doc.** Any change to the graph, state, tools or phase status updates `docs/PROJECT.md` in the same change. Architectural choices get a Decision Log row.

**No LLM in scoring or validation.** The model extracts preference weights and writes explanations. Ranking options and deciding whether an itinerary is feasible is deterministic, testable code.

**Fixtures are the default.** `MIRA_PROVIDER_MODE=fixture` must always run the whole pipeline with zero travel API credentials. Never write a path that only works against a live API.

**Backend only for now.** No frontend work until the backend and agents are done.

## Conventions

- Async everywhere for IO - tools, routes, MCP calls, checkpointer. The graph is compiled once in the FastAPI lifespan and reached via `request.app.state.graph`; never build it at import.
- Any prompt reasoning about dates carries `<<TODAY>>` and goes through `stamp_today()` - the model has no clock and will plan for a past year.
- Prompts live in `agents/prompts.py`, never inline in a node. Prepend the system message at invoke time rather than writing it into state.
- Money as integer paise, never floats. Datetimes timezone-aware.
- State keys written by parallel branches need a reducer, or the run fails at runtime.
- Raw provider payloads stay out of graph state - keep ids and summaries.
- New settings go in `config/settings.py` and `backend/.env.example` together.
- Routes parse and delegate; they hold no planning logic.
- Every new endpoint gets a `.bru` request in `bruno/` with asserts, added in the same change.
- A new MCP server goes in `MCP_SERVERS`; anything with an outward side effect goes in `EXCLUDED_TOOLS` so the model cannot call it.
- With tools bound, Gemini returns content blocks, not a string - always pass message content through `text_of()` from `utils/helpers.py` before returning it.
- A node that only writes prose gets no tools bound. If it can emit a tool call as its last message, the user gets an empty reply.
- Anything crossing the graph/HTTP boundary is a pydantic model in `agents/graph/state.py`, never a loose dict - it has to appear in the OpenAPI schema.
- Never ask the model for a number that can be derived from numbers it already gave you. Totals, sums and counts are computed in `utils/helpers.py`.
- When the model must produce data rather than conversation, use `with_structured_output`. Prose that later gets parsed is a bug waiting to happen; render prose from the structure, never the reverse.
- State read back from a checkpoint may predate the current schema. Coerce before validating, so a schema change degrades old threads rather than returning 500.
- Actions taken on the traveller's behalf - writing files, and later booking - live in their own node behind an explicit route, never as a tool the model may call at will.
- Gemini intermittently returns empty candidates. Any node calling the model goes through the retry helper, never a bare `ainvoke`.

## Commands

```bash
make install     # pip install -r backend/requirements.txt
make run         # python main.py - host, port and reload come from .env
make notebook    # jupyter lab in backend/notebooks
```
