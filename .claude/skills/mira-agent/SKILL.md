---
name: mira-agent
description: Build or change a MIRA agent - a LangGraph graph, a node, TripState, a tool, MCP wiring or RAG retrieval. Use whenever work touches backend/agents/.
---

# Building a MIRA agent

Order matters. Skipping the notebook step is the usual cause of slow iteration.

## 1. Notebook first

Create or open a notebook in `backend/notebooks/` named for the agent. Build the whole thing there - state, tools, nodes, graph - as one flow against a hand-made input, exactly like the working agents in `AI-Engineer/AgenticAI-LangGraph`.

Do not create the module until the notebook produces the output you want.

## 2. Settle the state contract

Before wiring anything, say in one line which TripState keys the agent **reads** and which it **writes**.

If a key is written by two branches running in parallel, it needs a reducer. Concurrent writes to an unreduced key fail at runtime, not at import. Add new keys to `backend/agents/graph/state.py` and to the TripState table in `docs/PROJECT.md` together.

## 3. Move it into a module

One agent, one file under `backend/agents/graph/`. State, nodes and graph stay together while the file is readable; split only when it genuinely stops being.

Import global setup from `backend/config/` - the Gemini client, the checkpointer, tracing. Never construct them inside a node.

Keep nodes thin. Real logic - scoring, fare maths, validation - goes in `backend/utils/` or its own module as plain functions, so it can be tested without running the graph. No LLM calls in scoring or validation.

Comments are one line. If it needs explaining, explain it in `docs/PROJECT.md`.

## 4. Re-run the notebook against the module

Import the real module back into the notebook and re-run the same input. Output must match the prototype. The notebook stays as a live harness, not a dead scratch file.

## 5. Tools and MCP

Tools go in `backend/agents/tools/travel_tools.py`; MCP server wiring goes in `mcp_client.py`.

Write the fixture path first, reading recorded responses from `backend/data/`. `MIRA_PROVIDER_MODE=fixture` must run the whole pipeline with no travel API credentials - a live-only path is a defect. Add the real call behind the same tool signature afterwards.

Tool docstrings are the one place prose is allowed, because the model plans against that text. Say what the tool returns and what its inputs mean in domain terms. Keep them tight.

New credentials go in `backend/config/settings.py` and `backend/.env.example` together.

## 6. Expose it

Add the route in `backend/api/routes.py`. Routes parse, delegate and serialise - no planning logic.

## 7. Update the doc

Any change to the graph, state keys, tools or phase status updates `docs/PROJECT.md` in the same change. Architectural choices get a Decision Log row.

## Checks before you call it done

- [ ] New or changed state keys are in `state.py` and the doc's TripState table
- [ ] Parallel-written keys have reducers
- [ ] Nodes are thin; real logic is testable without the graph
- [ ] No LLM call in scoring or validation
- [ ] Global setup imported from `config/`, not constructed inline
- [ ] Fixture path works with zero credentials
- [ ] Single-line comments only
- [ ] Notebook re-run matches the module
- [ ] `docs/PROJECT.md` updated
