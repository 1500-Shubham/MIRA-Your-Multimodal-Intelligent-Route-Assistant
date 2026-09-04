# Chat graph - gather over tools, plan when ready, ask the traveller, rework or finish.
import asyncio
import logging
from typing import Literal

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from langgraph.types import interrupt
from pydantic import BaseModel, Field

from agents.graph.state import ApprovalRequest, ChatState, Itinerary
from agents.prompts import APPROVAL_QUESTION, CHAT_SYSTEM_PROMPT, ITINERARY_SYSTEM_PROMPT
from agents.tools.export_tools import export_itinerary_pdf
from agents.tools.mcp_client import get_mcp_tools
from config.settings import settings
from utils.helpers import (
    as_itinerary,
    normalise_itinerary,
    render_itinerary,
    stamp_today,
    text_of,
    transcript,
    turn_used_tools,
)

llm = ChatGoogleGenerativeAI(
    model=settings.mira_chat_model, temperature=0.3, thinking_budget=settings.mira_thinking_budget
)

log = logging.getLogger(__name__)
# only the conversational call carries this, so the API can stream prose without the routing classifiers
PROSE_TAG = "mira:prose"
EMPTY_RETRIES = 3
MAX_REVISIONS = 3


class PlanReadiness(BaseModel):
    wants_plan: bool = Field(
        description="True only if the traveller has asked for a trip to be planned or organised, rather than "
        "chatting, asking a background question, or making a single lookup such as one fare or one distance."
    )
    origin_known: bool = Field(description="Where the traveller is starting from has been named")
    destination_known: bool = Field(description="A specific destination has been named")
    dates_known: bool = Field(description="Travel dates or a clearly dated period have been given")
    travellers_known: bool = Field(description="How many people are travelling has been given")
    missing: list[str] = Field(default_factory=list, description="What still needs asking before a plan is possible")


READINESS_INSTRUCTION = (
    "You are deciding whether MIRA has enough to write a day-by-day travel plan. "
    "Read the conversation. Only say wants_plan when the traveller asked for a plan or itinerary, "
    "not when they are still describing an idea, asking a question, or making a single lookup."
)


class ApprovalDecision(BaseModel):
    decision: Literal["accept", "revise", "other"] = Field(
        description="accept when the traveller is happy with the plan, revise when they want it changed, "
        "other for anything else such as asking for a PDF or a follow-up question."
    )


async def _classify(schema, instruction: str, text: str, fallback):
    try:
        return await llm.with_structured_output(schema).ainvoke(
            [SystemMessage(content=instruction), HumanMessage(content=text)]
        )
    except Exception:
        log.warning("classification failed, falling back", exc_info=True)
        return fallback


async def build_chat_graph(checkpointer):
    tools = [*await get_mcp_tools(), export_itinerary_pdf]
    llm_with_tools = llm.bind_tools(tools)

    async def _ask(model, messages: list) -> AIMessage:
        # Gemini intermittently returns an empty candidate - no text, no tool call, zero output tokens
        for attempt in range(EMPTY_RETRIES):
            reply = await model.ainvoke(messages, config={"tags": [PROSE_TAG]})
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

    # the system prompt is prepended per call, so history stays clean and the prompt can change
    async def chat_node(state: ChatState) -> dict:
        system = SystemMessage(content=stamp_today(CHAT_SYSTEM_PROMPT))
        return {"messages": [await _ask(llm_with_tools, [system, *state["messages"]])]}

    # structured on purpose - the plan is data, and the prose the traveller reads is rendered from it
    async def itinerary_node(state: ChatState) -> dict:
        used = state.get("revisions") or 0
        reworking = bool(as_itinerary(state.get("itinerary")))

        if reworking and used >= MAX_REVISIONS:
            note = AIMessage(content=(
                f"I have already reworked this plan {MAX_REVISIONS} times, which is the limit. "
                "The current plan stands. I can still export it as a PDF if that helps."))
            return {"messages": [note], "decision": "limit"}

        instruction = HumanMessage(content=stamp_today(ITINERARY_SYSTEM_PROMPT))
        plan = normalise_itinerary(await _ask_structured(Itinerary, [*state["messages"], instruction]))
        return {
            "messages": [AIMessage(content=render_itinerary(plan))],
            "itinerary": plan.model_dump(),
            "revisions": used + 1 if reworking else used,
            "decision": "planned",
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

        if verdict.decision == "accept":
            return {"decision": "accept"}

        # revise and anything else both go back to chat_node, which decides what the words actually want
        return {"decision": verdict.decision, "messages": [HumanMessage(content=answer)]}

    async def route_after_chat(state: ChatState) -> str:
        if getattr(state["messages"][-1], "tool_calls", None):
            return "tools"

        decision = state.get("decision")
        # the traveller asked for changes, so re-plan whether or not a fresh tool call was needed
        if decision == "revise":
            return "itinerary"
        # anything already answered - a PDF export, a follow-up question - ends the turn
        if decision in ("accept", "limit", "other"):
            return END
        # a turn that touched no travel tool has nothing to plan from
        if not turn_used_tools(state["messages"]):
            return END

        ready = await _classify(PlanReadiness, READINESS_INSTRUCTION, transcript(state["messages"]),
                                PlanReadiness(wants_plan=False, origin_known=False, destination_known=False,
                                              dates_known=False, travellers_known=False))
        # planning on partial information is what produced plans for dates nobody asked for
        if ready.wants_plan and ready.origin_known and ready.destination_known and ready.dates_known:
            return "itinerary"
        return END

    def route_after_itinerary(state: ChatState) -> str:
        plan = as_itinerary(state.get("itinerary"))
        # a refusal, an empty plan, or a spent revision budget has nothing to approve
        if state.get("decision") == "limit" or not plan or not plan.get("days"):
            return END
        return "approval"

    def route_after_approval(state: ChatState) -> str:
        return END if state.get("decision") == "accept" else "chat_node"

    builder = StateGraph(ChatState)
    builder.add_node("chat_node", chat_node)
    builder.add_node("tools", ToolNode(tools))
    builder.add_node("itinerary", itinerary_node)
    builder.add_node("approval", approval_node)

    builder.add_edge(START, "chat_node")
    builder.add_conditional_edges("chat_node", route_after_chat, ["tools", "itinerary", END])
    builder.add_edge("tools", "chat_node")
    builder.add_conditional_edges("itinerary", route_after_itinerary, ["approval", END])
    builder.add_conditional_edges("approval", route_after_approval, ["chat_node", END])

    return builder.compile(checkpointer=checkpointer)
