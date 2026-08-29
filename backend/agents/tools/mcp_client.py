# MCP servers MIRA talks to, and the tools it will let the model call.
import sys
from pathlib import Path

from langchain_core.tools import BaseTool
from langchain_mcp_adapters.client import MultiServerMCPClient

from config.settings import settings

SERVERS_DIR = Path(__file__).resolve().parents[2] / "mcp_servers"


def _local(name: str) -> dict:
    return {"transport": "stdio", "command": sys.executable, "args": [str(SERVERS_DIR / f"{name}.py")]}


MCP_SERVERS = {
    "flights": {"transport": "streamable_http", "url": settings.mira_flights_mcp_url},
    "maps": _local("maps"),
    "weather": _local("weather"),
    "stays": _local("stays"),
}

# feedback-to-devs posts real messages to Kiwi's developers, so the model never gets it
EXCLUDED_TOOLS = {"feedback-to-devs"}

client = MultiServerMCPClient(MCP_SERVERS)


async def list_mcp_tools() -> list[BaseTool]:
    return await client.get_tools()


async def get_mcp_tools() -> list[BaseTool]:
    return [tool for tool in await list_mcp_tools() if tool.name not in EXCLUDED_TOOLS]
