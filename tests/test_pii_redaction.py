"""Tests for deterministic PII redaction across strings and nested payloads."""

from __future__ import annotations

from clubhouse_concierge.observability.pii import PiiRedactor


def test_redacts_common_pii_in_text() -> None:
    redactor = PiiRedactor(use_cloud_dlp=False)
    sample = (
        "Contact golfer@example.com or +44 20 7946 0958, "
        "staying at 42 Oak Avenue, card 4111-2222-3333-4444, SSN 123-45-6789."
    )
    cleaned = redactor.redact_text(sample)
    assert "golfer@example.com" not in cleaned
    assert "7946" not in cleaned
    assert "42 Oak Avenue" not in cleaned
    assert "4111" not in cleaned
    assert "123-45-6789" not in cleaned
    assert "[REDACTED_EMAIL]" in cleaned
    assert "[REDACTED_CARD]" in cleaned
    assert "[REDACTED_ADDRESS]" in cleaned


def test_redacts_sensitive_keys_in_nested_payload() -> None:
    redactor = PiiRedactor(use_cloud_dlp=False)
    payload = {
        "course_name": "Torrey Pines South",
        "hotel_location": "The Lodge at Torrey Pines, La Jolla",
        "nested": {"email": "test@example.com", "safe_note": "Prefers early morning"},
    }
    cleaned = redactor.redact_payload(payload)
    assert cleaned["course_name"] == "Torrey Pines South"
    assert cleaned["hotel_location"] == "[REDACTED]"
    assert cleaned["nested"]["email"] == "[REDACTED]"
    assert cleaned["nested"]["safe_note"] == "Prefers early morning"
