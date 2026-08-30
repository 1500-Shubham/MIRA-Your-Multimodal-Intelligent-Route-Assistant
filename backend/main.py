# FastAPI entrypoint - builds the graph at startup, mounts every router.
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from langgraph.checkpoint.sqlite.aio import AsyncSqliteSaver

from agents.graph.chat_graph import build_chat_graph
from api.routes import router
from config.logging import setup_logging
from config.settings import settings

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.mira_checkpoint_db.parent.mkdir(parents=True, exist_ok=True)

    # the saver owns its connection, so the graph is built inside its context and torn down with it
    async with AsyncSqliteSaver.from_conn_string(str(settings.mira_checkpoint_db)) as checkpointer:
        app.state.graph = await build_chat_graph(checkpointer)
        yield


app = FastAPI(title="MIRA", version="0.1.0", lifespan=lifespan)

# the browser UI is a separate origin in development, so it needs to be named explicitly
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.mira_cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host=settings.mira_host, port=settings.mira_port, reload=settings.mira_reload)
