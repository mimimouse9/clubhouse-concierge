"""Active PII redaction pipeline for logs, traces, and long-term memory.

In production on GCP (``ENABLE_CLOUD_DLP=true``), this uses Google Cloud
Sensitive Data Protection (DLP API) to inspect and mask sensitive values before
they are logged or stored. When running locally, in offline CI, or if Cloud DLP
is unreachable, it deterministically falls back to strict regex scrubbing so
sensitive data is never written unredacted.
"""

from __future__ import annotations

import re
from typing import Any

# Sensitive dictionary keys whose values are always masked in logs/memory
SENSITIVE_KEYS: frozenset[str] = frozenset(
    {
        "hotel_location",
        "origin_label",
        "hotel_address",
        "address",
        "street_address",
        "email",
        "phone",
        "phone_number",
        "credit_card",
        "card_number",
        "password",
        "api_key",
        "token",
        "secret",
        "authorization",
        "ssn",
    }
)

_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    # Email addresses
    (re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"), "[REDACTED_EMAIL]"),
    # Payment card numbers (13–19 digits with optional spaces/dashes)
    (re.compile(r"\b(?:\d[ -]*?){13,19}\b"), "[REDACTED_CARD]"),
    # International / local phone numbers
    (
        re.compile(r"(?<!\w)(?:\+?\d{1,3}[\s.-]?)?(?:\(\d{2,4}\)|\d{2,4})[\s.-]\d{3,4}[\s.-]\d{3,4}(?!\w)"),
        "[REDACTED_PHONE]",
    ),
    # US SSN pattern
    (re.compile(r"\b\d{3}-\d{2}-\d{4}\b"), "[REDACTED_SSN]"),
    # Google API keys / Bearer tokens
    (re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b"), "[REDACTED_API_KEY]"),
    (re.compile(r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*"), "Bearer [REDACTED_TOKEN]"),
    # Street addresses (e.g., "123 High Street", "45 Oak Ave")
    (
        re.compile(
            r"\b\d{1,5}\s+[A-Za-z0-9.\- ]{2,40}\s+"
            r"(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Way|Place|Pl|Court|Ct)\b\.?",
            re.IGNORECASE,
        ),
        "[REDACTED_ADDRESS]",
    ),
]


class PiiRedactor:
    """Scrubs PII from free text and nested JSON-like structures."""

    def __init__(self, *, use_cloud_dlp: bool = False, project_id: str = "") -> None:
        self.use_cloud_dlp = use_cloud_dlp and bool(project_id)
        self.project_id = project_id
        self._dlp_client: Any = None

    def _get_dlp_client(self) -> Any:
        if self._dlp_client is None:
            from google.cloud import dlp_v2  # type: ignore[import-untyped]

            self._dlp_client = dlp_v2.DlpServiceClient()
        return self._dlp_client

    def redact_text_regex(self, text: str) -> str:
        """Apply deterministic regex redaction to a string."""
        cleaned = text
        for pattern, replacement in _PATTERNS:
            cleaned = pattern.sub(replacement, cleaned)
        return cleaned

    def redact_text(self, text: str) -> str:
        """Redact PII from text using Cloud DLP when enabled, plus regex."""
        if not text:
            return text
        cleaned = self.redact_text_regex(text)
        if not self.use_cloud_dlp:
            return cleaned
        try:  # pragma: no cover - requires live Cloud DLP API
            client = self._get_dlp_client()
            parent = f"projects/{self.project_id}"
            inspect_config = {
                "info_types": [
                    {"name": "EMAIL_ADDRESS"},
                    {"name": "PHONE_NUMBER"},
                    {"name": "STREET_ADDRESS"},
                    {"name": "PERSON_NAME"},
                    {"name": "CREDIT_CARD_NUMBER"},
                    {"name": "US_SOCIAL_SECURITY_NUMBER"},
                ]
            }
            deidentify_config = {
                "info_type_transformations": {
                    "transformations": [
                        {
                            "primitive_transformation": {
                                "replace_with_info_type_config": {}
                            }
                        }
                    ]
                }
            }
            response = client.deidentify_content(
                request={
                    "parent": parent,
                    "deidentify_config": deidentify_config,
                    "inspect_config": inspect_config,
                    "item": {"value": cleaned},
                }
            )
            return response.item.value
        except Exception:
            # Always fall back safely to regex-redacted text; never leak raw input.
            return cleaned

    def redact_payload(self, value: Any) -> Any:
        """Recursively redact PII across dicts, lists, and strings."""
        if isinstance(value, str):
            return self.redact_text(value)
        if isinstance(value, dict):
            redacted: dict[str, Any] = {}
            for key, item in value.items():
                key_lower = str(key).lower()
                if key_lower in SENSITIVE_KEYS:
                    redacted[str(key)] = "[REDACTED]"
                else:
                    redacted[str(key)] = self.redact_payload(item)
            return redacted
        if isinstance(value, list):
            return [self.redact_payload(item) for item in value]
        if isinstance(value, tuple):
            return [self.redact_payload(item) for item in value]
        return value


_default_redactor: PiiRedactor | None = None


def get_redactor() -> PiiRedactor:
    """Return the configured process-wide ``PiiRedactor``."""
    global _default_redactor
    if _default_redactor is None:
        try:
            from clubhouse_concierge.config import get_settings

            settings = get_settings()
            _default_redactor = PiiRedactor(
                use_cloud_dlp=settings.enable_cloud_dlp and settings.has_gcp_project,
                project_id=settings.google_cloud_project,
            )
        except Exception:
            _default_redactor = PiiRedactor(use_cloud_dlp=False)
    return _default_redactor
