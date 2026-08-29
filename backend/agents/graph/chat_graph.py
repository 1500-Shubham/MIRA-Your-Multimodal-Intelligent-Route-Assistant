# Chat graph - Gemini with MCP travel tools, then a day-wise itinerary when the trip warrants one.
import asyncio
import logging

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import END, START, StateGraph
from langgraph.prebuilt import ToolNode
from pydantic import BaseModel, Field

from agents.graph.state import ChatState
from agents.prompts import CHAT_SYSTEM_PROMPT, ITINERARY_SYSTEM_PROMPT
from agents.tools.mcp_client import get_mcp_tools
from config.settings import settings
from utils.helpers import text_of, turn_used_tools

llm = ChatGoogleGenerativeAI(model=settings.mira_chat_model, temperature=0.3)

log = logging.getLogger(__name__)
EMPTY_RETRIES = 3


class TripIntent(BaseModel):
    wants_itinerary: bool = Field(
        description="True only if the user asked to plan or organise a journey spanning at least one day, "
        "rather than making a single lookup such as one fare, one distance or one weather check."
    )


async def _wants_itinerary(messages: list) -> bool:
    request = next((m.content for m in reversed(messages) if m.type == "human"), "")
    try:
        verdict = await llm.with_structured_output(TripIntent).ainvoke(
            [SystemMessage(content="Classify the traveller's request."), HumanMessage(content=str(request))]
        )
        return bool(verdict.wants_itinerary)
    except Exception:
        log.warning("intent classification failed, skipping itinerary", exc_info=True)
        return False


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

    # prepended per call rather than stored in state, so history stays clean and the prompt can change
    async def chat_node(state: ChatState) -> dict:
        return {"messages": [await _ask(llm_with_tools, [SystemMessage(content=CHAT_SYSTEM_PROMPT), *state["messages"]])]}

    # writes the plan from the tool results already in the history, so it cannot invent new facts
    # no tools bound here on purpose - this node may only write prose, never fetch more
    async def itinerary_node(state: ChatState) -> dict:
        plan = await _ask(llm, [*state["messages"], HumanMessage(content=ITINERARY_SYSTEM_PROMPT)])
        return {"messages": [plan], "itinerary": text_of(plan.content)}

    async def route_after_chat(state: ChatState) -> str:
        if getattr(state["messages"][-1], "tool_calls", None):
            return "tools"
        # a turn that touched no travel tool has nothing to build a plan from
        if not turn_used_tools(state["messages"]):
            return END
        return "itinerary" if await _wants_itinerary(state["messages"]) else END

    builder = StateGraph(ChatState)
    builder.add_node("chat_node", chat_node)
    builder.add_node("tools", ToolNode(tools))
    builder.add_node("itinerary", itinerary_node)

    builder.add_edge(START, "chat_node")
    builder.add_conditional_edges("chat_node", route_after_chat, ["tools", "itinerary", END])
    builder.add_edge("tools", "chat_node")
    builder.add_edge("itinerary", END)

    return builder.compile(checkpointer=checkpointer)
