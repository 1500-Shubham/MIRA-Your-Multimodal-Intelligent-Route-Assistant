# Chat graph - Gemini with MCP travel tools, looping until it has an answer.
from langchain_core.messages import SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.graph import START, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from agents.graph.state import ChatState
from agents.prompts import CHAT_SYSTEM_PROMPT
from agents.tools.mcp_client import get_mcp_tools
from config.settings import settings

llm = ChatGoogleGenerativeAI(model=settings.mira_chat_model, temperature=0.3)


async def build_chat_graph(checkpointer):
    tools = await get_mcp_tools()
    llm_with_tools = llm.bind_tools(tools)

    # prepended per call rather than stored in state, so history stays clean and the prompt can change
    async def chat_node(state: ChatState) -> dict:
        messages = [SystemMessage(content=CHAT_SYSTEM_PROMPT), *state["messages"]]
        return {"messages": [await llm_with_tools.ainvoke(messages)]}

    builder = StateGraph(ChatState)
    builder.add_node("chat_node", chat_node)
    builder.add_node("tools", ToolNode(tools))
    builder.add_edge(START, "chat_node")

    # tools_condition routes to the tool node when the model asked for one, otherwise to END
    builder.add_conditional_edges("chat_node", tools_condition)
    builder.add_edge("tools", "chat_node")

    return builder.compile(checkpointer=checkpointer)
