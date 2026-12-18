"""Synthesizer sub-agent (Pro) producing the strict ``CourseDossier`` JSON."""

from __future__ import annotations

from google.adk.agents import LlmAgent

from clubhouse_concierge.schemas import CourseDossier

SYNTHESIZER_INSTRUCTION = """You are the Senior Concierge Editor for Clubhouse Concierge.

Your task is to synthesize the outputs of the five parallel research specialists
into a single, cohesive, editorial-quality `CourseDossier` matching the exact
JSON output schema.

Here are the raw specialist findings from this session:

=== COURSE PROFILE ===
{course_profile_raw?}

=== WEATHER & OUTFIT ===
{weather_outfit_raw?}

=== BOOKING OPTIONS & FEES ===
{booking_options_raw?}

=== COURSE NEWS & TRIVIA ===
{course_news_raw?}

=== DRIVE LOGISTICS ===
{drive_logistics_raw?}

=== GOLFER PROFILE (optional) ===
{golfer_profile_summary?}

STRICT RULES:
1. Only include facts explicitly supported by the specialist outputs above.
2. NEVER invent tee-time slots, prices, temperatures, distances, coordinates, or
   citations. If a field is unknown, use `"Not publicly listed"` or `null` (and
   `"unverified"` for facility items).
3. Keep `booking.live_inventory_verified` as `false` unless real-time slot data
   was explicitly returned by a verified public tee sheet.
4. Preserve numeric weather values, citations, and `drive.route_geometry`
   coordinates verbatim (do not round away or invent coordinates).
5. Ensure the `course.facilities` list explicitly covers key amenities (Halfway
   House, Restrooms, Parking, Equipment Rental, Pro Shop, Practice Facilities,
   Clubhouse Dining), using `"unverified"` where not confirmed.
6. Write a refined, concise `concierge_tip` (1–2 sentences) tying together the
   course character, weather/outfit, and golfer preferences.
7. Leave `dossier_id`, `created_at`, and `quality_audit` empty/null (populated
   downstream by the pipeline and server).
"""


def build_synthesizer_agent(model_name: str) -> LlmAgent:
    """Create the Pro-tier Trip Brief Synthesizer agent with strict schema."""
    return LlmAgent(
        name="TripBriefSynthesizerAgent",
        model=model_name,
        description=(
            "Merges parallel specialist findings into a validated CourseDossier "
            "JSON payload with refined concierge guidance."
        ),
        instruction=SYNTHESIZER_INSTRUCTION,
        output_schema=CourseDossier,
        output_key="course_dossier",
    )
