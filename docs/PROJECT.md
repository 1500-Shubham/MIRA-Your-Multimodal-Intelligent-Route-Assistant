# MIRA - Multimodal Intelligent Travel Assistant

> Living document. This is the single source of truth for MIRA's scope, architecture and status. Every change to the graph, state, tools or providers updates this file in the same commit.

Last updated: 2026-09-04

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
| 1. Foundations | `config/` wiring - settings, Gemini client, LangSmith, checkpointer, health route, basic chat graph | Done |
| 2. Planning core | Preference extraction, trip planner, graph skeleton with checkpointing | Not started |
| 3. Tools + MCP | Travel tools, MCP client and servers | In progress - flights, maps, weather live; stays location-only; trains need a key; buses blocked |
| 4. Optimisation | Weights, constraints, Pareto filtering, scoring, selection | Not started |
| 5. Itinerary + validation | Day plan assembly, feasibility checks, bounded repair loop | In progress - itinerary node live; validation not started |
| 6. Multimodal output | Gemini imagery, photo lookup, PDF booklet | In progress - PDF export live; imagery not started |
| 7. HITL | Approval interrupt, resume-after-decision, approval route | Done - `interrupt()` after every plan, rework capped at 3, resumed through `/chat` |
| 8. Booking handoff | Deep links and booking checklist behind approval | Not started |
| 10. Web UI | React chat surface over the streaming endpoint - threads, HITL gate, inline PDF | In progress - chat, thread list, approval gate and PDF viewer live; itinerary map view not started |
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
  +-- chat_node  <-> tools        ReAct loop over flights, maps, weather, stays
  +-- route_after_chat           tools | itinerary | export | END
  |                               plans only when PlanReadiness has destination + dates + an explicit ask
  +-- itinerary                  structured Itinerary via with_structured_output, no tools bound
  +-- route_after_itinerary      approval | END - an empty plan is never parked for approval
  +-- approval                   interrupt() - the traveller accepts, reworks or exports
  +-- route_after_approval       chat_node (rework, capped at 3) | export | END
  +-- export                     PDF today, more formats later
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

## 5. State

Lives in `backend/agents/graph/state.py`.

Today it holds `ChatState` - a `messages` list with the `add_messages` reducer, plus `itinerary`, `revisions`, `decision` and `artifact`.

The typed payloads live beside it in `agents/graph/state.py`, because they cross the graph/HTTP boundary and have to appear in the OpenAPI schema:

| Model | Carries |
| --- | --- |
| `Itinerary` | `title`, `travellers`, `days`, `total_travel_hours`, `total_transport_cost_inr`, `notes` |
| `DayPlan` | `day`, `date`, `summary`, `legs`, `stay`, `activities`, `weather`, `travel_hours` |
| `TravelLeg` | `mode`, `origin`, `destination`, `depart`, `arrive`, `duration_hours`, `distance_km`, `cost_inr`, `operator`, `reference`, `booking_url` - Kiwi's own booking link, carried through to the reply and the PDF |
| `Stay` | `name`, `kind`, `area`, `price_inr_per_night`, `note` |
| `ApprovalRequest` | the interrupt body - `question`, `itinerary`, `revisions_used`, `revisions_left` |
| `Artifact` | `file`, `path`, `bytes` |

**Totals are computed, not asked for.** `normalise_itinerary` in `utils/helpers.py` recomputes `travel_hours` per day from its legs, `total_travel_hours` from the days, and `total_transport_cost_inr` from the legs that carry a price, and renumbers the days. The model supplies facts; arithmetic over those facts is code. This is the first piece of the validation layer.

**The structured plan is the source of truth.** The prose the traveller reads and the PDF are both rendered from it - `render_itinerary` in `utils/helpers.py` and `itinerary_to_pdf` in `agents/tools/export_tools.py`. Nothing parses the model's prose any more. `TripState` below is the phase 2 target; raw provider payloads stay out of it, so it carries ids and summaries rather than full search results.

Two ways to read state back out of the checkpointer, and they are not interchangeable:

| Call | Returns |
| --- | --- |
| `graph.get_state(config)` | One snapshot, the latest. Its `values["messages"]` is the whole conversation, because `add_messages` accumulates |
| `graph.get_state_history(config)` | Every checkpoint, newest first - each one holding the full message list as it stood then |

`GET /state/{thread_id}` uses `get_state`. History is for time travel and for inspecting a paused graph, not for listing messages: a four-message thread has six checkpoints, and summing messages across them gives twelve.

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

Verified by connecting to each source, not by reading marketing pages.

| Domain | Status | Source |
| --- | --- | --- |
| Flights | **Live** | `https://mcp.kiwi.com` - Kiwi's public MCP server, no credentials. Real IndiGo and Air India fares in INR, plus a `bookingUrl` |
| Maps | **Live** | Our own MCP server over Nominatim and OSRM. No key. Chandigarh→Manali returns 271 km, 3.9 h |
| Weather | **Live** | Our own MCP server over Open-Meteo. No key. Forecast to 16 days, historical averages beyond that |
| Stays | **Partial** | Our own MCP server over OpenStreetMap Overpass. No key. Real, correctly located hotels and guest houses - **but no prices and no availability** |
| Trains | Needs a key | erail.in issues one on free signup; RapidAPI mirrors are the alternative. Both unaffiliated with Indian Railways |
| Buses | **Blocked** | RedBus and AbhiBus are B2B only, reached through aggregators that require travel-agent registration |
| Activities | Not started | No API exists for treks and tours; search plus extraction |

Four of the seven run with **zero credentials**, which is what keeps the offline guarantee real.

**The stays gap is the one to watch.** OpenStreetMap gives us genuine hotels in the right places, which is enough to build geography and shortlists on, but the itinerary cannot cost a night's stay from it. The `find_stays` tool description forbids the model from inventing a rate, and it obeys - it says prices need checking directly. Closing this properly needs a commercial API; the free options seen so far are trial credits rather than a free tier.

**Amadeus Self-Service is dead.** Announced 9 February 2026, decommissioned 17 July 2026, keys disabled. Only Enterprise keeps access, and Kiwi's Tequila API is invitation-only. Every guide still recommending either is out of date.

**Booking stays a handoff, not a transaction.** Ticketing needs IATA accreditation or IRCTC B2B registration, so MIRA never buys anything. Kiwi returns a `bookingUrl` per itinerary; it lands on `TravelLeg.booking_url`, appears under each leg in the reply, and gets its own "Book these yourself" section in the PDF as a clickable link. A return trip booked as one Kiwi itinerary shares one link across both legs, so `booking_links` in `utils/helpers.py` deduplicates before rendering. The traveller completes the purchase on the operator's own page.

## 10. Multimodal output

Generated images of real places are not trustworthy - a generated Dal Lake does not look like Dal Lake. So the split is: real photography with attribution for actual destinations, and Gemini generation for covers, section art and illustrated route maps. The PDF booklet carries the cover, day-wise plan, routes, stays, transport, cost breakdown and activity recommendations.

## 11. Observability

LangSmith traces every run: LLM calls and prompts, tool calls and their latency, node transitions, intermediate state, token usage and failures.

There is no tracing setup code. `config/settings.py` calls `load_dotenv` at import, so the `LANGSMITH_*` values in `.env` reach `os.environ` and LangSmith configures itself. A chat call currently produces this span tree in the `MIRA` project:

```
LangGraph                4.1s
  chat_node              3.6s
    ChatGoogleGenerativeAI  3.6s
```

## 12. Repository layout

```
backend/
  main.py           FastAPI entrypoint, and how the server is run
  config/           settings · logging
  api/              routes.py - health, chat
  mcp_servers/      MCP servers MIRA owns - maps · weather · stays, plus common.py
  agents/
    prompts.py      system prompts, versioned with the code
    graph/          state.py · chat_graph.py - each agent declares its own model
    tools/          mcp_client.py - MCP server config and tool filtering
    rag/            retriever.py
  utils/            helpers.py
  notebooks/        01_basic_chat.ipynb · 02_third_party_tools.ipynb
  data/             sqlite checkpoints, fixtures, artifacts
frontend/           Vite + React UI - see below
  src/api/          typed client and the SSE reader
  src/store/        zustand store; thread list in localStorage, messages from the graph
  src/components/   Scene (r3f globe) · Sidebar · Message · ToolTrail · ApprovalGate · ItineraryCard · PdfViewer
bruno/              API collection, one .bru per request
docs/               this document
.claude/skills/     mira-agent · mira-doc-sync
```

### Running it

`make run` is `cd backend && python main.py`. `main.py` calls `uvicorn.run` itself, taking host, port and reload from `.env` via settings, so changing `MIRA_PORT` needs no code edit - but `bruno/environments/local.bru` has to be pointed at the same port by hand. Running from inside `backend/` is deliberate - `backend/` has no `__init__.py`, so modules import as `config.settings` and `agents.graph.chat_graph` with `backend/` as the working directory.

| Endpoint | Does |
| --- | --- |
| `GET /health` | Reports status, active model, provider mode, and the tracing state and project |
| `POST /chat` | Runs the graph for a `thread_id`. Returns reply, turns, this turn's `tool_calls`, `itinerary`, `revisions`, `decision`, `artifact`, and `pending_approval` when the graph is parked at the gate. **If the thread is parked, the message is treated as the answer to the gate** and resumed with `Command(resume=...)` rather than starting a new turn |
| `POST /chat/stream` | The same turn as `/chat`, delivered as server-sent events. One JSON object per `data:` line, typed `phase`, `tool_start`, `tool_end`, `token`, `done` or `error`. Only `chat_node` streams prose - every other model call is structured output. The `done` frame carries the identical `ChatResponse` body `/chat` would return |
| `GET /state/{thread_id}` | Returns the conversation stored in the checkpointer for that thread |
| `GET /tools` | Every tool the MCP servers expose, and whether it is bound to the model |
| `GET /artifacts/{filename}` | Downloads an exported PDF; paths outside the artifacts directory are refused |

Passing the same `thread_id` replays that conversation from the SQLite checkpointer, so history survives restarts.

### Exercising the API

`bruno/` is a [Bruno](https://usebruno.com) collection - plain `.bru` text files, so requests diff and review like code instead of living in someone's Postman account. Open the folder in the Bruno app, pick the `local` environment, or run it headless:

```bash
cd bruno && npx @usebruno/cli run --env local -r
```

Three folders, two different jobs:

| Folder | Job | Thread |
| --- | --- | --- |
| `Health` | Is it up, which servers loaded | - |
| `Tools` | One request per behaviour, each asserting **which tool the model reached for** | fresh per request, generated in a pre-request script |
| `Chat` | The whole graph through one endpoint, re-sent by hand until a plan appears | sticky `{{threadId}}` from the environment |

`Tools` is the regression suite: `search-flight` resolves Goa to GOI not Genoa, `road_route` is called instead of answering from memory, near-term weather uses forecast and far-future uses seasonal, `find_stays` never quotes a price, background questions touch no tool, and a one-off lookup leaves `itinerary` null.

`Chat/01-converse` is the one to re-send. Its `thread_id` comes from the environment rather than a script, so each send continues the same conversation - MIRA gathers over several turns, answering with `itinerary: null` until it has enough, then the itinerary node fires. Change `threadId` in the environment to start a fresh conversation.

**These tests assert model behaviour, so they are not fully deterministic.** Tool choice varies run to run: `09-itinerary` once gathered road and weather but skipped `find_stays` despite the request saying "include where to stay", and wrote a plan anyway. Assertions that pin an exact tool set will flake; assert that the model gathered, and let the validation node catch a plan with a missing piece.

## 10. Multimodal output

Generated images of real places are not trustworthy - a generated Dal Lake does not look like Dal Lake. So the split is: real photography with attribution for actual destinations, and Gemini generation for covers, section art and illustrated route maps. The PDF booklet carries the cover, day-wise plan, routes, stays, transport, cost breakdown and activity recommendations.

## 11. Observability

LangSmith traces every run: LLM calls and prompts, tool calls and their latency, node transitions, intermediate state, token usage and failures.

There is no tracing setup code. `config/settings.py` calls `load_dotenv` at import, so the `LANGSMITH_*` values in `.env` reach `os.environ` and LangSmith configures itself. A chat call currently produces this span tree in the `MIRA` project:

```
LangGraph                4.1s
  chat_node              3.6s
    ChatGoogleGenerativeAI  3.6s
```

## 12. Repository layout

```
backend/
  main.py           FastAPI entrypoint, and how the server is run
  config/           settings · logging
  api/              routes.py - health, chat
  mcp_servers/      MCP servers MIRA owns - maps · weather · stays, plus common.py
  agents/
    prompts.py      system prompts, versioned with the code
    graph/          state.py · chat_graph.py - each agent declares its own model
    tools/          mcp_client.py - MCP server config and tool filtering
    rag/            retriever.py
  utils/            helpers.py
  notebooks/        01_basic_chat.ipynb · 02_third_party_tools.ipynb
  data/             sqlite checkpoints, fixtures, artifacts
frontend/           Vite + React UI - see below
  src/api/          typed client and the SSE reader
  src/store/        zustand store; thread list in localStorage, messages from the graph
  src/components/   Scene (r3f globe) · Sidebar · Message · ToolTrail · ApprovalGate · ItineraryCard · PdfViewer
bruno/              API collection, one .bru per request
docs/               this document
.claude/skills/     mira-agent · mira-doc-sync
```

### Running it

`make run` is `cd backend && python main.py`. `main.py` calls `uvicorn.run` itself, taking host, port and reload from `.env` via settings, so changing `MIRA_PORT` needs no code edit - but `bruno/environments/local.bru` has to be pointed at the same port by hand. Running from inside `backend/` is deliberate - `backend/` has no `__init__.py`, so modules import as `config.settings` and `agents.graph.chat_graph` with `backend/` as the working directory.

| Endpoint | Does |
| --- | --- |
| `GET /health` | Reports status, active model, provider mode, and the tracing state and project |
| `POST /chat` | Runs the graph for a `thread_id`. Returns reply, turns, this turn's `tool_calls`, `itinerary`, `revisions`, `decision`, `artifact`, and `pending_approval` when the graph is parked at the gate. **If the thread is parked, the message is treated as the answer to the gate** and resumed with `Command(resume=...)` rather than starting a new turn |
| `POST /chat/stream` | The same turn as `/chat`, delivered as server-sent events. One JSON object per `data:` line, typed `phase`, `tool_start`, `tool_end`, `token`, `done` or `error`. Only `chat_node` streams prose - every other model call is structured output. The `done` frame carries the identical `ChatResponse` body `/chat` would return |
| `GET /state/{thread_id}` | Returns the conversation stored in the checkpointer for that thread |
| `GET /tools` | Every tool the MCP servers expose, and whether it is bound to the model |
| `GET /artifacts/{filename}` | Downloads an exported PDF; paths outside the artifacts directory are refused |

Passing the same `thread_id` replays that conversation from the SQLite checkpointer, so history survives restarts.

### Exercising the API

`bruno/` is a [Bruno](https://usebruno.com) collection - plain `.bru` text files, so requests diff and review like code instead of living in someone's Postman account. Open the folder in the Bruno app, pick the `local` environment, or run the whole thing headless:

```bash
cd bruno && npx @usebruno/cli run --env local -r
```

The requests are a sequence, not isolated calls. `Chat/01` generates a fresh `threadId` in a pre-request script and sends the first turn; `Chat/02` reuses that id and asserts the reply still contains the name; `State` then reads the same thread back out of SQLite and asserts the roles come back as `human, ai, human, ai`. So the collection is a real regression check on checkpointing rather than a way to fire requests by hand. Running `Chat/02` or `State` alone fails, because `{{threadId}}` only exists once `Chat/01` has run.

`Tools/tools` asserts `search-flight` is bound and `feedback-to-devs` is not, so nobody can quietly expose the feedback channel to the model. Every new endpoint gets a `.bru` request with asserts.

The structure is deliberately flat. New folders appear when a real file needs one, not in advance.

## 13. Decision log

| Date | Decision | Why |
| --- | --- | --- |
| 2026-09-04 | A notebook is a self-contained replica of the agent, not a thin client over the package | The workflow is notebook first, then migrate into modules, and a notebook that imports `agents/` can only watch the graph run. Declaring state, prompts, helpers, tools, nodes and routers inline means any piece can be edited in place and re-run. The cost is drift, paid for by a final drift-check cell that imports the modules purely to assert prompt text, state field names and pure-helper output still match - 15 checks, and it caught a real mismatch the first time it ran |
| 2026-09-04 | `MIRA_THINKING_BUDGET` pins the gemini-2.5 thinking budget instead of leaving it dynamic | With the budget unset, `gemini-2.5-flash` returned an empty candidate on 5 of 6 calls once tools were bound - zero output tokens, `finish_reason` STOP, no safety block, and fine with no tools at all. Any explicit budget succeeded 6/6. This is what the "intermittently empty" retry had been papering over |
| 2026-09-04 | Prose is streamed on a `PROSE_TAG`, not on `langgraph_node` - supersedes the 2026-08-30 row below | A conditional edge runs inside its node's context, so the `PlanReadiness` classifier carried `langgraph_node == "chat_node"` and its structured output was streamed to the browser: the traveller watched `{"wants_plan": false, ...}` append itself to the reply. Only the conversational call in `_ask` now carries the tag |
| 2026-09-04 | `text_of` keeps bare string parts, not only dict blocks | Gemini returns a mixed content list - one dict block carrying the thinking signature, then plain strings. Dropping the strings truncated a 229-character answer to 53, mid-word, everywhere `/state` and `/chat` render a reply. It runs at read time, so the fix repairs threads already in the checkpoint |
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
| 2026-08-30 | Streaming added as `/chat/stream`, `/chat` kept | The UI needs tool activity as it happens; Bruno and any non-browser client keep a plain request/response endpoint, and both share one response builder so they cannot drift |
| 2026-08-30 | Only `chat_node` streams tokens, filtered on `langgraph_node` | Every other model call is `with_structured_output`, whose chunks are tool-call arguments rather than prose the traveller should see |
| 2026-08-30 | UI reconciles from `/state` after every turn | The checkpoint is the record; replaying it after the stream closes means the transcript can never drift from what SQLite holds |
| 2026-08-30 | Thread list in `localStorage`, not a new endpoint | There is no sign-in, and the id is all that is needed to replay a thread; a titles table would be state the graph does not own |
| 2026-08-30 | Vite dev proxy for `/api`, CORS declared anyway | The browser sees one origin in development; `MIRA_CORS_ORIGINS` covers serving the built UI from somewhere else |
| 2026-08-29 | Every agent prototyped in a notebook first | Faster iteration than restarting the API on every change |
| 2026-08-29 | Single-line comments only, project-wide | Explanation belongs in this document, not scattered in source |
| 2026-08-29 | Model and checkpointer declared per agent, not in `config/` | Different agents need different models, temperatures and persistence; `config/` keeps only settings and logging, which really are global |
| 2026-08-29 | All configuration in `.env`, loaded once by `config/settings.py` | `load_dotenv` at import means self-configuring libraries need no wiring; a `config/langsmith.py` that copied settings into `os.environ` was deleted as redundant |
| 2026-08-29 | `Settings` has no defaults - every field required | Defaults in the class duplicated the values in `.env.example`, so the two could silently drift. The class is now a typed contract that fails at startup on a missing or misspelled key, and `.env` alone holds values |
| 2026-08-29 | Kiwi.com's public MCP server for flight search | Verified working on Indian domestic routes with no credentials, returns booking links, and is genuinely MCP - which is the architecture MIRA is arguing for |
| 2026-08-29 | Bruno for the API collection, committed to the repo | `.bru` files are plain text, so requests are reviewable in a diff and runnable in CI, unlike a Postman workspace |
| 2026-08-29 | Paths in `.env` are relative to the repo root, resolved in `settings` | The server runs from `backend/` and notebooks from `backend/notebooks/`; a validator makes the checkpoint path absolute so both see the same database |
| 2026-08-29 | Server runs via `python main.py`, not a uvicorn CLI invocation | Host, port and reload come from `.env` like everything else instead of being hardcoded in a Makefile |
| 2026-08-29 | Routes and the graph are async, on `AsyncSqliteSaver` | MCP tools are async, so the sync `SqliteSaver` had to go. This supersedes the earlier sync-routes decision |
| 2026-08-29 | The graph is built once in the FastAPI lifespan, not at import | Loading MCP tools is an await, and `AsyncSqliteSaver` owns a connection that must be closed on shutdown. Routes reach it through `request.app.state.graph` |
| 2026-08-29 | Bruno splits into `Tools` behaviour tests and one `Chat` conversation request | The two have opposite needs: behaviour tests want a fresh thread each time and strict assertions, conversation wants a sticky thread and no assertions getting in the way |
| 2026-08-29 | Bruno assertions check that the model gathered, not which exact tools it used | Tool choice is non-deterministic. A run that skipped `find_stays` on an explicit "include where to stay" failed a strict assertion - the useful signal is a missing piece in the plan, which belongs to validation, not to a flaky test |
| 2026-08-30 | Every prompt that reasons about dates is stamped with today's date | The model has no clock. Asked for "15 December" it searched 15 December 2024, then produced a "plan" whose only content was a refusal that the date was in the past. `stamp_today` fills `<<TODAY>>` at call time, and the prompt says a bare date means the next time that date occurs |
| 2026-08-30 | The plan gate reads the conversation, not one message, and demands destination plus dates | Classifying a single message treated "I am thinking about a trip to Manali" as a planning request, so MIRA planned on nothing and then read every follow-up detail as a revision, burning the cap. `PlanReadiness` reads the recent transcript and holds until the traveller has actually asked and the basics are known |
| 2026-08-30 | Requirement gathering is scoped to planning, never to lookups | The first version of that rule made "name three places to stay in Manali" ask for travel dates instead of calling `find_stays`. Direct questions are answered with tools; only a full trip plan waits for the basics |
| 2026-08-30 | An empty or refusing plan routes past approval | The refusal above still parked the thread at the approval gate, asking the traveller to approve a plan with no days in it |
| 2026-08-30 | Booking links are carried through to the reply and the PDF, deduplicated | The whole plan is useless if the traveller cannot act on it. MIRA cannot ticket, so the nearest useful thing is handing over the operator's own link. One Kiwi itinerary covers both directions of a return trip, so the same URL on two legs is listed once |
| 2026-08-30 | Itinerary totals are recomputed in code, never taken from the model | A run filled every day's `travel_hours` correctly but left `total_travel_hours` at 0, so the plan claimed no travel across 7.8 hours of driving. Structured output made it detectable; `normalise_itinerary` makes it impossible |
| 2026-08-30 | The itinerary node uses `with_structured_output(Itinerary)`, not prose | Prose varied 457 to 1091 characters across identical requests and had to be regex-parsed for the PDF. The structured call returned an identical 3-day, 2-leg plan on 3 of 3 probes. It also gives the validation node real numbers instead of text to grep |
| 2026-08-30 | Prose and PDF are rendered from the structured plan, never parsed back out | One direction only. The old PDF builder guessed headings from markdown shape, which breaks the moment the model formats differently |
| 2026-08-30 | Values read from a checkpoint are coerced before validation | Threads written before `itinerary` became structured hold prose. Validating them against the new model returned HTTP 500 on `/state`. `as_itinerary` drops anything that is not a dict, so a schema change degrades old threads instead of breaking them |
| 2026-08-30 | Approval is an `interrupt()` resumed through `/chat`, not a separate endpoint | The traveller is already conversing on a thread; a parked thread means the next message is the answer. One endpoint keeps the client trivial |
| 2026-08-30 | The interrupt body is a typed `ApprovalRequest`, not a loose dict | It crosses the graph/HTTP boundary, so it appears in the OpenAPI schema and clients can rely on `revisions_left` rather than guessing |
| 2026-08-30 | Rework is capped at `MAX_REVISIONS = 3` | Without a cap a dissatisfied traveller loops forever, each pass costing tool calls and tokens. At the cap MIRA says so and the plan stands; export is still offered |
| 2026-08-30 | `route_after_chat` re-plans when `decision == "revise"` | First cut only re-planned if the turn used a tool, so a rework needing no new data ended the graph silently and the revision counter froze at 1. The cap never bit |
| 2026-08-30 | Export is its own node holding export tools, not a tool bound to `chat_node` | Writing a file is an action on the traveller's behalf, reached by an explicit route rather than at the model's discretion. More formats attach to this node |
| 2026-08-29 | The itinerary node runs behind two gates, not on every turn | A single fare lookup or a general question has nothing to plan. The turn must have used a travel tool, and a small structured classification must say the user asked for a journey. Otherwise every message pays for an unwanted plan |
| 2026-08-29 | The itinerary node has no tools bound | It may only write prose from what `chat_node` already gathered. With tools bound it could emit a tool call as its final message, leaving the user with an empty reply, and it could fetch facts nobody validated |
| 2026-08-29 | The itinerary instruction is a trailing `HumanMessage`, not a `SystemMessage` | A trailing system message produced a two-line sign-off instead of a plan. As a human turn it reads as "now write the plan" and works |
| 2026-08-29 | `chat_node` retries empty model responses, then raises | Gemini intermittently returns a candidate with no text, no tool call and zero output tokens. Measured 6/6 empty in one sample, 0/6 in another minutes later. Untreated the user gets a blank reply; raising keeps the failure visible in LangSmith |
| 2026-08-29 | The prompt forbids answering travel facts from memory | Asked about December weather in Manali the model answered -3C to 10C with no tool call, and said it was "based on historical averages". The tool returns 1.9C to 15.9C. It invented numbers and attributed them to data - the exact failure MIRA exists to avoid |
| 2026-08-29 | The system prompt is maintained as one document, not patched incrementally | The bug above was self-inflicted: a new rule saying "call the tool" was added above an older line saying "only search when the user needs live prices, schedules or availability", and the narrower line won. Contradictions in a prompt resolve silently and look like model failure |
| 2026-08-29 | We write our own MCP servers for maps, weather and stays | Nominatim, OSRM, Open-Meteo and Overpass are all free and keyless, so wrapping them ourselves beats trusting a third-party server, and building servers is the architecture the project is arguing for |
| 2026-08-29 | Tool descriptions carry the guardrails, not just the schema | `find_stays` states it has no prices, so the model reports that instead of inventing a rate. The description is the only thing the model reads at decision time |
| 2026-08-29 | Geocoding results are cached in `mcp_servers/common.py` | Nominatim's policy is one request per second; a trip touching the same city repeatedly would breach it |
| 2026-08-29 | Prompts live in the repo, not LangSmith Hub, for the MVP | Pulling prompts at startup would break the zero-credential offline guarantee and keep behaviour changes out of git history. LangSmith Hub stays available for iterating in the Playground; the winning text is pasted back and committed. Revisit once prompts need editing without a deploy |
| 2026-08-29 | A system prompt forces IATA codes on flight searches | "Delhi to Goa" resolved to GOA - Genoa, Italy - and returned a confident wrong answer at ₹26,165. With codes forced it returns GOI, Goa, India at ₹11,895. Nothing errored either way, which is what made it dangerous |
| 2026-08-29 | The system prompt is prepended per call, not stored in state | Keeps conversation history clean and lets the prompt change without rewriting stored threads |
| 2026-08-29 | `feedback-to-devs` is filtered out of the bound tools | It posts real messages to Kiwi's developers; an autonomous agent must not be able to call it |
| 2026-08-29 | `gemini-2.5-flash` as the default model | `gemini-flash-latest` returns content blocks with thinking signatures instead of plain text, which complicates every consumer |

## 14. Open questions

- Which flight source goes live first, and is search-API extraction acceptable for the demo?
- Does the trip session need its own store, or is the LangGraph checkpointer enough?
- Does trip discovery need a user profile store, or is it derived from past sessions?
- PDF via reportlab directly, or HTML templates through a converter?
