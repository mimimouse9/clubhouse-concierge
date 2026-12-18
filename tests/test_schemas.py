"""Strict Pydantic v2 schema validation tests."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from clubhouse_concierge.schemas import (
    BookingHoldRequest,
    GolferProfile,
    ResearchRequest,
    ToolErrorResponse,
)


def test_research_request_valid() -> None:
    req = ResearchRequest(
        course_name="Old Course at St Andrews",
        play_date="2026-06-15",
        hotel_location="Rusacks St Andrews",
        preferred_tee_time="08:40",
        warmup_minutes=45,
    )
    assert req.play_date == "2026-06-15"
    assert req.preferred_tee_time == "08:40"


def test_research_request_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        ResearchRequest(
            course_name="Pinehurst No. 2",
            play_date="2026-06-15",
            unexpected_field="nope",  # type: ignore[call-arg]
        )


def test_research_request_rejects_bad_date_and_time() -> None:
    with pytest.raises(ValidationError):
        ResearchRequest(course_name="Pinehurst No. 2", play_date="15-06-2026")
    with pytest.raises(ValidationError):
        ResearchRequest(
            course_name="Pinehurst No. 2",
            play_date="2026-06-15",
            preferred_tee_time="25:99",
        )


def test_booking_hold_bounds() -> None:
    with pytest.raises(ValidationError):
        BookingHoldRequest(
            course_name="Valderrama",
            course_location="Spain",
            play_date="2026-07-10",
            tee_time="09:00",
            players=6,
        )


def test_golfer_profile_bounds() -> None:
    profile = GolferProfile(handicap_index=12.4, mobility_preference="walking")
    assert profile.handicap_index == 12.4
    with pytest.raises(ValidationError):
        GolferProfile(handicap_index=80.0)


def test_tool_error_response_shape() -> None:
    err = ToolErrorResponse(
        error_code="place_not_found",
        message="No match",
        recovery_guidance="Try adding city and country.",
    )
    assert err.status == "error"
    assert err.retryable is False
