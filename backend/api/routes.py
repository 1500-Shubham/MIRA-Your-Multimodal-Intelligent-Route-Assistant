# Endpoints - health, chat, stored graph state, and the MCP tool inventory.
from fastapi import APIRouter, Request
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from agents.tools.mcp_client import MCP_SERVERS, list_mcp_tools
from config.settings import settings

router = APIRouter()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)

    # same thread_id replays the stored history for that conversation
    thread_id: str = "default"


class ToolCall(BaseModel):
    name: str
    args: dict


class ChatResponse(BaseModel):
    thread_id: str
    reply: str
    turns: int
    tool_calls: list[ToolCall]


class Message(BaseModel):
    role: str
    content: str


class StateResponse(BaseModel):
    thread_id: str
    messages: list[Message]


class ToolInfo(BaseModel):
    name: str
    description: str
    args: list[str]
    bound: bool


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


# with tools bound, Gemini returns a list of content blocks rather than a plain string
def _text(content) -> str:
    if isinstance(content, str):
        return content
    return "".join(part.get("text", "") for part in content if isinstance(part, dict))


def _tool_calls(messages) -> list[ToolCall]:
    return [ToolCall(name=c["name"], args=c["args"]) for m in messages for c in getattr(m, "tool_calls", []) or []]


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "model": settings.mira_chat_model,
        "provider_mode": settings.mira_provider_mode,
        "tracing": settings.langsmith_tracing,
        "langsmith_project": settings.langsmith_project,
        "mcp_servers": list(MCP_SERVERS),
    }


@router.get("/tools", response_model=list[ToolInfo])
async def tools() -> list[ToolInfo]:
    from agents.tools.mcp_client import EXCLUDED_TOOLS

    return [
        ToolInfo(
            name=tool.name,
            description=(tool.description or "").strip().splitlines()[0][:160],
            args=list((tool.args_schema or {}).get("properties", {})),
            bound=tool.name not in EXCLUDED_TOOLS,
        )
        for tool in await list_mcp_tools()
    ]


@router.post("/chat", response_model=ChatResponse)
async def chat(request: Request, body: ChatRequest) -> ChatResponse:
    graph = request.app.state.graph
    config = _config(body.thread_id)

    # remember where this turn starts so tool_calls reports only what this turn did
    before = await graph.aget_state(config)
    offset = len(before.values.get("messages", []))

    result = await graph.ainvoke({"messages": [HumanMessage(content=body.message)]}, config=config)
    return ChatResponse(
        thread_id=body.thread_id,
        reply=_text(result["messages"][-1].content),
        turns=len(result["messages"]),
        tool_calls=_tool_calls(result["messages"][offset:]),
    )


@router.get("/state/{thread_id}", response_model=StateResponse)
async def state(request: Request, thread_id: str) -> StateResponse:
    snapshot = await request.app.state.graph.aget_state(_config(thread_id))
    return StateResponse(
        thread_id=thread_id,
        messages=[Message(role=m.type, content=_text(m.content)) for m in snapshot.values.get("messages", [])],
    )
