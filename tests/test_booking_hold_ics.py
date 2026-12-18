"""Tests for HITL tee-time hold creation and RFC 5545 .ics rendering."""

from __future__ import annotations

from pathlib import Path

from clubhouse_concierge.memory.store import LocalJsonStore, set_store_for_tests
from clubhouse_concierge.schemas import BookingHoldRecord
from clubhouse_concierge.tools.booking_hold import (
    build_booking_hold_adk_tool,
    create_tee_time_hold_and_ics,
    render_booking_hold_ics,
)


def test_create_hold_and_render_ics(tmp_path: Path) -> None:
    store = LocalJsonStore(tmp_path)
    set_store_for_tests(store)
    try:
        result = create_tee_time_hold_and_ics(
            course_name="Old Course at St Andrews",
            course_location="St Andrews, Scotland",
            play_date="2026-06-15",
            tee_time="08:40",
            players=2,
            booking_channel="St Andrews Links Trust",
            booking_url="https://standrews.com",
            estimated_green_fee="Check booking link",
            departure_time="07:35",
        )
        assert result["status"] == "confirmed_calendar_hold"
        assert "No payment has been charged" in result["payment_disclaimer"]

        record = BookingHoldRecord.model_validate(result)
        saved = store.get_hold(record.hold_id)
        assert saved is not None

        ics = render_booking_hold_ics(record)
        assert "BEGIN:VCALENDAR" in ics
        assert "BEGIN:VEVENT" in ics
        assert "DTSTART:20260615T084000" in ics
        assert "Old Course at St Andrews" in ics
        assert "STATUS:TENTATIVE" in ics
    finally:
        set_store_for_tests(None)


def test_invalid_hold_returns_guided_error() -> None:
    result = create_tee_time_hold_and_ics(
        course_name="Valderrama",
        course_location="Spain",
        play_date="bad-date",
        tee_time="09:00",
    )
    assert result["status"] == "error"
    assert "YYYY-MM-DD" in result["recovery_guidance"]


def test_adk_tool_requires_confirmation() -> None:
    tool = build_booking_hold_adk_tool()
    assert tool.name == "create_tee_time_hold_and_ics"
    assert getattr(tool, "_require_confirmation", False) is True
