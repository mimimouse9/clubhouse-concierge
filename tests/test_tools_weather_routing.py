"""Mocked HTTP tests for Open-Meteo weather, Nominatim geocoding, and OSRM routing."""

from __future__ import annotations

from datetime import date, timedelta

import httpx
import pytest
import respx

from clubhouse_concierge.tools.geocoding import NOMINATIM_SEARCH_URL, geocode_place_with_nominatim
from clubhouse_concierge.tools.routing import (
    OSRM_ROUTE_URL,
    calculate_osrm_driving_route,
    compute_recommended_departure_time,
)
from clubhouse_concierge.tools.weather import (
    OPEN_METEO_FORECAST_URL,
    build_outfit_guidance,
    fetch_open_meteo_course_forecast,
)


def test_departure_time_calculation() -> None:
    assert compute_recommended_departure_time("09:00", drive_minutes=25, warmup_minutes=45, buffer_minutes=15) == "07:35"


def test_outfit_guidance_rain_and_wind() -> None:
    outfit, packing = build_outfit_guidance(
        temp_min_c=9.0,
        temp_max_c=14.0,
        rain_prob_pct=70,
        wind_max_kmh=30.0,
        uv_max=2.0,
        sensitivity="runs_cold",
    )
    joined_outfit = " ".join(outfit).lower()
    joined_packing = " ".join(packing).lower()
    assert "waterproof" in joined_outfit
    assert "windproof" in joined_outfit
    assert "umbrella" in joined_packing


@pytest.mark.asyncio
async def test_weather_outside_forecast_window_is_honest() -> None:
    far_date = (date.today() + timedelta(days=45)).isoformat()
    result = await fetch_open_meteo_course_forecast(56.3433, -2.8027, far_date)
    assert result["data_mode"] == "outside_forecast_window"
    assert result["temp_max_c"] is None


@pytest.mark.asyncio
@respx.mock
async def test_weather_forecast_success() -> None:
    target = (date.today() + timedelta(days=2)).isoformat()
    respx.get(OPEN_METEO_FORECAST_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "daily": {
                    "temperature_2m_min": [11.2],
                    "temperature_2m_max": [18.4],
                    "precipitation_probability_max": [20],
                    "wind_speed_10m_max": [16.0],
                    "uv_index_max": [4.5],
                    "sunrise": [f"{target}T06:12"],
                    "sunset": [f"{target}T20:45"],
                    "weather_code": [2],
                },
                "hourly": {
                    "time": [f"{target}T08:00", f"{target}T12:00", f"{target}T16:00"],
                    "temperature_2m": [13.0, 17.5, 16.0],
                    "apparent_temperature": [12.0, 17.0, 15.0],
                    "precipitation_probability": [10, 20, 10],
                    "wind_speed_10m": [12.0, 16.0, 14.0],
                    "wind_gusts_10m": [20.0, 24.0, 21.0],
                    "weather_code": [2, 2, 1],
                },
            },
        )
    )
    result = await fetch_open_meteo_course_forecast(56.3433, -2.8027, target)
    assert result["data_mode"] == "forecast"
    assert result["temp_max_c"] == 18.4
    assert len(result["windows"]) == 3


@pytest.mark.asyncio
@respx.mock
async def test_nominatim_not_found_returns_guided_error() -> None:
    respx.get(NOMINATIM_SEARCH_URL).mock(return_value=httpx.Response(200, json=[]))
    result = await geocode_place_with_nominatim("Nonexistent Course XYZ")
    assert result["status"] == "error"
    assert result["error_code"] == "place_not_found"
    assert "recovery_guidance" in result


@pytest.mark.asyncio
@respx.mock
async def test_osrm_route_success() -> None:
    respx.get(url__startswith=OSRM_ROUTE_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "code": "Ok",
                "routes": [
                    {
                        "distance": 12400.0,
                        "duration": 1080.0,
                        "geometry": {
                            "type": "LineString",
                            "coordinates": [[-2.80, 56.34], [-2.79, 56.35]],
                        },
                    }
                ],
            },
        )
    )
    result = await calculate_osrm_driving_route(
        origin_latitude=56.34,
        origin_longitude=-2.80,
        destination_latitude=56.35,
        destination_longitude=-2.79,
        preferred_tee_time="09:00",
        warmup_minutes=45,
        buffer_minutes=15,
    )
    assert result["status"] == "ok"
    assert result["distance_km"] == 12.4
    assert result["duration_minutes"] == 18
    assert result["recommended_departure_time"] == "07:42"
    # Verify [lon, lat] was flipped to Leaflet's [lat, lon]
    assert result["route_geometry"][0] == [56.34, -2.8]
