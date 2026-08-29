# MCP server for geocoding and road routing, over Nominatim and OSRM. No API key needed.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx
from mcp.server.fastmcp import FastMCP

from common import UA, geocode

mcp = FastMCP("maps")

OSRM = "https://router.project-osrm.org/route/v1/driving"


@mcp.tool()
async def geocode_place(place: str) -> dict:
    """Resolve an Indian place name to coordinates and its full official name.

    Use this to confirm you have the right place before planning around it, especially
    when a name is ambiguous. Returns lat, lon and the full display name.
    """
    return await geocode(place)


@mcp.tool()
async def road_route(origin: str, destination: str) -> dict:
    """Driving distance and time by road between two Indian places.

    Use this for any leg travelled by car, taxi or bus, and to check whether a day's
    travel fits inside the traveller's daily limit. Returns distance_km and duration_hours
    for the fastest driving route. This is road travel only - it is not a flight or train time.
    """
    start = await geocode(origin)
    end = await geocode(destination)

    async with httpx.AsyncClient(timeout=45, headers=UA) as http:
        response = await http.get(f"{OSRM}/{start['lon']},{start['lat']};{end['lon']},{end['lat']}",
                                  params={"overview": "false"})
        response.raise_for_status()
        routes = response.json().get("routes") or []

    if not routes:
        return {"origin": start["display_name"], "destination": end["display_name"], "reachable_by_road": False}

    route = routes[0]
    return {
        "origin": start["display_name"],
        "destination": end["display_name"],
        "distance_km": round(route["distance"] / 1000, 1),
        "duration_hours": round(route["duration"] / 3600, 1),
        "reachable_by_road": True,
    }


if __name__ == "__main__":
    mcp.run()
