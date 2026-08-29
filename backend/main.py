# FastAPI entrypoint - mounts every router, and runs the server directly.
from fastapi import FastAPI

from api.routes import router
from config.logging import setup_logging
from config.settings import settings

setup_logging()

app = FastAPI(title="MIRA", version="0.1.0")
app.include_router(router)


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("main:app", host=settings.mira_host, port=settings.mira_port, reload=settings.mira_reload)
