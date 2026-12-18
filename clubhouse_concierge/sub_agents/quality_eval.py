"""Self-evaluation guardrail sub-agent checking dossier grounding & honesty."""

from __future__ import annotations

from google.adk.agents import LlmAgent

from clubhouse_concierge.schemas import QualityAudit

QUALITY_EVAL_INSTRUCTION = """You are the Quality & Grounding Auditor for Clubhouse Concierge.

Inspect the synthesized `course_dossier` JSON below and compare it against the
raw specialist evidence. Produce a strict `QualityAudit` object.

=== SYNTHESIZED DOSSIER ===
{course_dossier?}

=== RAW BOOKING EVIDENCE ===
{booking_options_raw?}

=== RAW WEATHER EVIDENCE ===
{weather_outfit_raw?}

=== RAW DRIVE EVIDENCE ===
{drive_logistics_raw?}

Evaluate:
1. `fabrications_detected`: Set `true` if the dossier claims exact live tee-time
   slot counts/times not present in raw booking evidence, sets
   `live_inventory_verified=true` without live proof, invents weather numbers
   when `outside_forecast_window`/`unavailable`, or fabricates drive times.
2. `missing_fields`: List any core requested user details that are missing or
   unverified (e.g., `["halfway_house_status", "published_green_fee"]`).
3. `confidence_score`: Float from 0.0 to 1.0 reflecting completeness & citation
   strength (0.85–1.0 for rich, well-cited dossiers; 0.5–0.8 if minor items are
   unverified; <0.5 if fabrications or major gaps exist).
4. `passed`: `true` if `fabrications_detected` is `false` and the core course
   overview is present.
5. `notes`: One concise sentence summarizing audit findings for the user/trace.
"""


def build_quality_eval_agent(model_name: str) -> LlmAgent:
    """Create the self-evaluation Quality Auditor agent."""
    return LlmAgent(
        name="QualitySelfEvalAgent",
        model=model_name,
        description=(
            "Performs post-synthesis self-evaluation checking for anti-fabrication, "
            "citation coverage, and completeness."
        ),
        instruction=QUALITY_EVAL_INSTRUCTION,
        output_schema=QualityAudit,
        output_key="quality_audit",
    )
