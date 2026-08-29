# MIRA

Multimodal Intelligent Travel Assistant - an agentic trip planner that researches real transport, stay and activity options, optimises them against stated constraints, and produces a day-wise itinerary plus an illustrated travel guide.

Full specification, architecture and current status live in [docs/PROJECT.md](docs/PROJECT.md). That document is the single source of truth and is kept up to date as the project evolves.

## Quick start

```bash
make install
cp backend/.env.example backend/.env   # add GOOGLE_API_KEY
make run                               # http://localhost:8000/docs
```

`MIRA_PROVIDER_MODE=fixture` is the default, so the pipeline runs offline without travel API credentials.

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
bruno/          API collection (Bruno) - open the folder, or `npx @usebruno/cli run --env local`
docs/           living project documentation
.claude/skills/ project skills
```
