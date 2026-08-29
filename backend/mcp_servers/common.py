# Shared helpers for the MCP servers MIRA owns - geocoding, HTTP defaults, a small cache.
import httpx

# OSM policy requires a real identifying User-Agent on every request
UA = {"User-Agent": "MIRA-travel-planner/0.1 (github.com/1500-Shubham/MIRA)"}

NOMINATIM = "https://nominatim.openstreetmap.org/search"

# geocoding the same place repeatedly would breach Nominatim's one-request-per-second policy
_cache: dict[str, dict] = {}


async def geocode(place: str) -> dict:
    key = place.strip().lower()
    if key in _cache:
        return _cache[key]

    async with httpx.AsyncClient(timeout=30, headers=UA) as http:
        response = await http.get(NOMINATIM, params={"q": place, "format": "json", "limit": 1, "countrycodes": "in"})
        response.raise_for_status()
        results = response.json()

    if not results:
        raise ValueError(f"Could not find a place in India called {place!r}")

    hit = results[0]
    found = {"name": place, "display_name": hit["display_name"], "lat": float(hit["lat"]), "lon": float(hit["lon"])}
    _cache[key] = found
    return found
