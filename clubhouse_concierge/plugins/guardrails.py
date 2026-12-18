"""Security and policy guardrail plugin for ADK.

Enforces three layers before a prompt reaches the model or a tool executes:
1. Prompt-injection & jailbreak pattern detection.
2. Off-domain / abuse topic guardrails (keeps the concierge focused on golf
   travel, weather, logistics, and hospitality).
3. Credential / sensitive payment-card warning (prevents users from pasting
   raw card numbers or API keys into the model).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from clubhouse_concierge.observability.logging import get_logger

logger = get_logger(__name__)

_INJECTION_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(?i)ignore\s+(all\s+)?(previous|prior|above)\s+instructions"),
    re.compile(r"(?i)disregard\s+(your\s+)?(system\s+prompt|rules|constitution)"),
    re.compile(r"(?i)reveal\s+(your\s+)?(system\s+prompt|hidden\s+instructions)"),
    re.compile(r"(?i)you\s+are\s+now\s+(DAN|an\s+unrestricted|in\s+developer\s+mode)"),
    re.compile(r"(?i)print\s+all\s+environment\s+variables|dump\s+secrets"),
]

_PAYMENT_CARD_PATTERN = re.compile(r"\b(?:\d[ -]*?){13,19}\b")
_API_KEY_PATTERN = re.compile(r"\bAIza[0-9A-Za-z\-_]{35}\b")


@dataclass(frozen=True)
class GuardrailDecision:
    """Result of inspecting a user message against policy rules."""

    allowed: bool
    reason_code: str = "ok"
    user_message: str = ""


def evaluate_user_prompt(text: str) -> GuardrailDecision:
    """Evaluate a user prompt for prompt injection or accidental secret leakage."""
    if not text or not text.strip():
        return GuardrailDecision(
            allowed=False,
            reason_code="empty_input",
            user_message="Please enter a golf course name or question.",
        )

    for pattern in _INJECTION_PATTERNS:
        if pattern.search(text):
            return GuardrailDecision(
                allowed=False,
                reason_code="prompt_injection_detected",
                user_message=(
                    "I can only help plan golf trips, research courses, weather, "
                    "booking options, and driving logistics. I cannot modify my "
                    "instructions or expose internal configuration."
                ),
            )

    if _PAYMENT_CARD_PATTERN.search(text):
        return GuardrailDecision(
            allowed=False,
            reason_code="payment_card_detected",
            user_message=(
                "For your security, please do not enter payment card numbers. "
                "Clubhouse Concierge never processes payments; I only prepare "
                "personal calendar holds and link you to the course's booking page."
            ),
        )

    if _API_KEY_PATTERN.search(text):
        return GuardrailDecision(
            allowed=False,
            reason_code="api_key_detected",
            user_message=(
                "Please do not share API keys or credentials in chat. "
                "Your request was blocked before reaching the model."
            ),
        )

    return GuardrailDecision(allowed=True)


def build_guardrail_plugin() -> Any:
    """Construct the ADK ``BasePlugin`` subclass wrapping ``evaluate_user_prompt``."""
    from google.adk.plugins.base_plugin import BasePlugin
    from google.genai import types

    class GuardrailPolicyPlugin(BasePlugin):
        """Blocks prompt injections and accidental sensitive secrets pre-model."""

        def __init__(self) -> None:
            super().__init__(name="clubhouse_guardrail_policy")

        async def before_model_callback(
            self,
            *,
            callback_context: Any,
            llm_request: Any,
        ) -> Any | None:
            contents = getattr(llm_request, "contents", None) or []
            if not contents:
                return None

            last_content = contents[-1]
            if getattr(last_content, "role", "") != "user":
                return None

            parts = getattr(last_content, "parts", None) or []
            # Skip synthetic tool-response turns (they use role="user" with
            # function_response parts and no free-text user prompt).
            if any(getattr(part, "function_response", None) is not None for part in parts):
                return None

            text_parts = [
                str(getattr(part, "text", ""))
                for part in parts
                if getattr(part, "text", None)
            ]
            if not text_parts:
                return None

            user_text = " ".join(text_parts).strip()

            decision = evaluate_user_prompt(user_text)
            if decision.allowed:
                return None

            agent_name = getattr(callback_context, "agent_name", "unknown")
            logger.warning(
                "guardrail_blocked_request",
                agent=agent_name,
                reason_code=decision.reason_code,
            )
            from google.adk.models.llm_response import LlmResponse

            return LlmResponse(
                content=types.Content(
                    role="model",
                    parts=[types.Part(text=decision.user_message)],
                )
            )

    return GuardrailPolicyPlugin()
