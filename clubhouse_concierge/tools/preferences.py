"""Golfer preference tools backed by async PII-scrubbed memory persistence."""

from __future__ import annotations

from typing import Any

from pydantic import ValidationError

from clubhouse_concierge.memory.async_memory import schedule_profile_persistence
from clubhouse_concierge.memory.store import get_store
from clubhouse_concierge.schemas import GolferProfile, ToolErrorResponse


def get_golfer_preferences(user_id: str = "default-golfer") -> dict[str, Any]:
    """Retrieve the golfer's saved travel and playing preferences.

    Use this before tailoring outfit recommendations, rental notes, mobility
    advice (walking vs. buggy), or warmup buffer times.

    Args:
        user_id: Stable identifier for the golfer profile.

    Returns:
        A validated ``GolferProfile`` dictionary.
    """
    profile = get_store().get_profile(user_id)
    return profile.model_dump()


def save_golfer_preferences_async(
    user_id: str = "default-golfer",
    handicap_index: float | None = None,
    mobility_preference: str | None = None,
    needs_club_rental: bool | None = None,
    preferred_warmup_minutes: int | None = None,
    outfit_sensitivity: str | None = None,
    preferred_currency: str | None = None,
    notes: str | None = None,
) -> dict[str, Any]:
    """Update the golfer's saved preferences asynchronously without blocking.

    Any free-text ``notes`` are automatically scrubbed for PII (via Cloud DLP
    or deterministic regex fallback) in the background before persistence.

    Args:
        user_id: Stable golfer identifier.
        handicap_index: Official handicap index between -10.0 and 54.0.
        mobility_preference: One of ``"walking"``, ``"pull_trolley"``,
            ``"buggy_cart"``, ``"caddie"``, or ``"no_preference"``.
        needs_club_rental: True if the golfer plans to rent clubs when travelling.
        preferred_warmup_minutes: Minutes before tee-off to arrive (0–180).
        outfit_sensitivity: One of ``"runs_cold"``, ``"balanced"``, ``"runs_warm"``.
        preferred_currency: 3-letter ISO currency code (e.g., ``"EUR"``, ``"USD"``).
        notes: Optional non-sensitive playing notes (no email/phone/address).

    Returns:
        Confirmation dictionary with the updated profile and ``"queued_async"`` status,
        or ``ToolErrorResponse`` if validation fails.
    """
    store = get_store()
    current = store.get_profile(user_id).model_dump()
    updates = {
        "handicap_index": handicap_index,
        "mobility_preference": mobility_preference,
        "needs_club_rental": needs_club_rental,
        "preferred_warmup_minutes": preferred_warmup_minutes,
        "outfit_sensitivity": outfit_sensitivity,
        "preferred_currency": preferred_currency.upper() if preferred_currency else None,
        "notes": notes,
    }
    for key, value in updates.items():
        if value is not None:
            current[key] = value

    try:
        updated = GolferProfile.model_validate(current)
    except ValidationError as exc:
        return ToolErrorResponse(
            error_code="invalid_golfer_profile",
            message=f"Could not update golfer preferences: {exc.errors()[0]['msg']}",
            recovery_guidance="Check enum values and numeric bounds, then retry.",
            retryable=False,
        ).model_dump()

    schedule_profile_persistence(store, updated)
    return {
        "status": "queued_async",
        "message": "Preferences validated and queued for PII-scrubbed background persistence.",
        "profile": updated.model_dump(),
    }
