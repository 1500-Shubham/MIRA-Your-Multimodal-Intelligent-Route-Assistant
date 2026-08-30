# Chat graph - gather over MCP tools, plan, ask the traveller, rework or export.
import asyncio
import logging
import re
from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from agents.graph.state import ApprovalRequest, ChatState, Itinerary
from agents.prompts import APPROVAL_QUESTION, CHAT_SYSTEM_PROMPT, ITINERARY_SYSTEM_PROMPT
from agents.tools.export_tools import itinerary_to_pdf
from agents.tools.mcp_client import get_mcp_tools
from config.settings import settings
from utils.helpers import as_itinerary, normalise_itinerary, render_itinerary, text_of, turn_used_tools

llm = ChatGoogleGenerativeAI(model=settings.mira_chat_model, temperature=0.3)

log = logging.getLogger(__name__)
EMPTY_RETRIES = 3
MAX_REVISIONS = 3

# cheap and deterministic - an export ask is unambiguous enough not to need a model call
EXPORT_WORDS = re.compile(r"\b(pdf|export|download|booklet|print)\b", re.I)


class TripIntent(BaseModel):
    wants_itinerary: bool = Field(
        description="True only if the user asked to plan or organise a journey spanning at least one day, "
        "rather than making a single lookup such as one fare, one distance or one weather check."
    )


class ApprovalDecision(BaseModel):
    decision: Literal["accept", "revise", "export"] = Field(
        description="accept when the traveller is happy, revise when they want the plan changed, "
        "export when they asked for a PDF or a file."
    )


def _last_human(messages: list) -> str:
    return next((text_of(m.content) for m in reversed(messages) if m.type == "human"), "")


async def _classify(schema, instruction: str, text: str, fallback):
    try:
        return await llm.with_structured_output(schema).ainvoke(
            [SystemMessage(content=instruction), HumanMessage(content=text)]
        )
    except Exception:
        log.warning("classification failed, falling back", exc_info=True)
        return fallback


async def build_chat_graph(checkpointer):
    tools = await get_mcp_tools()
    llm_with_tools = llm.bind_tools(tools)

    async def _ask(model, messages: list) -> AIMessage:
        # Gemini intermittently returns an empty candidate - no text, no tool call, zero output tokens
        for attempt in range(EMPTY_RETRIES):
            reply = await model.ainvoke(messages)
            if reply.tool_calls or text_of(reply.content).strip():
                return reply
            log.warning("empty model response, attempt %s of %s", attempt + 1, EMPTY_RETRIES)
            await asyncio.sleep(0.5 * (attempt + 1))
        raise RuntimeError(f"model returned an empty response {EMPTY_RETRIES} times in a row")

    async def _ask_structured(schema, messages: list):
        for attempt in range(EMPTY_RETRIES):
            try:
                result = await llm.with_structured_output(schema).ainvoke(messages)
                if result is not None:
                    return result
            except Exception:
                log.warning("structured call failed, attempt %s of %s", attempt + 1, EMPTY_RETRIES, exc_info=True)
            await asyncio.sleep(0.5 * (attempt + 1))
        raise RuntimeError(f"structured output for {schema.__name__} failed {EMPTY_RETRIES} times")

    # prepended per call rather than stored in state, so history stays clean and the prompt can change
    async def chat_node(state: ChatState) -> dict:
        return {"messages": [await _ask(llm_with_tools, [SystemMessage(content=CHAT_SYSTEM_PROMPT), *state["messages"]])]}

    # structured on purpose - the plan is data, and the prose the traveller reads is rendered from it
    async def itinerary_node(state: ChatState) -> dict:
        plan = await _ask_structured(Itinerary, [*state["messages"], HumanMessage(content=ITINERARY_SYSTEM_PROMPT)])
        plan = normalise_itinerary(plan)
        return {
            "messages": [AIMessage(content=render_itinerary(plan))],
            "itinerary": plan.model_dump(),
            "decision": None,
        }

    # pauses the graph and hands the plan back to the traveller
    async def approval_node(state: ChatState) -> dict:
        used = state.get("revisions") or 0
        request = ApprovalRequest(
            question=APPROVAL_QUESTION,
            itinerary=as_itinerary(state.get("itinerary")),
            revisions_used=used,
            revisions_left=max(0, MAX_REVISIONS - used),
        )
        answer = str(interrupt(request.model_dump()))

        verdict = await _classify(ApprovalDecision, "Classify the traveller's reply to a proposed itinerary.",
                                  answer, ApprovalDecision(decision="accept"))

        if verdict.decision == "revise" and used >= MAX_REVISIONS:
            note = AIMessage(content=(
                f"I have already reworked this plan {MAX_REVISIONS} times, which is the limit. "
                "The current plan stands. I can still export it as a PDF if that helps."))
            return {"decision": "limit", "messages": [note]}

        if verdict.decision == "revise":
            # the traveller's words go in as a human turn so chat_node reworks against them
            return {"decision": "revise", "revisions": used + 1, "messages": [HumanMessage(content=answer)]}

        return {"decision": verdict.decision}

    # holds the export tools - PDF today, more formats later
    async def export_node(state: ChatState, config) -> dict:
        stored = as_itinerary(state.get("itinerary"))
        if not stored:
            return {"messages": [AIMessage(content="There is no itinerary to export yet.")]}

        thread_id = config["configurable"]["thread_id"]
        plan = Itinerary.model_validate(stored)
        artifact = await asyncio.to_thread(itinerary_to_pdf, plan, thread_id)
        note = AIMessage(content=f"Exported the plan to {artifact['file']} ({artifact['bytes']} bytes).")
        return {"artifact": artifact, "messages": [note]}

    async def route_after_chat(state: ChatState) -> str:
        if getattr(state["messages"][-1], "tool_calls", None):
            return "tools"
        # an export ask on a thread that already has a plan skips straight to the file
        if state.get("itinerary") and EXPORT_WORDS.search(_last_human(state["messages"])):
            return "export"
        # mid-rework: the traveller already asked for changes, so re-plan whether or not a tool was needed
        if state.get("decision") == "revise":
            return "itinerary"
        # a turn that touched no travel tool has nothing to build a plan from
        if not turn_used_tools(state["messages"]):
            return END
        intent = await _classify(TripIntent, "Classify the traveller's request.",
                                 _last_human(state["messages"]), TripIntent(wants_itinerary=False))
        return "itinerary" if intent.wants_itinerary else END

    def route_after_approval(state: ChatState) -> str:
        decision = state.get("decision")
        if decision == "revise":
            return "chat_node"
        if decision == "export":
            return "export"
        return END

    builder = StateGraph(ChatState)
    builder.add_node("chat_node", chat_node)
    builder.add_node("tools", ToolNode(tools))
    builder.add_node("itinerary", itinerary_node)
    builder.add_node("approval", approval_node)
    builder.add_node("export", export_node)

    builder.add_edge(START, "chat_node")
    builder.add_conditional_edges("chat_node", route_after_chat, ["tools", "itinerary", "export", END])
    builder.add_edge("tools", "chat_node")
    builder.add_edge("itinerary", "approval")
    builder.add_conditional_edges("approval", route_after_approval, ["chat_node", "export", END])
    builder.add_edge("export", END)

    return builder.compile(checkpointer=checkpointer)
