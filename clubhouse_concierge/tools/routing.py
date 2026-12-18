"""Public driving route & departure-time calculator powered by OSRM."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any
from urllib.parse import quote_plus

import httpx

from clubhouse_concierge.config import get_settings
from clubhouse_concierge.schemas import CoordinatePoint, DriveLogistics, ToolErrorResponse

OSRM_ROUTE_URL = "https://router.project-osrm.org/route/v1/driving"


def compute_recommended_departure_time(
    preferred_tee_time: str,
    drive_minutes: int,
    warmup_minutes: int = 45,
    buffer_minutes: int = 15,
) -> str:
    """Back-calculate when to leave the hotel before a tee time.

    Args:
        preferred_tee_time: Tee time formatted as ``HH:MM`` (24-hour).
        drive_minutes: Estimated driving time in minutes.
        warmup_minutes: Desired arrival time before tee-off for check-in/range.
        buffer_minutes: Extra cushion for traffic, parking, and bag drop.

    Returns:
        Formatted ``HH:MM`` departure time (24-hour local time).
    """
    tee_dt = datetime.strptime(preferred_tee_time, "%H:%M")
    depart_dt = tee_dt - timedelta(minutes=drive_minutes + warmup_minutes + buffer_minutes)
    return depart_dt.strftime("%H:%M")


async def calculate_osrm_driving_route(
    origin_latitude: float,
    origin_longitude: float,
    destination_latitude: float,
    destination_longitude: float,
    origin_label: str = "Hotel",
    destination_label: str = "Golf Course",
    preferred_tee_time: str = "",
    warmup_minutes: int = 45,
    buffer_minutes: int = 15,
) -> dict[str, Any]:
    """Calculate the driving distance, duration, polyline, and departure time.

    Queries the public OSRM (Open Source Routing Machine) driving endpoint using
    OpenStreetMap road data (no API key required). Because OSRM provides
    free-flow estimates without live traffic, this tool automatically builds a
    clickable Google Maps and OpenStreetMap directions link and adds a default
    safety buffer when computing departure time.

    Args:
        origin_latitude: Hotel/starting latitude (-90 to 90).
        origin_longitude: Hotel/starting longitude (-180 to 180).
        destination_latitude: Golf course latitude (-90 to 90).
        destination_longitude: Golf course longitude (-180 to 180).
        origin_label: Display label for the hotel/starting location.
        destination_label: Display label for the golf course.
        preferred_tee_time: Optional ``HH:MM`` (24-hour) tee time.
        warmup_minutes: Minutes to arrive before tee-off for check-in/warmup.
        buffer_minutes: Extra traffic/parking buffer minutes.

    Returns:
        A validated dictionary matching ``DriveLogistics`` on success, or
        ``ToolErrorResponse`` with recovery instructions on failure.
    """
    if preferred_tee_time:
        try:
            datetime.strptime(preferred_tee_time, "%H:%M")
        except ValueError:
            return ToolErrorResponse(
                error_code="invalid_tee_time",
                message=f"'{preferred_tee_time}' is not valid HH:MM 24-hour time.",
                recovery_guidance="Convert tee time to HH:MM (e.g. '09:30') and retry.",
                retryable=False,
            ).model_dump()

    url = (
        f"{OSRM_ROUTE_URL}/"
        f"{origin_longitude:.6f},{origin_latitude:.6f};"
        f"{destination_longitude:.6f},{destination_latitude:.6f}"
    )
    params = {"overview": "simplified", "geometries": "geojson"}
    settings = get_settings()

    try:
        async with httpx.AsyncClient(
            timeout=12.0, headers={"User-Agent": settings.public_api_user_agent}
        ) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            payload = response.json()
    except httpx.TimeoutException:
        return ToolErrorResponse(
            error_code="osrm_timeout",
            message="OSRM routing service timed out.",
            recovery_guidance="Retry once; if it fails, return status='unavailable' and include the Google Maps link.",
            retryable=True,
        ).model_dump()
    except httpx.HTTPError as exc:
        return ToolErrorResponse(
            error_code="osrm_http_error",
            message=f"OSRM routing request failed: {exc}",
            recovery_guidance="Do not invent drive times. Inform the user to check the map link directly.",
            retryable=True,
        ).model_dump()

    routes = payload.get("routes") or []
    if payload.get("code") != "Ok" or not routes:
        return ToolErrorResponse(
            error_code="no_driving_route",
            message="No drivable route was found between the hotel and golf course.",
            recovery_guidance=(
                "The hotel and course may be separated by water or a long distance. "
                "Ask the user to double-check both locations."
            ),
            retryable=False,
        ).model_dump()

    best = routes[0]
    distance_km = round(float(best["distance"]) / 1000.0, 1)
    distance_miles = round(distance_km * 0.621371, 1)
    duration_minutes = max(1, round(float(best["duration"]) / 60.0))

    # OSRM GeoJSON uses [lon, lat]; Leaflet expects [lat, lon]
    raw_coords = best.get("geometry", {}).get("coordinates", [])
    leaflet_coords = [[round(float(lat), 5), round(float(lon), 5)] for lon, lat in raw_coords]

    departure_time = ""
    if preferred_tee_time:
        departure_time = compute_recommended_departure_time(
            preferred_tee_time=preferred_tee_time,
            drive_minutes=duration_minutes,
            warmup_minutes=warmup_minutes,
            buffer_minutes=buffer_minutes,
        )

    origin_q = quote_plus(f"{origin_latitude:.6f},{origin_longitude:.6f}")
    dest_q = quote_plus(f"{destination_latitude:.6f},{destination_longitude:.6f}")
    gmaps_url = (
        f"https://www.google.com/maps/dir/?api=1&origin={origin_q}"
        f"&destination={dest_q}&travelmode=driving"
    )
    osm_url = (
        "https://www.openstreetmap.org/directions?engine=fossgis_osrm_car"
        f"&route={origin_latitude:.5f}%2C{origin_longitude:.5f}%3B"
        f"{destination_latitude:.5f}%2C{destination_longitude:.5f}"
    )

    return DriveLogistics(
        status="ok",
        origin_label=origin_label,
        destination_label=destination_label,
        distance_km=distance_km,
        distance_miles=distance_miles,
        duration_minutes=duration_minutes,
        recommended_buffer_minutes=buffer_minutes,
        warmup_minutes=warmup_minutes,
        preferred_tee_time=preferred_tee_time,
        recommended_departure_time=departure_time,
        origin_coords=CoordinatePoint(latitude=origin_latitude, longitude=origin_longitude),
        destination_coords=CoordinatePoint(
            latitude=destination_latitude, longitude=destination_longitude
        ),
        route_geometry=leaflet_coords,
        google_maps_url=gmaps_url,
        osm_directions_url=osm_url,
        notes=(
            f"Estimated free-flow drive of {duration_minutes} min ({distance_km} km). "
            f"Check live traffic before departing; {buffer_minutes} min buffer included."
        ),
    ).model_dump()
