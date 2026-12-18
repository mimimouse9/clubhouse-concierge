"""Public geocoding tool powered by OpenStreetMap Nominatim."""

from __future__ import annotations

from typing import Any

import httpx

from clubhouse_concierge.config import get_settings
from clubhouse_concierge.schemas import GeocodeResult, ToolErrorResponse

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"


async def geocode_place_with_nominatim(place_query: str) -> dict[str, Any]:
    """Resolve a golf course name, hotel, or city into WGS84 coordinates.

    Uses the public OpenStreetMap Nominatim search endpoint (no API key
    required). Always prefer passing the full course or hotel name together
    with its city and country for unambiguous matching.

    Args:
        place_query: Human-readable place name or address, for example
            ``"Old Course at St Andrews, Scotland"`` or
            ``"Rusacks St Andrews, UK"``.

    Returns:
        A validated dictionary matching ``GeocodeResult`` (with ``latitude``,
        ``longitude``, and ``display_name``) on success, or ``ToolErrorResponse``
        with concrete recovery guidance if no match is found or the service fails.
    """
    cleaned = place_query.strip()
    if len(cleaned) < 2:
        return ToolErrorResponse(
            error_code="invalid_place_query",
            message="The place query is too short to geocode.",
            recovery_guidance=(
                "Ask the user for a fuller location name including city and country, "
                "then retry `geocode_place_with_nominatim`."
            ),
            retryable=False,
        ).model_dump()

    settings = get_settings()
    headers = {"User-Agent": settings.public_api_user_agent, "Accept": "application/json"}
    params = {"q": cleaned, "format": "jsonv2", "limit": 1, "addressdetails": 0}

    try:
        async with httpx.AsyncClient(timeout=12.0, headers=headers) as client:
            response = await client.get(NOMINATIM_SEARCH_URL, params=params)
            response.raise_for_status()
            results = response.json()
    except httpx.TimeoutException:
        return ToolErrorResponse(
            error_code="nominatim_timeout",
            message=f"OpenStreetMap Nominatim timed out while locating '{cleaned}'.",
            recovery_guidance=(
                "Retry once after a brief moment. If it still times out, mark the "
                "weather or driving route as unavailable instead of guessing coordinates."
            ),
            retryable=True,
        ).model_dump()
    except httpx.HTTPStatusError as exc:
        return ToolErrorResponse(
            error_code="nominatim_http_error",
            message=f"OpenStreetMap Nominatim returned HTTP {exc.response.status_code}.",
            recovery_guidance=(
                "Do not fabricate coordinates. Inform the user that the public geocoder "
                "is temporarily unavailable and continue with other sections."
            ),
            retryable=exc.response.status_code >= 500 or exc.response.status_code == 429,
        ).model_dump()
    except httpx.HTTPError as exc:
        return ToolErrorResponse(
            error_code="nominatim_network_error",
            message=f"Network error contacting Nominatim: {exc}",
            recovery_guidance="Mark the dependent lookup unavailable and do not invent data.",
            retryable=True,
        ).model_dump()

    if not results:
        return ToolErrorResponse(
            error_code="place_not_found",
            message=f"No OpenStreetMap location matched '{cleaned}'.",
            recovery_guidance=(
                "Try shortening or clarifying the query (for example, drop 'Hotel' or "
                "add the city and country name). If it still fails, ask the user for the "
                "nearest town or postcode."
            ),
            retryable=False,
        ).model_dump()

    top = results[0]
    return GeocodeResult(
        query=cleaned,
        display_name=str(top.get("display_name", cleaned)),
        latitude=float(top["lat"]),
        longitude=float(top["lon"]),
    ).model_dump()
