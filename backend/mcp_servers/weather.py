# MCP server for weather, over Open-Meteo. No API key needed.
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import httpx
from mcp.server.fastmcp import FastMCP

from common import geocode

mcp = FastMCP("weather")

FORECAST = "https://api.open-meteo.com/v1/forecast"
ARCHIVE = "https://archive-api.open-meteo.com/v1/archive"
DAILY = "temperature_2m_max,temperature_2m_min,precipitation_sum"


@mcp.tool()
async def weather_forecast(place: str, days: int = 7) -> dict:
    """Day by day weather forecast for an Indian place, up to 16 days ahead.

    Use this when the trip starts within about two weeks. For dates further out use
    seasonal_weather instead, because no forecast exists that far ahead. Returns daily
    minimum and maximum temperature in Celsius and precipitation in mm.
    """
    spot = await geocode(place)
    days = max(1, min(days, 16))

    async with httpx.AsyncClient(timeout=30) as http:
        response = await http.get(FORECAST, params={
            "latitude": spot["lat"], "longitude": spot["lon"], "daily": DAILY,
            "timezone": "Asia/Kolkata", "forecast_days": days,
        })
        response.raise_for_status()
        daily = response.json()["daily"]

    return {
        "place": spot["display_name"],
        "source": "forecast",
        "days": [
            {"date": d, "min_c": daily["temperature_2m_min"][i], "max_c": daily["temperature_2m_max"][i],
             "rain_mm": daily["precipitation_sum"][i]}
            for i, d in enumerate(daily["time"])
        ],
    }


@mcp.tool()
async def seasonal_weather(place: str, month: int) -> dict:
    """What the weather is typically like in a given month, from last year's records.

    Use this for trips more than two weeks away, where a forecast does not exist yet.
    month is 1 for January through 12 for December. Returns average minimum and maximum
    temperature and total rainfall for that month. These are historical averages, not a
    forecast - say so when you use them.
    """
    spot = await geocode(place)
    year = 2025
    last_day = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1]

    async with httpx.AsyncClient(timeout=45) as http:
        response = await http.get(ARCHIVE, params={
            "latitude": spot["lat"], "longitude": spot["lon"], "daily": DAILY, "timezone": "Asia/Kolkata",
            "start_date": f"{year}-{month:02d}-01", "end_date": f"{year}-{month:02d}-{last_day:02d}",
        })
        response.raise_for_status()
        daily = response.json()["daily"]

    highs = [v for v in daily["temperature_2m_max"] if v is not None]
    lows = [v for v in daily["temperature_2m_min"] if v is not None]
    rain = [v for v in daily["precipitation_sum"] if v is not None]

    return {
        "place": spot["display_name"],
        "source": f"historical average for {year}-{month:02d}",
        "avg_min_c": round(sum(lows) / len(lows), 1) if lows else None,
        "avg_max_c": round(sum(highs) / len(highs), 1) if highs else None,
        "total_rain_mm": round(sum(rain), 1) if rain else None,
    }


if __name__ == "__main__":
    mcp.run()
