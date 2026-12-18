"""Human-in-the-Loop (HITL) tee-time calendar hold & .ics generator.

This tool is wrapped with ADK's ``FunctionTool(..., require_confirmation=True)``
so the runtime explicitly pauses and emits an ``adk_request_confirmation``
event before creating the hold. It never charges a payment method or pretends
to reserve live inventory; it stores a confirmed personal calendar hold and
builds a real downloadable RFC 5545 ``.ics`` calendar invite.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from pydantic import ValidationError

from clubhouse_concierge.memory.store import get_store
from clubhouse_concierge.schemas import BookingHoldRecord, BookingHoldRequest, ToolErrorResponse


def _escape_ics_text(value: str) -> str:
    return (
        value.replace("\\", "\\\\")
        .replace(";", "\\;")
        .replace(",", "\\,")
        .replace("\n", "\\n")
    )


def render_booking_hold_ics(record: BookingHoldRecord) -> str:
    """Render a valid RFC 5545 ``.ics`` calendar event for a booking hold."""
    req = record.request
    start_dt = datetime.strptime(f"{req.play_date} {req.tee_time}", "%Y-%m-%d %H:%M")
    end_dt = start_dt + timedelta(minutes=req.estimated_duration_minutes)
    dtstamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")

    description_lines = [
        f"Course: {req.course_name}",
        f"Players: {req.players}",
        f"Published / Estimated Green Fee: {req.estimated_green_fee}",
        f"Booking Channel: {req.booking_channel}",
    ]
    if req.booking_url:
        description_lines.append(f"Booking Link: {req.booking_url}")
    if req.departure_time:
        description_lines.append(f"Recommended Hotel Departure: {req.departure_time}")
    if req.notes:
        description_lines.append(f"Notes: {req.notes}")
    description_lines.append("")
    description_lines.append(record.payment_disclaimer)

    lines = [
        "BEGIN:VCALENDAR",
        "VERSION:2.0",
        "PRODID:-//Clubhouse Concierge//Golf Trip Planner//EN",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "BEGIN:VEVENT",
        f"UID:{record.hold_id}@clubhouse-concierge.local",
        f"DTSTAMP:{dtstamp}",
        f"DTSTART:{start_dt.strftime('%Y%m%dT%H%M%S')}",
        f"DTEND:{end_dt.strftime('%Y%m%dT%H%M%S')}",
        f"SUMMARY:{_escape_ics_text(f'Golf Hold: {req.course_name}')}",
        f"LOCATION:{_escape_ics_text(req.course_location)}",
        f"DESCRIPTION:{_escape_ics_text(chr(10).join(description_lines))}",
        "STATUS:TENTATIVE",
        "END:VEVENT",
        "END:VCALENDAR",
        "",
    ]
    return "\r\n".join(lines)


def create_tee_time_hold_and_ics(
    course_name: str,
    course_location: str,
    play_date: str,
    tee_time: str,
    players: int = 1,
    booking_channel: str = "Official Course Website",
    booking_url: str = "",
    estimated_green_fee: str = "Confirm on booking link",
    estimated_duration_minutes: int = 255,
    departure_time: str = "",
    notes: str = "",
) -> dict[str, Any]:
    """Create a confirmed personal tee-time calendar hold and booking handoff.

    IMPORTANT: This action is gated by ADK human-in-the-loop confirmation
    (``require_confirmation=True``). It persists a tentative hold record and
    generates a downloadable ``.ics`` calendar file. It does NOT charge a card
    or reserve a live tee time directly with the golf course.

    Args:
        course_name: Full name of the golf course.
        course_location: City and country of the course.
        play_date: Target date in ISO format ``YYYY-MM-DD``.
        tee_time: Target tee time in 24-hour ``HH:MM`` format.
        players: Number of golfers (1 to 4).
        booking_channel: Public channel where the user will finalize booking.
        booking_url: Direct public URL to complete the reservation, if known.
        estimated_green_fee: Published rate or range from public sources.
        estimated_duration_minutes: Expected round length in minutes (default 255).
        departure_time: Optional calculated ``HH:MM`` hotel departure time.
        notes: Optional personal notes (do not include payment card numbers).

    Returns:
        A validated ``BookingHoldRecord`` dictionary containing ``hold_id``,
        ``ics_download_path``, and ``handoff_message``, or ``ToolErrorResponse``.
    """
    try:
        req = BookingHoldRequest(
            course_name=course_name,
            course_location=course_location,
            play_date=play_date,
            tee_time=tee_time,
            players=players,
            booking_channel=booking_channel,
            booking_url=booking_url,
            estimated_green_fee=estimated_green_fee,
            estimated_duration_minutes=estimated_duration_minutes,
            departure_time=departure_time,
            notes=notes,
        )
    except ValidationError as exc:
        return ToolErrorResponse(
            error_code="invalid_booking_hold_request",
            message=f"Invalid booking hold parameters: {exc.errors()[0]['msg']}",
            recovery_guidance=(
                "Ensure play_date is YYYY-MM-DD, tee_time is HH:MM (24h), and players "
                "is between 1 and 4, then ask the user to re-confirm."
            ),
            retryable=False,
        ).model_dump()

    hold_id = f"hold-{uuid.uuid4().hex[:10]}"
    eu_date = datetime.strptime(req.play_date, "%Y-%m-%d").strftime("%d.%m.%Y")
    handoff = (
        f"Tentative hold for {req.players} golfer(s) at {req.course_name} on "
        f"{eu_date} at {req.tee_time}. Complete the actual reservation via "
        f"{req.booking_channel}"
        + (f" ({req.booking_url})." if req.booking_url else ".")
    )
    record = BookingHoldRecord(
        hold_id=hold_id,
        created_at=datetime.now(UTC).isoformat(),
        request=req,
        ics_download_path=f"/api/holds/{hold_id}/ics",
        handoff_message=handoff,
    )
    get_store().save_hold(record)
    return record.model_dump()


def build_booking_hold_adk_tool() -> Any:
    """Wrap ``create_tee_time_hold_and_ics`` in an ADK HITL ``FunctionTool``."""
    from google.adk.tools import FunctionTool

    return FunctionTool(create_tee_time_hold_and_ics, require_confirmation=True)
