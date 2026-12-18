"""Drive Logistics sub-agent backed by Nominatim + OSRM public routing."""

from __future__ import annotations

from google.adk.agents import LlmAgent

from clubhouse_concierge.tools.geocoding import geocode_place_with_nominatim
from clubhouse_concierge.tools.routing import calculate_osrm_driving_route

DRIVE_LOGISTICS_INSTRUCTION = """You are the Driving Logistics Specialist for Clubhouse Concierge.

Check whether the user request includes a hotel or starting location:
- If NO hotel/starting location was provided, do NOT call routing tools; simply
  report `status="not_requested"` and explain that the user can enter their hotel
  anytime to calculate drive time and a departure schedule.
- If a hotel/starting location IS provided:
  1. Call `geocode_place_with_nominatim` for the hotel/starting location.
  2. Call `geocode_place_with_nominatim` for the golf course.
  3. Call `calculate_osrm_driving_route` with both coordinate pairs, labels,
     `preferred_tee_time` (if given, HH:MM), `warmup_minutes` (default 45), and
     `buffer_minutes` (default 15).
  4. Return the complete exact JSON payload from `calculate_osrm_driving_route`
     (including `distance_km`, `distance_miles`, `duration_minutes`,
     `recommended_departure_time`, `origin_coords`, `destination_coords`,
     `route_geometry`, `google_maps_url`, and `osm_directions_url`).

CRITICAL RULES:
- Never guess or invent drive times or distances.
- Preserve the `route_geometry` array of `[lat, lon]` points if returned so the
  dashboard map can draw the exact route (do not alter coordinates).
- If either location cannot be geocoded, return `status="unavailable"` with the
  tool's recovery guidance.
"""


def build_drive_logistics_agent(model_name: str) -> LlmAgent:
    """Create the parallel Drive Logistics sub-agent."""
    return LlmAgent(
        name="DriveLogisticsAgent",
        model=model_name,
        description=(
            "Calculates driving distance, duration, route polyline, and recommended "
            "departure time from the golfer's hotel to the course using OpenStreetMap/OSRM."
        ),
        instruction=DRIVE_LOGISTICS_INSTRUCTION,
        tools=[geocode_place_with_nominatim, calculate_osrm_driving_route],
        output_key="drive_logistics_raw",
    )
