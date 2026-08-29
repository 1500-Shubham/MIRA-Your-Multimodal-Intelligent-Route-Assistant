# Endpoints - health, chat, and stored graph state.
from fastapi import APIRouter
from langchain_core.messages import HumanMessage
from pydantic import BaseModel, Field

from agents.graph.chat_graph import chat_graph
from config.settings import settings

router = APIRouter()


class ChatRequest(BaseModel):
    message: str = Field(min_length=1)

    # same thread_id replays the stored history for that conversation
    thread_id: str = "default"


class ChatResponse(BaseModel):
    thread_id: str
    reply: str
    turns: int


class Message(BaseModel):
    role: str
    content: str


class StateResponse(BaseModel):
    thread_id: str
    messages: list[Message]


def _config(thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}}


@router.get("/health")
def health() -> dict:
    return {
        "status": "ok",
        "model": settings.mira_chat_model,
        "provider_mode": settings.mira_provider_mode,
        "tracing": settings.langsmith_tracing,
        "langsmith_project": settings.langsmith_project,
    }


# sync on purpose - SqliteSaver has no async path, so FastAPI runs this in its threadpool
@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    result = chat_graph.invoke({"messages": [HumanMessage(content=request.message)]}, config=_config(request.thread_id))
    return ChatResponse(thread_id=request.thread_id, reply=result["messages"][-1].content, turns=len(result["messages"]))


@router.get("/state/{thread_id}", response_model=StateResponse)
def state(thread_id: str) -> StateResponse:
    snapshot = chat_graph.get_state(_config(thread_id))
    return StateResponse(
        thread_id=thread_id,
        messages=[Message(role=m.type, content=m.content) for m in snapshot.values.get("messages", [])],
    )
