# Endpoints - health, chat, streaming chat, stored graph state, tool inventory, exported files.
import json
import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse
from langchain_core.messages import HumanMessage
from langgraph.types import Command
from pydantic import BaseModel, Field

from agents.graph.chat_graph import MAX_REVISIONS
from agents.graph.state import ApprovalRequest, Artifact, Itinerary
from agents.tools.export_tools import ARTIFACTS
from agents.tools.mcp_client import EXCLUDED_TOOLS, MCP_SERVERS, list_mcp_tools
from config.settings import settings
from utils.helpers import as_itinerary, text_of

router = APIRouter()
log = logging.getLogger(__name__)

# nodes worth announcing to the UI, mapped to the phase it shows while they run
NODE_PHASES = {"chat_node": "thinking", "itinerary": "planning", "approval": "review"}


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

    itinerary: Itinerary | None = None
    revisions: int = 0
    decision: str | None = None
    artifact: Artifact | None = None

    # present when the graph paused for approval; the next message on this thread answers it
    pending_approval: ApprovalRequest | None = None


class Message(BaseModel):
    role: str
    content: str


class StateResponse(BaseModel):
    thread_id: str
    itinerary: Itinerary | None = None
    revisions: int = 0
    artifact: Artifact | None = None
    awaiting_approval: bool = False
    next_nodes: list[str] = []
    messages: list[Message]


class ToolInfo(BaseModel):
    name: str
    description: str
    args: list[str]
    bound: bool


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


def _tool_calls(messages) -> list[ToolCall]:
    return [ToolCall(name=c["name"], args=c["args"]) for m in messages for c in getattr(m, "tool_calls", []) or []]


# an interrupt leaves the thread parked on a node, which is how we know to resume rather than ask anew
def _pending(snapshot) -> ApprovalRequest | None:
    for task in snapshot.tasks:
        for item in getattr(task, "interrupts", ()) or ():
            return ApprovalRequest.model_validate(item.value)
    return None


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "model": settings.mira_chat_model,
        "provider_mode": settings.mira_provider_mode,
        "tracing": settings.langsmith_tracing,
        "langsmith_project": settings.langsmith_project,
        "mcp_servers": list(MCP_SERVERS),
        "max_revisions": MAX_REVISIONS,
    }


@router.get("/tools", response_model=list[ToolInfo])
async def tools() -> list[ToolInfo]:
    return [
        ToolInfo(
            name=tool.name,
            description=(tool.description or "").strip().splitlines()[0][:160],
            args=list((tool.args_schema or {}).get("properties", {})),
            bound=tool.name not in EXCLUDED_TOOLS,
        )
        for tool in await list_mcp_tools()
    ]


def _sse(kind: str, payload: dict) -> str:
    return f"data: {json.dumps({'type': kind, **payload})}\n\n"


# if the thread is parked at the approval gate, this message is the answer to it
async def _payload_for(graph, config: dict, message: str) -> tuple:
    before = await graph.aget_state(config)
    offset = len(before.values.get("messages", []))
    if _pending(before):
        return Command(resume=message), offset
    return {"messages": [HumanMessage(content=message)], "decision": None}, offset


def _response(thread_id: str, values: dict, pending: ApprovalRequest | None, offset: int) -> ChatResponse:
    messages = values.get("messages", [])
    return ChatResponse(
        thread_id=thread_id,
        reply=text_of(messages[-1].content) if messages else "",
        turns=len(messages),
        tool_calls=_tool_calls(messages[offset:]),
        itinerary=as_itinerary(values.get("itinerary")),
        revisions=values.get("revisions") or 0,
        decision=values.get("decision"),
        artifact=values.get("artifact"),
        pending_approval=pending,
    )


@router.post("/chat", response_model=ChatResponse)
async def chat(request: Request, body: ChatRequest) -> ChatResponse:
    graph = request.app.state.graph
    config = _config(body.thread_id)

    payload, offset = await _payload_for(graph, config, body.message)
    result = await graph.ainvoke(payload, config=config)
    after = await graph.aget_state(config)
    return _response(body.thread_id, result, _pending(after), offset)


# same turn as /chat, delivered as it happens - prose token by token, tools and nodes as they start
@router.post("/chat/stream")
async def chat_stream(request: Request, body: ChatRequest) -> StreamingResponse:
    graph = request.app.state.graph
    config = _config(body.thread_id)
    payload, offset = await _payload_for(graph, config, body.message)

    async def events():
        try:
            async for event in graph.astream_events(payload, config=config, version="v2"):
                kind = event["event"]
                node = (event.get("metadata") or {}).get("langgraph_node")

                # only the conversational node writes prose; every other model call is structured output
                if kind == "on_chat_model_stream" and node == "chat_node":
                    piece = text_of(event["data"]["chunk"].content)
                    if piece:
                        yield _sse("token", {"text": piece})
                elif kind == "on_tool_start":
                    yield _sse("tool_start", {"name": event["name"]})
                elif kind == "on_tool_end":
                    yield _sse("tool_end", {"name": event["name"]})
                elif kind == "on_chain_start" and event["name"] in NODE_PHASES:
                    yield _sse("phase", {"phase": NODE_PHASES[event["name"]], "node": event["name"]})

            after = await graph.aget_state(config)
            done = _response(body.thread_id, after.values, _pending(after), offset)
            yield _sse("done", {"response": done.model_dump(mode="json")})
        except Exception as exc:
            log.exception("stream failed for thread %s", body.thread_id)
            yield _sse("error", {"detail": str(exc)})

    # no-cache and no-buffering so tokens reach the browser as they are produced
    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )


@router.get("/state/{thread_id}", response_model=StateResponse)
async def state(request: Request, thread_id: str) -> StateResponse:
    snapshot = await request.app.state.graph.aget_state(_config(thread_id))
    return StateResponse(
        thread_id=thread_id,
        itinerary=as_itinerary(snapshot.values.get("itinerary")),
        revisions=snapshot.values.get("revisions") or 0,
        artifact=snapshot.values.get("artifact"),
        awaiting_approval=_pending(snapshot) is not None,
        next_nodes=list(snapshot.next),
        messages=[Message(role=m.type, content=text_of(m.content)) for m in snapshot.values.get("messages", [])],
    )


@router.get("/artifacts/{filename}")
def artifact(filename: str) -> FileResponse:
    path = (ARTIFACTS / filename).resolve()
    # keep the path inside the artifacts directory so a crafted name cannot walk out of it
    if ARTIFACTS.resolve() not in path.parents or not path.is_file():
        raise HTTPException(status_code=404, detail="no such artifact")
    # inline so the UI can render it in a viewer; the download button sets its own filename
    return FileResponse(path, media_type="application/pdf", filename=path.name, content_disposition_type="inline")
