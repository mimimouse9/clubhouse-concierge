"""Public golf weather forecast tool powered by Open-Meteo (no API key)."""

from __future__ import annotations

import asyncio
from datetime import date
from typing import Any

import httpx

from clubhouse_concierge.config import get_settings
from clubhouse_concierge.schemas import ToolErrorResponse, WeatherOutfitBrief, WeatherWindow

OPEN_METEO_FORECAST_URL = "https://api.open-meteo.com/v1/forecast"

WMO_WEATHER_CODES: dict[int, str] = {
    0: "Clear sky",
    1: "Mainly clear",
    2: "Partly cloudy",
    3: "Overcast",
    45: "Fog",
    48: "Depositing rime fog",
    51: "Light drizzle",
    53: "Moderate drizzle",
    55: "Dense drizzle",
    61: "Light rain",
    63: "Moderate rain",
    65: "Heavy rain",
    66: "Light freezing rain",
    67: "Heavy freezing rain",
    71: "Light snowfall",
    73: "Moderate snowfall",
    75: "Heavy snowfall",
    80: "Light rain showers",
    81: "Moderate rain showers",
    82: "Heavy rain showers",
    95: "Thunderstorm",
    96: "Thunderstorm with slight hail",
    99: "Thunderstorm with heavy hail",
}


def build_outfit_guidance(
    *,
    temp_min_c: float,
    temp_max_c: float,
    rain_prob_pct: int,
    wind_max_kmh: float,
    uv_max: float | None,
    sensitivity: str = "balanced",
) -> tuple[list[str], list[str]]:
    """Generate deterministic golf outfit and packing recommendations."""
    offset = -2.0 if sensitivity == "runs_cold" else (2.0 if sensitivity == "runs_warm" else 0.0)
    eff_min = temp_min_c + offset
    eff_max = temp_max_c + offset

    outfit: list[str] = []
    packing: list[str] = ["Breathable golf glove(s)", "Refillable water bottle", "Extra tees & ball marker"]

    if eff_max < 10:
        outfit.append("Thermal base layer under a lined windproof pullover or insulated golf gilet.")
        outfit.append("Thermal or wind-resistant golf trousers and warm merino socks.")
        packing.extend(["Beanie or ear warmer", "Winter golf mitts / hand warmers"])
    elif eff_max < 17:
        outfit.append("Moisture-wicking polo layered with a quarter-zip mid-layer or light sweater.")
        outfit.append("Full-length tailored golf trousers.")
    elif eff_max < 24:
        outfit.append("Breathable polo shirt; start with a light packable layer for the early holes.")
        outfit.append("Lightweight trousers or tailored golf shorts (verify course dress code).")
    else:
        outfit.append("Ultra-light, moisture-wicking polo in a light color for sun reflection.")
        outfit.append("Breathable golf shorts or airy performance trousers (check dress code).")
        packing.append("Electrolyte packets & cooling towel")

    if eff_max - eff_min >= 8:
        outfit.append("Wide temperature swing expected — dress in easy-to-shed layers.")

    if wind_max_kmh >= 25:
        outfit.append("Pack a snug windproof shell; expect gusts affecting club selection.")
        packing.append("Fitted cap (avoids blowing off in gusts)")
    elif wind_max_kmh >= 15:
        outfit.append("Light breeze likely — a wind-resistant vest or quarter-zip helps on exposed holes.")

    if rain_prob_pct >= 50:
        outfit.append("Waterproof jacket, waterproof trousers, and waterproof spiked/spikeless golf shoes.")
        packing.extend(["Golf umbrella", "Rain gloves (pair)", "Extra dry towel & bag rain hood", "Spare socks"])
    elif rain_prob_pct >= 25:
        outfit.append("Carry a lightweight packable waterproof jacket and wear water-resistant shoes.")
        packing.extend(["Compact golf umbrella", "Extra dry towel"])

    if uv_max is not None and uv_max >= 6:
        outfit.append("High UV index — wear sunglasses and a peaked cap or wide-brim hat.")
        packing.append("SPF 50+ sunscreen & SPF lip balm")
    elif uv_max is not None and uv_max >= 3:
        packing.append("SPF 30+ sunscreen & sunglasses")

    return outfit, packing


def _slice_window(
    label: str,
    hours: range,
    hourly_times: list[str],
    temps: list[float],
    apparent: list[float],
    rain_probs: list[int],
    winds: list[float],
    gusts: list[float],
    codes: list[int],
) -> WeatherWindow | None:
    indices: list[int] = []
    for idx, ts in enumerate(hourly_times):
        try:
            hour = int(ts.split("T")[1].split(":")[0])
        except (IndexError, ValueError):
            continue
        if hour in hours:
            indices.append(idx)
    if not indices:
        return None
    mid = indices[len(indices) // 2]
    return WeatherWindow(
        label=label,
        temp_c=round(sum(temps[i] for i in indices) / len(indices), 1),
        feels_like_c=round(sum(apparent[i] for i in indices) / len(indices), 1),
        precipitation_probability_pct=max(int(rain_probs[i]) for i in indices),
        wind_kmh=round(max(winds[i] for i in indices), 1),
        wind_gust_kmh=round(max(gusts[i] for i in indices), 1) if gusts else None,
        condition=WMO_WEATHER_CODES.get(int(codes[mid]), "Variable conditions"),
    )


async def fetch_open_meteo_course_forecast(
    latitude: float,
    longitude: float,
    play_date: str,
    outfit_sensitivity: str = "balanced",
) -> dict[str, Any]:
    """Fetch real weather forecast and outfit advice for a golf course and date.

    Queries the free, public Open-Meteo Forecast API (up to 16 days ahead) in
    the course's local timezone. When ``play_date`` is further than 15 days out
    or in the past, returns an honest ``outside_forecast_window`` status rather
    than inventing a forecast.

    Args:
        latitude: Course latitude in decimal degrees (-90 to 90).
        longitude: Course longitude in decimal degrees (-180 to 180).
        play_date: Target date in ISO format ``YYYY-MM-DD``.
        outfit_sensitivity: Golfer thermal preference: ``"runs_cold"``,
            ``"balanced"``, or ``"runs_warm"``.

    Returns:
        A validated dictionary matching ``WeatherOutfitBrief`` on success, or
        ``ToolErrorResponse`` with recovery instructions on failure.
    """
    try:
        target = date.fromisoformat(play_date)
    except ValueError:
        return ToolErrorResponse(
            error_code="invalid_play_date",
            message=f"'{play_date}' is not a valid ISO date (YYYY-MM-DD).",
            recovery_guidance="Reformat the date as YYYY-MM-DD and retry.",
            retryable=False,
        ).model_dump()

    if not (-90.0 <= latitude <= 90.0 and -180.0 <= longitude <= 180.0):
        return ToolErrorResponse(
            error_code="invalid_coordinates",
            message="Latitude/longitude values are out of valid WGS84 bounds.",
            recovery_guidance="Re-run `geocode_place_with_nominatim` to obtain valid coordinates.",
            retryable=False,
        ).model_dump()

    days_ahead = (target - date.today()).days
    if days_ahead < -1 or days_ahead > 15:
        return WeatherOutfitBrief(
            target_date=play_date,
            data_mode="outside_forecast_window",
            summary=(
                f"{play_date} is outside Open-Meteo's live 16-day forecast window "
                f"(currently {days_ahead} days from today). Re-check closer to your "
                "tee time for accurate hourly weather and outfit guidance."
            ),
            outfit_recommendations=[
                "Check back within 14 days of your round for a live forecast.",
                "Plan versatile layers (breathable polo, light quarter-zip, packable rain shell).",
            ],
            packing_checklist=[
                "Light packable waterproof jacket",
                "Layering mid-layer",
                "Sunscreen, cap, and sunglasses",
            ],
        ).model_dump()

    settings = get_settings()
    params = {
        "latitude": round(latitude, 5),
        "longitude": round(longitude, 5),
        "start_date": play_date,
        "end_date": play_date,
        "timezone": "auto",
        "hourly": "temperature_2m,apparent_temperature,precipitation_probability,wind_speed_10m,wind_gusts_10m,weather_code",
        "daily": "temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_speed_10m_max,uv_index_max,sunrise,sunset,weather_code",
    }

    last_exc: Exception | None = None
    payload: dict[str, Any] = {}
    for attempt in range(3):
        try:
            async with httpx.AsyncClient(
                timeout=12.0, headers={"User-Agent": settings.public_api_user_agent}
            ) as client:
                response = await client.get(OPEN_METEO_FORECAST_URL, params=params)
                if response.status_code in {429, 500, 502, 503, 504} and attempt < 2:
                    await asyncio.sleep(0.5 * (attempt + 1))
                    continue
                response.raise_for_status()
                payload = response.json()
                last_exc = None
                break
        except (httpx.TimeoutException, httpx.HTTPError) as exc:
            last_exc = exc
            if attempt < 2:
                await asyncio.sleep(0.5 * (attempt + 1))
                continue

    if isinstance(last_exc, httpx.TimeoutException):
        return ToolErrorResponse(
            error_code="open_meteo_timeout",
            message="Open-Meteo forecast API timed out after retries.",
            recovery_guidance="Mark weather data_mode to 'unavailable' and do not invent data.",
            retryable=True,
        ).model_dump()
    if last_exc is not None:
        return ToolErrorResponse(
            error_code="open_meteo_http_error",
            message=f"Open-Meteo forecast request failed: {last_exc}",
            recovery_guidance="Set weather data_mode to 'unavailable' and advise checking a local forecast.",
            retryable=True,
        ).model_dump()

    daily = payload.get("daily", {})
    hourly = payload.get("hourly", {})
    if not daily.get("temperature_2m_max"):
        return ToolErrorResponse(
            error_code="open_meteo_empty_response",
            message="Open-Meteo returned no daily forecast rows for the requested date.",
            recovery_guidance="Mark weather unavailable without inventing temperatures.",
            retryable=False,
        ).model_dump()

    t_min = float(daily["temperature_2m_min"][0])
    t_max = float(daily["temperature_2m_max"][0])
    rain_max = int(daily.get("precipitation_probability_max", [0])[0] or 0)
    wind_max = float(daily.get("wind_speed_10m_max", [0.0])[0] or 0.0)
    uv_raw = daily.get("uv_index_max", [None])[0]
    uv_max = float(uv_raw) if uv_raw is not None else None
    day_code = int(daily.get("weather_code", [0])[0] or 0)
    day_condition = WMO_WEATHER_CODES.get(day_code, "Variable conditions")

    sunrise = str(daily.get("sunrise", [""])[0]).split("T")[-1]
    sunset = str(daily.get("sunset", [""])[0]).split("T")[-1]

    windows: list[WeatherWindow] = []
    h_times = hourly.get("time", [])
    if h_times:
        for label, hrs in [
            ("Morning (07:00–11:00)", range(7, 11)),
            ("Midday (11:00–15:00)", range(11, 15)),
            ("Afternoon (15:00–19:00)", range(15, 19)),
        ]:
            win = _slice_window(
                label=label,
                hours=hrs,
                hourly_times=h_times,
                temps=hourly.get("temperature_2m", []),
                apparent=hourly.get("apparent_temperature", []),
                rain_probs=hourly.get("precipitation_probability", []),
                winds=hourly.get("wind_speed_10m", []),
                gusts=hourly.get("wind_gusts_10m", []),
                codes=hourly.get("weather_code", []),
            )
            if win:
                windows.append(win)

    outfit, packing = build_outfit_guidance(
        temp_min_c=t_min,
        temp_max_c=t_max,
        rain_prob_pct=rain_max,
        wind_max_kmh=wind_max,
        uv_max=uv_max,
        sensitivity=outfit_sensitivity,
    )

    summary = (
        f"{day_condition} expected, with temperatures from {t_min:.0f}°C to {t_max:.0f}°C, "
        f"up to {rain_max}% chance of precipitation, and peak winds near {wind_max:.0f} km/h."
    )

    return WeatherOutfitBrief(
        target_date=play_date,
        data_mode="forecast",
        summary=summary,
        temp_min_c=round(t_min, 1),
        temp_max_c=round(t_max, 1),
        precipitation_probability_max_pct=rain_max,
        wind_speed_max_kmh=round(wind_max, 1),
        uv_index_max=round(uv_max, 1) if uv_max is not None else None,
        sunrise=sunrise,
        sunset=sunset,
        windows=windows,
        outfit_recommendations=outfit,
        packing_checklist=packing,
    ).model_dump()
