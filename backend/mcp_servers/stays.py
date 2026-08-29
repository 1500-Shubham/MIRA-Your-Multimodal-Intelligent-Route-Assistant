# MCP server for accommodation locations, over OpenStreetMap Overpass. No API key needed.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx
from mcp.server.fastmcp import FastMCP

from common import UA, geocode

mcp = FastMCP("stays")

OVERPASS = "https://overpass-api.de/api/interpreter"


@mcp.tool()
async def find_stays(place: str, radius_km: float = 4, limit: int = 20, kind: str = "any") -> dict:
    """Hotels, guest houses and hostels near an Indian place, from OpenStreetMap.

    IMPORTANT: this returns locations and names only. It has no prices and no availability,
    so never state or estimate a nightly rate from it. Use it to find real, correctly located
    places to stay and to judge how close they are to the centre.

    kind is one of any, hotel, guest_house, hostel, resort. radius_km defaults to 4.
    """
    spot = await geocode(place)
    wanted = "hotel|guest_house|hostel|resort" if kind == "any" else kind
    radius = int(max(0.5, min(radius_km, 25)) * 1000)

    query = f'[out:json][timeout:40];(node["tourism"~"^({wanted})$"](around:{radius},{spot["lat"]},{spot["lon"]}););out body {min(limit, 50)};'

    async with httpx.AsyncClient(timeout=90, headers=UA) as http:
        response = await http.post(OVERPASS, data={"data": query})
        response.raise_for_status()
        elements = response.json().get("elements", [])

    stays = []
    for element in elements:
        tags = element.get("tags", {})
        if not tags.get("name"):
            continue
        stays.append({
            "name": tags["name"],
            "kind": tags.get("tourism"),
            "stars": tags.get("stars"),
            "website": tags.get("website") or tags.get("contact:website"),
            "phone": tags.get("phone") or tags.get("contact:phone"),
            "lat": element.get("lat"),
            "lon": element.get("lon"),
        })

    return {"place": spot["display_name"], "radius_km": radius / 1000, "count": len(stays),
            "note": "locations only, no prices or availability", "stays": stays}


if __name__ == "__main__":
    mcp.run()
