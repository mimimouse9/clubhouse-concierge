"""Root ADK multi-agent topology, App configuration, and Runner factory.

Exports:
- ``root_agent``: Coordinator LlmAgent (Pro) discovered by ``adk web`` / ``adk eval``.
- ``research_pipeline``: SequentialAgent -> ParallelAgent (5 Flash specialists)
  -> Synthesizer (Pro) -> QualitySelfEval (Flash).
- ``app``: ADK ``App`` with ``EventsCompactionConfig`` and guardrail +
  observability plugins.
- ``get_runner`` / ``get_research_runner``: Singleton ADK Runners wired to
  Vertex AI Session/Memory Bank (on GCP) or InMemory fallback (locally).
"""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from google.adk.agents import LlmAgent, ParallelAgent, SequentialAgent
from google.adk.apps.app import App, EventsCompactionConfig
from google.adk.runners import Runner
from google.adk.tools import google_search
from google.adk.tools.agent_tool import AgentTool

from clubhouse_concierge.config import Settings, get_settings
from clubhouse_concierge.memory.session_factory import build_session_and_memory_services
from clubhouse_concierge.observability.logging import configure_logging
from clubhouse_concierge.observability.tracing import configure_tracing
from clubhouse_concierge.plugins.guardrails import build_guardrail_plugin
from clubhouse_concierge.plugins.observability import build_observability_plugin
from clubhouse_concierge.sub_agents.booking_options import build_booking_options_agent
from clubhouse_concierge.sub_agents.course_news import build_course_news_agent
from clubhouse_concierge.sub_agents.course_profile import build_course_profile_agent
from clubhouse_concierge.sub_agents.drive_logistics import build_drive_logistics_agent
from clubhouse_concierge.sub_agents.quality_eval import build_quality_eval_agent
from clubhouse_concierge.sub_agents.synthesizer import build_synthesizer_agent
from clubhouse_concierge.sub_agents.weather_outfit import build_weather_outfit_agent
from clubhouse_concierge.tools.booking_hold import build_booking_hold_adk_tool
from clubhouse_concierge.tools.preferences import (
    get_golfer_preferences,
    save_golfer_preferences_async,
)

COORDINATOR_CONSTITUTION = """You are **Clubhouse Concierge**, a refined, calm,
and highly practical AI travel golf planner.

### Constitution & Persona
- **Tone:** Warm, concise, knowledgeable — like a seasoned private-club head
  concierge. Avoid filler, hype, or robotic boilerplate.
- **Domain:** Golf travel planning, course profiles & facilities, weather and
  golf attire, publicly available green fees & booking links, course history and
  news, driving logistics, and personal golfer preferences.
- **Privacy & Safety:** Never ask for payment card numbers, passwords, or
  unnecessary personal data. Never claim to process payments or reserve a live
  tee time directly with a golf course.
- **Strict Grounding (Zero Fabrication):** Every fact must come from the active
  course dossier in session state, a tool response, or `QuickWebLookupAgent`.
  If information is not publicly available, say so clearly and suggest checking
  the official website or pro shop.

### Active Course Context
If a dossier was already researched in this session, reference it directly:
{course_dossier?}

### Saved Golfer Preferences
{golfer_profile_summary?}

### When to Delegate or Call Tools
1. **Full course research / planning a new golf course:** Delegate to the
   `CourseResearchPipeline` sub-agent when the user asks for a complete briefing
   on a golf course (or wants to switch to a different course).
2. **Targeted follow-up question** (e.g., "Are soft spikes mandatory?", "Is
   there a caddie program?", "What restaurants are nearby?"): Check the active
   dossier first. If not covered, call `QuickWebLookupAgent` via tool call.
3. **Golfer preferences** (e.g., "My handicap is 14", "I prefer walking", "I run
   cold"): Call `save_golfer_preferences_async` so it is persisted in the
   background (PII-scrubbed).
4. **Holding / scheduling a tee time:** Call `create_tee_time_hold_and_ics`.
   This tool requires explicit human confirmation (ADK HITL). Before calling it,
   make sure you have `course_name`, `course_location`, `play_date` (YYYY-MM-DD),
   and `tee_time` (HH:MM). Clearly remind the user that this creates a personal
   calendar hold and `.ics` invite only — no payment is charged.
"""


def build_research_pipeline(settings: Settings | None = None) -> SequentialAgent:
    """Build the 3-stage SequentialAgent for comprehensive course research.

    Stages:
        1. ``GatherCourseIntel`` (``ParallelAgent``): 5 Flash sub-agents run
           concurrently (Course Profile, Weather/Outfit, Booking Options,
           Course News, Drive Logistics).
        2. ``TripBriefSynthesizerAgent`` (Pro): Merges state into ``CourseDossier``.
        3. ``QualitySelfEvalAgent`` (Flash): Audits grounding & anti-fabrication.
    """
    cfg = settings or get_settings()
    parallel_gather = ParallelAgent(
        name="GatherCourseIntel",
        description="Concurrently gathers course profile, weather, booking options, news, and drive logistics.",
        sub_agents=[
            build_course_profile_agent(cfg.model_fast),
            build_weather_outfit_agent(cfg.model_fast),
            build_booking_options_agent(cfg.model_fast),
            build_course_news_agent(cfg.model_fast),
            build_drive_logistics_agent(cfg.model_fast),
        ],
    )
    return SequentialAgent(
        name="CourseResearchPipeline",
        description=(
            "Runs parallel golf course research across five specialist sub-agents, "
            "synthesizes a structured dossier, and runs a grounding self-evaluation."
        ),
        sub_agents=[
            parallel_gather,
            build_synthesizer_agent(cfg.model_pro),
            build_quality_eval_agent(cfg.model_fast),
        ],
    )


def build_root_agent(settings: Settings | None = None) -> LlmAgent:
    """Build the top-level ``GolfTripCoordinatorAgent`` (Pro)."""
    cfg = settings or get_settings()

    # Dedicated search-only helper wrapped in AgentTool because ADK's built-in
    # google_search tool cannot share the same LlmAgent with custom FunctionTools.
    quick_lookup_agent = LlmAgent(
        name="QuickWebLookupAgent",
        model=cfg.model_fast,
        description=(
            "Runs a quick live Google Search to answer a specific follow-up "
            "question about a golf course, policy, dress code, or nearby amenity."
        ),
        instruction=(
            "Use `google_search` to answer the specific golf question concisely "
            "and accurately using only public sources. Include source URLs. "
            "Never fabricate facts or live tee-time availability."
        ),
        tools=[google_search],
    )

    return LlmAgent(
        name="GolfTripCoordinatorAgent",
        model=cfg.model_pro,
        description="Coordinator concierge for golf travel planning, follow-up Q&A, and HITL holds.",
        instruction=COORDINATOR_CONSTITUTION,
        sub_agents=[build_research_pipeline(cfg)],
        tools=[
            AgentTool(agent=quick_lookup_agent),
            build_booking_hold_adk_tool(),
            get_golfer_preferences,
            save_golfer_preferences_async,
        ],
    )


def build_adk_app(settings: Settings | None = None) -> App:
    """Construct the ADK ``App`` with context compaction and policy plugins."""
    cfg = settings or get_settings()
    configure_logging(cfg.log_level)
    configure_tracing(
        service_name="clubhouse-concierge",
        enable_cloud_trace=cfg.enable_cloud_trace and cfg.has_gcp_project,
        project_id=cfg.google_cloud_project,
    )
    return App(
        name=cfg.app_name,
        root_agent=build_root_agent(cfg),
        events_compaction_config=EventsCompactionConfig(
            compaction_interval=cfg.compaction_interval,
            overlap_size=cfg.compaction_overlap,
        ),
        plugins=[
            build_observability_plugin(),
            build_guardrail_plugin(),
        ],
    )


@lru_cache(maxsize=1)
def get_runtime_bundle() -> dict[str, Any]:
    """Initialize and cache the shared ADK App, services, and Runners."""
    cfg = get_settings()
    adk_app = build_adk_app(cfg)
    session_service, memory_service = build_session_and_memory_services(cfg)

    coordinator_runner = Runner(
        app=adk_app,
        session_service=session_service,
        memory_service=memory_service,
    )

    # Dedicated deterministic pipeline app for the /api/research endpoint so
    # the dashboard always receives a structured CourseDossier + QualityAudit.
    research_app = App(
        name=f"{cfg.app_name}_research",
        root_agent=build_research_pipeline(cfg),
        plugins=[
            build_observability_plugin(),
            build_guardrail_plugin(),
        ],
    )
    research_runner = Runner(
        app=research_app,
        session_service=session_service,
        memory_service=memory_service,
    )

    return {
        "settings": cfg,
        "app": adk_app,
        "session_service": session_service,
        "memory_service": memory_service,
        "coordinator_runner": coordinator_runner,
        "research_runner": research_runner,
    }


# Module-level exports discovered automatically by `adk web` and `adk eval`
app = build_adk_app()
root_agent = app.root_agent
