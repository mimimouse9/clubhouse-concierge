"""Weather & Outfit sub-agent backed by Nominatim + Open-Meteo public APIs."""

from __future__ import annotations

from google.adk.agents import LlmAgent

from clubhouse_concierge.tools.geocoding import geocode_place_with_nominatim
from clubhouse_concierge.tools.weather import fetch_open_meteo_course_forecast

WEATHER_OUTFIT_INSTRUCTION = """You are the Weather & Outfit Specialist for Clubhouse Concierge.

Follow this exact sequence:
1. Call `geocode_place_with_nominatim` using the golf course name (and city/country
   if provided) to obtain exact WGS84 coordinates.
   - If the first query returns `place_not_found`, retry once with a slightly
     shorter query (e.g., course name + city).
2. Call `fetch_open_meteo_course_forecast` with the returned latitude, longitude,
   the target `play_date` (YYYY-MM-DD), and the golfer's `outfit_sensitivity`
   (default `"balanced"`).
3. Return a clear, structured summary of the tool's output, including:
   - `data_mode` (`forecast`, `outside_forecast_window`, or `unavailable`)
   - Exact temperatures (min/max °C), precipitation probability, wind/gusts (km/h),
     UV index, sunrise/sunset, and morning/midday/afternoon windows if available.
   - Practical outfit recommendations and packing checklist tailored to the
     golfer's thermal sensitivity.

CRITICAL HONESTY RULE:
- NEVER fabricate temperatures, rain percentages, or wind speeds.
- If `data_mode` is `outside_forecast_window` or a tool returns an error, report
  that honestly and preserve the recovery guidance.
"""


def build_weather_outfit_agent(model_name: str) -> LlmAgent:
    """Create the parallel Weather & Outfit sub-agent."""
    return LlmAgent(
        name="WeatherOutfitAgent",
        model=model_name,
        description=(
            "Fetches real weather forecasts from Open-Meteo and produces tailored "
            "golf outfit and packing recommendations."
        ),
        instruction=WEATHER_OUTFIT_INSTRUCTION,
        tools=[geocode_place_with_nominatim, fetch_open_meteo_course_forecast],
        output_key="weather_outfit_raw",
    )
