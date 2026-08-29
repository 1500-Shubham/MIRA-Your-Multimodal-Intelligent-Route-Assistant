# MIRA - Multimodal Intelligent Travel Assistant

> Living document. This is the single source of truth for MIRA's scope, architecture and status. Every change to the graph, state, tools or providers updates this file in the same commit.

Last updated: 2026-08-29

---

## 1. The problem

Planning a multi-leg trip means visiting flight sites, IRCTC, bus platforms, hotel platforms, Maps, trek operators and weather services, then holding all of it in your head at once. Finding any individual option is easy. Composing them into one trip that satisfies every constraint at the same time is not.

> "Bangalore to Kashmir, 6 days, 2 people, under Rs 60,000. We prefer scenic places and don't want more than 8 hours of travel on any single day."

That is a constrained optimisation problem, not a search problem. MIRA treats it as one.

## 2. What MIRA does

1. Extracts structured preferences from a conversational request.
2. Decomposes the trip into legs and stops.
3. Researches transport, stay and activity options in parallel, through MCP tools.
4. Filters against hard constraints, then scores the survivors deterministically against preference-derived weights.
5. Assembles a day-wise itinerary using real distances and travel times.
6. Validates the itinerary arithmetically and repairs it if it fails.
7. Generates an illustrated travel guide PDF.
8. Stops at a human approval gate before anything financial.

## 3. Status

| Phase | Scope | State |
| --- | --- | --- |
| 0. Scaffold | Repo structure, conventions, docs, skills | Done |
| 1. Foundations | `config/` wiring - settings, Gemini client, LangSmith, checkpointer, health route | Not started |
| 2. Planning core | Preference extraction, trip planner, graph skeleton with checkpointing | Not started |
| 3. Tools + MCP | Travel tools, MCP client and servers, fixture-first data | Not started |
| 4. Optimisation | Weights, constraints, Pareto filtering, scoring, selection | Not started |
| 5. Itinerary + validation | Day plan assembly, feasibility checks, bounded repair loop | Not started |
| 6. Multimodal output | Gemini imagery, photo lookup, PDF booklet | Not started |
| 7. HITL | Approval interrupt, resume-after-decision, approval route | Not started |
| 8. Booking handoff | Deep links and booking checklist behind approval | Not started |
| 9. Trip discovery | Proactive matching of upcoming treks and trips to learned preferences | Not started |

Data-source strategy for phase 3 is still open. See section 9.

## 4. Architecture

```
User
  |
FastAPI            backend/main.py, backend/api/
  |
LangGraph graph    backend/agents/graph/trip_graph.py
  |
  +-- preference_extraction
  +-- trip_planner
  +-- parallel research  ---> MCP client ---> MCP servers / tools ---> real APIs or fixtures
  +-- option_evaluation
  +-- optimizer           deterministic, no LLM
  +-- itinerary_generator
  +-- validator           deterministic, bounded repair loop
  +-- approval_gate       interrupt
  +-- presentation        Gemini imagery + PDF
  +-- booking             deep-link handoff only

Global setup - settings, llm, langsmith, checkpointer, logging - in backend/config/
LangSmith traces the whole execution.
```

Nodes stay thin. Anything that is real logic - scoring, validation, fare maths - is a plain function in `utils/` or its own module, so it can be tested without running the graph.

## 5. TripState

Lives in `backend/agents/graph/state.py`. Raw provider payloads stay out of it - keep ids and summaries so state stays small enough to keep passing to the model.

| Key | Holds |
| --- | --- |
| `messages` | Conversation history |
| `preferences` | Structured preferences from extraction |
| `legs` | Ordered origin/destination pairs derived by the planner |
| `stops` | Places where nights are spent, with night counts |
| `transport_options` | Options per leg - parallel-written, needs a reducer |
| `stay_options` | Options per stop - parallel-written, needs a reducer |
| `activity_options` | Activities per stop - parallel-written, needs a reducer |
| `routes` | Distances and durations between consecutive points |
| `weights` | Numeric criterion weights derived from preferences |
| `selections` | Chosen option per leg and stop, with the reason it won |
| `budget` | Committed, remaining and projected totals |
| `itinerary` | Assembled day plans |
| `validation` | Rule results and outstanding repair instructions |
| `repair_count` | Repair loop counter, hard-capped |
| `approval` | Pending decision and the human's answer |
| `artifacts` | Generated image and PDF ids |

## 6. Optimisation

The model never ranks options. The split is deliberate:

- The model reads the request and emits **weights** - "budget is my priority" becomes a high cost weight.
- **Hard filters** run first: budget ceiling, max daily travel hours, transfer limits, arrival-time windows.
- **Pareto filtering** drops dominated options so the score only compares genuine trade-offs.
- **Scoring** is a weighted multi-criteria function over cost, duration, transfers and quality.
- **Selection** picks the winner and records why, which is what the model turns into prose.

This is the part that makes MIRA an agent rather than an LLM wrapper, and the part that can actually be tested.

## 7. Validation

Validation is arithmetic, never a model reading the plan back to itself. Checks include leg time feasibility against the daily cap, geographic ordering across consecutive days, hotel check-in and check-out against arrival and departure times, activity opening hours, and a full recomputation of trip cost against budget.

Failures produce bounded repair instructions that route back to the optimizer. The loop is capped by `repair_count`; on exhaustion MIRA surfaces the unresolved conflict to the user rather than shipping a broken plan.

## 8. Human-in-the-loop

The boundary is between planning and money.

Autonomous: search, compare, optimise, assemble, validate, recommend.
Gated: any selection that commits spend.

`approval_gate` interrupts the graph, the API exposes the pending decision, and the graph resumes with `Command(resume=...)` once a human answers. Nothing past the gate runs without that answer.

## 9. Data sources - the open constraint

India has no free public API for flights, rail or buses, and this is the main risk to phase 3. Current assessment:

| Domain | Realistic option | Notes |
| --- | --- | --- |
| Flights | Amadeus Self-Service, or Google Flights via a search API | Amadeus test env has weak Indian LCC coverage |
| Trains | Unofficial IRCTC mirrors | Official IRCTC access is partner-gated |
| Buses | Aggregator scraping | RedBus has no public API |
| Hotels | Amadeus Hotel Search | Booking and Expedia affiliate programs are gated |
| Maps | OSRM or OpenRouteService, Google Distance Matrix when accuracy matters | Free tiers sufficient early |
| Weather | Open-Meteo | Free, no key |
| Activities | Search plus LLM extraction | No API exists for treks and tours |

Because of this, every tool ships with a fixture path first, reading recorded responses from `backend/data/`. `MIRA_PROVIDER_MODE=fixture` must always run the full pipeline offline. Live calls are added behind the same tool signature without touching the graph.

**Booking is a handoff, not a transaction.** Actually ticketing requires IATA accreditation or IRCTC B2B registration. MIRA's booking phase produces deep links and a booking checklist after human approval. Claiming autonomous booking would be false.

## 10. Multimodal output

Generated images of real places are not trustworthy - a generated Dal Lake does not look like Dal Lake. So the split is: real photography with attribution for actual destinations, and Gemini generation for covers, section art and illustrated route maps. The PDF booklet carries the cover, day-wise plan, routes, stays, transport, cost breakdown and activity recommendations.

## 11. Observability

LangSmith traces every run: LLM calls and prompts, tool calls and their latency, node transitions, intermediate state, token usage and failures. Runs are tagged by trip session so a plan can be replayed end to end. Setup lives in `backend/config/langsmith.py`.

## 12. Repository layout

```
backend/
  main.py           FastAPI entrypoint
  config/           settings · llm · langsmith · checkpointer · logging
  api/              routes
  agents/
    graph/          state.py and the LangGraph graphs
    tools/          travel_tools.py and mcp_client.py
    rag/            retriever.py
  utils/            helpers.py
  notebooks/        per-agent prototyping, created on demand
  data/             fixtures, checkpoints, artifacts
docs/               this document and decision records
.claude/skills/     mira-agent · mira-doc-sync
```

The structure is deliberately flat. New folders appear when a real file needs one, not in advance.

## 13. Decision log

| Date | Decision | Why |
| --- | --- | --- |
| 2026-08-29 | Backend and AI only; frontend deferred | The API is the product surface until the agent works end to end |
| 2026-08-29 | `backend/` and future `frontend/` as siblings | Adding a frontend later needs no restructuring |
| 2026-08-29 | Flat structure - `agents/{graph,tools,rag}`, `api`, `config`, `utils` | An earlier deep layered tree was scaffolding for work that had not started; folders now appear only when a file needs one |
| 2026-08-29 | All global setup in `config/` | LLM clients, tracing and the checkpointer are declared once and imported, never constructed inside nodes or routes |
| 2026-08-29 | One agent per file, state and graph together | Matches how the working LangGraph agents in `AI-Engineer/AgenticAI-LangGraph` are written and stays readable |
| 2026-08-29 | Deterministic scoring and validation, no LLM | Testable, explainable, and the core differentiator |
| 2026-08-29 | Fixture-first tools | Indian travel APIs are gated; development cannot depend on them |
| 2026-08-29 | Booking is a deep-link handoff, not a transaction | Real ticketing needs IATA or IRCTC B2B accreditation |
| 2026-08-29 | Real photos for destinations, Gemini for illustration | Generated images of real landmarks are inaccurate |
| 2026-08-29 | Raw payloads out of graph state | Full search results in TripState would blow up context |
| 2026-08-29 | Every agent prototyped in a notebook first | Faster iteration than restarting the API on every change |
| 2026-08-29 | Single-line comments only, project-wide | Explanation belongs in this document, not scattered in source |

## 14. Open questions

- Which flight source goes live first, and is search-API extraction acceptable for the demo?
- Does the trip session need its own store, or is the LangGraph checkpointer enough?
- Does trip discovery need a user profile store, or is it derived from past sessions?
- PDF via reportlab directly, or HTML templates through a converter?
