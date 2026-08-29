# Basic chat graph - llm, checkpointer and graph for this agent live together here.
import sqlite3

from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph

from agents.graph.state import ChatState
from config.settings import settings

llm = ChatGoogleGenerativeAI(model=settings.mira_chat_model, temperature=0.3)

settings.mira_checkpoint_db.parent.mkdir(parents=True, exist_ok=True)
conn = sqlite3.connect(settings.mira_checkpoint_db, check_same_thread=False)
checkpointer = SqliteSaver(conn=conn)


def chat_node(state: ChatState) -> dict:
    return {"messages": [llm.invoke(state["messages"])]}


builder = StateGraph(ChatState)
builder.add_node("chat_node", chat_node)
builder.add_edge(START, "chat_node")
builder.add_edge("chat_node", END)

chat_graph = builder.compile(checkpointer=checkpointer)
