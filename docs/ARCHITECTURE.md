# Architecture — Clubhouse Concierge

Clubhouse Concierge is a multi-agent travel golf planner built with **Google Agent Development Kit (ADK-Python)**, **Vertex AI**, **FastAPI**, and a **React + Vite** editorial dashboard.

## Multi-Agent Topology

```mermaid
flowchart TD
    U[User: Dashboard / Chat] --> API[FastAPI Server]
    API --> COORD["GolfTripCoordinatorAgent (gemini-3.1-pro-preview)"]
    API --> PIPE[CourseResearchPipeline - SequentialAgent]

    COORD --> PIPE
    COORD --> QWL["QuickWebLookupAgent via AgentTool (gemini-3.5-flash + google_search)"]
    COORD --> HITL["create_tee_time_hold_and_ics (require_confirmation=True)"]
    COORD --> PREF["get/save_golfer_preferences_async"]

    subgraph PIPE[CourseResearchPipeline - SequentialAgent]
        subgraph PAR[GatherCourseIntel - ParallelAgent]
            A1["CourseProfileAgent (Flash + Search)"]
            A2["WeatherOutfitAgent (Flash + Nominatim + Open-Meteo)"]
            A3["BookingOptionsAgent (Flash + Search)"]
            A4["CourseNewsAgent (Flash + Search)"]
            A5["DriveLogisticsAgent (Flash + Nominatim + OSRM)"]
        end
        SYN["TripBriefSynthesizerAgent (Pro, output_schema=CourseDossier)"]
        AUD["QualitySelfEvalAgent (Flash, output_schema=QualityAudit)"]
        PAR --> SYN --> AUD
    end
```

### Strategic Model Routing
- **`gemini-3.5-flash` (`MODEL_FAST`)**: Used for the five parallel research sub-agents, quick follow-up web lookups, and post-synthesis quality auditing — minimizing latency and token cost.
- **`gemini-3.1-pro-preview` (`MODEL_PRO`)**: Used for the root `GolfTripCoordinatorAgent` and `TripBriefSynthesizerAgent` — handling nuanced planning, preference integration, HITL gating, and strict multi-source synthesis.

### Why `QuickWebLookupAgent` Uses `AgentTool`
In ADK, built-in grounding tools like `google_search` cannot share the same `LlmAgent` with custom `FunctionTool`s. Wrapping a dedicated search-only `LlmAgent` in `AgentTool` lets the coordinator combine live web search with custom HITL and preference tools cleanly.

## Context, Memory & Compaction
- **ADK Context Compaction**: `App(events_compaction_config=EventsCompactionConfig(...))` periodically summarizes older turns while keeping an overlapping window so long Q&A sessions stay within token budgets.
- **Managed Sessions & Memory Bank**: When `VERTEX_AGENT_ENGINE_ID` is configured in `us-east4`, the runtime uses `VertexAiSessionService` and `VertexAiMemoryBankService`. Otherwise it falls back cleanly to in-memory services for local development.
- **Async Memory Consolidation**: `clubhouse_concierge/memory/async_memory.py` schedules session memory ingestion and golfer-profile persistence via `asyncio.create_task` so HTTP responses are never blocked.
- **Domain Store**: Saved courses, confirmed tee-time holds, and golfer profiles live in **Google Cloud Firestore** (`STORAGE_BACKEND=firestore`), with a thread-safe local JSON fallback (`local_json`) for tests.

## Anti-Fabrication & Public-Data Policy
Runtime tools never fabricate golf course specs, weather numbers, drive times, or tee-time inventory:
- **Weather**: Open-Meteo Forecast API (returns `outside_forecast_window` for dates beyond 15 days).
- **Routing**: OpenStreetMap Nominatim + OSRM public driving API (adds default traffic buffer + Google Maps / OSM links).
- **Course Profile, News, Booking Fees**: Live Google Search grounding. Because live tee-time aggregators do not expose open public APIs, `BookingOptionsAgent` reports published green fees, booking platforms, and direct URLs — always setting `live_inventory_verified=false` unless an exact public tee sheet is indexed.

## Human-in-the-Loop (HITL)
- `create_tee_time_hold_and_ics` is wrapped with `FunctionTool(..., require_confirmation=True)`.
- When invoked via chat, ADK pauses and emits `adk_request_confirmation`. The React `ChatDrawer` renders an inline Approve/Cancel card showing the exact tool arguments; `/api/confirm-tool` resumes the runner with `{confirmed: true | false}`.
- When invoked from the Booking card, `HitlConfirmModal` requires explicit user review and confirmation before persisting the hold and generating an RFC 5545 `.ics` file. No payment is ever processed.

## Guardrails & Observability
- **`GuardrailPolicyPlugin`**: Pre-model `BasePlugin` blocking prompt injections, accidental payment card numbers, and raw API keys before they leave the server.
- **`ObservabilityPlugin`**: Captures structured **intent** (`before_tool_callback`) and **outcome** (`after_tool_callback` / `on_tool_error_callback`), emits OpenTelemetry spans (exported to **Cloud Trace** in GCP), and feeds a bounded trace buffer displayed in the UI's collapsible **Agent Trace** drawer.
- **`PiiRedactor`**: Uses **Google Cloud DLP** (`ENABLE_CLOUD_DLP=true`) with an automatic deterministic regex fallback. Every `structlog` JSON log entry, async profile note, and saved hotel `origin_label` passes through it before storage.
