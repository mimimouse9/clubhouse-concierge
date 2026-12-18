"""FastAPI application serving Clubhouse Concierge APIs and the React SPA."""

from __future__ import annotations

import asyncio
import contextlib
import json
import re
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles

from clubhouse_concierge.config import get_settings
from clubhouse_concierge.memory.async_memory import (
    schedule_profile_persistence,
    schedule_session_memory_consolidation,
)
from clubhouse_concierge.memory.store import get_store
from clubhouse_concierge.observability.logging import configure_logging, get_logger
from clubhouse_concierge.observability.pii import get_redactor
from clubhouse_concierge.observability.tracing import configure_tracing, get_tracer
from clubhouse_concierge.plugins.guardrails import evaluate_user_prompt
from clubhouse_concierge.plugins.observability import trace_buffer
from clubhouse_concierge.schemas import (
    BookingHoldRecord,
    BookingHoldRequest,
    ChatRequest,
    ChatResponse,
    ConfirmToolRequest,
    CourseDossier,
    GolferProfile,
    PendingConfirmation,
    QualityAudit,
    ResearchRequest,
    TraceEvent,
    TripPdfExportRequest,
    WeatherOutfitBrief,
)
from clubhouse_concierge.tools.booking_hold import (
    create_tee_time_hold_and_ics,
    render_booking_hold_ics,
)
from clubhouse_concierge.tools.geocoding import geocode_place_with_nominatim
from clubhouse_concierge.tools.pdf_export import (
    format_eu_date,
    render_dossier_pdf,
    render_trip_pdf,
)
from clubhouse_concierge.tools.weather import fetch_open_meteo_course_forecast

settings = get_settings()
configure_logging(settings.log_level)
configure_tracing(
    service_name="clubhouse-concierge",
    enable_cloud_trace=settings.enable_cloud_trace and settings.has_gcp_project,
    project_id=settings.google_cloud_project,
)
logger = get_logger(__name__)
tracer = get_tracer("clubhouse-concierge.server")

app = FastAPI(
    title="Clubhouse Concierge API",
    version="1.0.0",
    description="Multi-agent travel golf planner backed by Google ADK and public data sources.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list or ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

FRONTEND_DIST = Path(__file__).resolve().parent.parent / "frontend" / "dist"


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _format_profile_summary(profile: GolferProfile) -> str:
    parts = [
        f"Alias: {profile.display_alias}",
        f"Mobility: {profile.mobility_preference}",
        f"Club rental needed: {'yes' if profile.needs_club_rental else 'no'}",
        f"Preferred warmup: {profile.preferred_warmup_minutes} min",
        f"Outfit sensitivity: {profile.outfit_sensitivity}",
        f"Currency: {profile.preferred_currency}",
    ]
    if profile.handicap_index is not None:
        parts.append(f"Handicap index: {profile.handicap_index}")
    if profile.notes:
        parts.append(f"Notes: {get_redactor().redact_text(profile.notes)}")
    return "; ".join(parts)


def _extract_json_object(raw: Any) -> dict[str, Any] | None:
    """Parse a dict or JSON string (optionally fenced in markdown) cleanly."""
    if isinstance(raw, dict):
        return raw
    if not isinstance(raw, str):
        return None
    text = raw.strip()
    fence = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence:
        text = fence.group(1)
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _extract_route_geometry_fallback(drive_raw: Any) -> list[list[float]]:
    """Recover exact OSRM polyline coordinates if the synthesizer truncated them."""
    parsed = _extract_json_object(drive_raw)
    if parsed and isinstance(parsed.get("route_geometry"), list):
        return parsed["route_geometry"]
    if isinstance(drive_raw, str):
        match = re.search(r'"route_geometry"\s*:\s*(\[\[.*?\]\])', drive_raw, re.DOTALL)
        if match:
            try:
                coords = json.loads(match.group(1))
                if isinstance(coords, list):
                    return coords
            except json.JSONDecodeError:
                pass
    return []


def _extract_confirmation_from_event(event: Any) -> PendingConfirmation | None:
    """Detect native ADK ``adk_request_confirmation`` tool pauses on an event."""
    get_calls = getattr(event, "get_function_calls", None)
    calls = get_calls() if callable(get_calls) else []
    for call in calls:
        if getattr(call, "name", "") == "adk_request_confirmation":
            args = dict(getattr(call, "args", {}) or {})
            original = args.get("originalFunctionCall") or args.get("original_function_call") or {}
            tool_name = str(original.get("name", "create_tee_time_hold_and_ics"))
            tool_args = dict(original.get("args", {}) or {})
            return PendingConfirmation(
                confirmation_id=str(getattr(call, "id", uuid.uuid4().hex)),
                tool_name=tool_name,
                arguments=tool_args,
                prompt=(
                    "Please confirm that you want to create this personal tee-time "
                    "calendar hold and downloadable .ics invite. No payment is charged "
                    "and no live slot is reserved with the golf course."
                ),
            )
    return None


def _extract_event_text(event: Any) -> str:
    content = getattr(event, "content", None)
    parts = getattr(content, "parts", None) or []
    chunks = [str(getattr(part, "text", "")) for part in parts if getattr(part, "text", None)]
    return "\n".join(chunks).strip()


# ---------------------------------------------------------------------------
# Health & Observability Endpoints
# ---------------------------------------------------------------------------


@app.get("/api/health")
async def health() -> dict[str, Any]:
    """Readiness & configuration summary (contains no secrets)."""
    return {
        "status": "ok",
        "service": "clubhouse-concierge",
        "region": settings.google_cloud_location,
        "use_vertexai": settings.google_genai_use_vertexai,
        "storage_backend": settings.storage_backend,
        "memory_backend": (
            "vertex_ai_agent_engine"
            if (settings.has_gcp_project and settings.vertex_agent_engine_id)
            else "in_memory"
        ),
        "cloud_dlp_enabled": settings.enable_cloud_dlp,
        "cloud_trace_enabled": settings.enable_cloud_trace,
        "models": {"fast": settings.model_fast, "pro": settings.model_pro},
    }


@app.get("/api/traces/{trace_id}", response_model=list[TraceEvent])
async def get_trace_events(trace_id: str) -> list[TraceEvent]:
    """Return buffered observability events for the UI's Agent Trace drawer."""
    return trace_buffer.get(trace_id)


# ---------------------------------------------------------------------------
# Course Research Endpoint (Parallel -> Synthesize -> Self-Eval Pipeline)
# ---------------------------------------------------------------------------


@app.post("/api/research")
async def research_course(request: ResearchRequest) -> dict[str, Any]:
    """Run the 5-agent parallel research pipeline and return a CourseDossier."""
    decision = evaluate_user_prompt(
        f"{request.course_name} {request.hotel_location}".strip()
    )
    if not decision.allowed:
        raise HTTPException(status_code=400, detail=decision.user_message)

    from google.genai import types

    from clubhouse_concierge.agent import get_runtime_bundle

    bundle = get_runtime_bundle()
    session_service = bundle["session_service"]
    memory_service = bundle["memory_service"]
    research_runner = bundle["research_runner"]
    coordinator_runner = bundle["coordinator_runner"]

    store = get_store()
    profile = store.get_profile(request.user_id)
    warmup = (
        request.warmup_minutes
        if request.warmup_minutes is not None
        else profile.preferred_warmup_minutes
    )
    profile_summary = _format_profile_summary(profile)
    trace_id = uuid.uuid4().hex

    initial_state = {
        "trace_id": trace_id,
        "golfer_profile_summary": profile_summary,
        "course_profile_raw": "",
        "weather_outfit_raw": "",
        "booking_options_raw": "",
        "course_news_raw": "",
        "drive_logistics_raw": "",
        "course_dossier": "",
        "quality_audit": "",
    }

    prompt_lines = [
        f"Research the golf course: {request.course_name}",
        f"Target play date: {request.play_date}",
        f"Preferred warmup minutes before tee-off: {warmup}",
        f"Golfer outfit sensitivity: {profile.outfit_sensitivity}",
        f"Golfer mobility preference: {profile.mobility_preference}",
        f"Needs club rental: {'yes' if profile.needs_club_rental else 'no'}",
        f"Preferred currency: {profile.preferred_currency}",
    ]
    if request.hotel_location.strip():
        prompt_lines.append(f"Hotel / starting location: {request.hotel_location.strip()}")
    else:
        prompt_lines.append("Hotel / starting location: NOT PROVIDED")
    if request.preferred_tee_time:
        prompt_lines.append(f"Preferred tee time: {request.preferred_tee_time}")
    user_prompt = "\n".join(prompt_lines)

    logger.info(
        "research_request_started",
        trace_id=trace_id,
        course_name=request.course_name,
        play_date=request.play_date,
        has_hotel=bool(request.hotel_location.strip()),
    )

    with tracer.start_as_current_span("api.research_course") as span:
        span.set_attribute("clubhouse.trace_id", trace_id)
        span.set_attribute("clubhouse.course_name", request.course_name)

        research_session = await session_service.create_session(
            app_name=research_runner.app_name,
            user_id=request.user_id,
            state=initial_state,
        )

        message = types.Content(role="user", parts=[types.Part(text=user_prompt)])
        last_text = ""
        try:
            async for event in research_runner.run_async(
                user_id=request.user_id,
                session_id=research_session.id,
                new_message=message,
            ):
                text = _extract_event_text(event)
                if text:
                    last_text = text
        except Exception as exc:
            logger.error("research_pipeline_failed", trace_id=trace_id, error=str(exc))
            raise HTTPException(
                status_code=502,
                detail=(
                    "The research pipeline encountered an upstream model or API error. "
                    f"Trace ID: {trace_id}"
                ),
            ) from exc

        updated_session = await session_service.get_session(
            app_name=research_runner.app_name,
            user_id=request.user_id,
            session_id=research_session.id,
        )
        state = dict(getattr(updated_session, "state", {}) or {})

    dossier_data = _extract_json_object(state.get("course_dossier")) or _extract_json_object(
        last_text
    )
    if not dossier_data:
        logger.error("dossier_parse_failed", trace_id=trace_id)
        raise HTTPException(
            status_code=502,
            detail=f"Could not parse structured dossier output. Trace ID: {trace_id}",
        )

    # Restore exact OSRM polyline if synthesizer omitted or truncated it
    drive_section = dossier_data.get("drive")
    if isinstance(drive_section, dict) and not drive_section.get("route_geometry"):
        recovered_geom = _extract_route_geometry_fallback(state.get("drive_logistics_raw"))
        if recovered_geom:
            drive_section["route_geometry"] = recovered_geom

    # Attach self-evaluation audit if available
    audit_data = _extract_json_object(state.get("quality_audit"))
    if audit_data:
        with contextlib.suppress(Exception):
            dossier_data["quality_audit"] = QualityAudit.model_validate(audit_data).model_dump()

    dossier_data["dossier_id"] = f"course-{uuid.uuid4().hex[:10]}"
    dossier_data["created_at"] = datetime.now(UTC).isoformat()
    all_dates = sorted({request.play_date, *request.play_dates})[:7]
    dossier_data["target_date"] = all_dates[0]
    dossier_data["target_dates"] = all_dates

    # Ensure course.coordinates is populated for the interactive satellite Course Map
    course_section = dossier_data.get("course")
    if isinstance(course_section, dict) and not course_section.get("coordinates"):
        dest_coords = (
            drive_section.get("destination_coords") if isinstance(drive_section, dict) else None
        )
        if dest_coords:
            course_section["coordinates"] = dest_coords
        else:
            geo_query = f"{course_section.get('course_name', request.course_name)} {course_section.get('location', '')}".strip()
            geo = await geocode_place_with_nominatim(geo_query)
            if geo.get("status") == "ok":
                course_section["coordinates"] = {
                    "latitude": geo["latitude"],
                    "longitude": geo["longitude"],
                }

    # Fetch live Open-Meteo forecasts for every requested date concurrently (zero extra LLM cost)
    coords = course_section.get("coordinates") if isinstance(course_section, dict) else None
    if len(all_dates) > 1 and isinstance(coords, dict):
        primary_weather = dossier_data.get("weather")
        primary_date = (
            primary_weather.get("target_date") if isinstance(primary_weather, dict) else ""
        )

        async def _load_date_weather(d_str: str) -> dict[str, Any] | None:
            if (
                d_str == primary_date
                and isinstance(primary_weather, dict)
                and primary_weather.get("data_mode") != "unavailable"
            ):
                return primary_weather
            res = await fetch_open_meteo_course_forecast(
                latitude=float(coords["latitude"]),
                longitude=float(coords["longitude"]),
                play_date=d_str,
                outfit_sensitivity=profile.outfit_sensitivity,
            )
            return res if res.get("status") != "error" else None

        results = await asyncio.gather(*(_load_date_weather(d_str) for d_str in all_dates))
        valid_weather: list[dict[str, Any]] = []
        for item in results:
            if item is not None:
                with contextlib.suppress(Exception):
                    valid_weather.append(WeatherOutfitBrief.model_validate(item).model_dump())
        if valid_weather:
            dossier_data["weather_by_date"] = valid_weather
            dossier_data["weather"] = valid_weather[0]
    elif isinstance(dossier_data.get("weather"), dict):
        primary_w = dossier_data["weather"]
        # Backfill when synthesizer dropped sunrise/sunset or Open-Meteo had a transient blip
        needs_refresh = primary_w.get("data_mode") == "unavailable" or (
            primary_w.get("data_mode") == "forecast"
            and (not primary_w.get("sunrise") or not primary_w.get("sunset"))
        )
        if needs_refresh and isinstance(coords, dict):
            fresh = await fetch_open_meteo_course_forecast(
                latitude=float(coords["latitude"]),
                longitude=float(coords["longitude"]),
                play_date=all_dates[0],
                outfit_sensitivity=profile.outfit_sensitivity,
            )
            if fresh.get("data_mode") == "forecast":
                if primary_w.get("data_mode") == "unavailable":
                    primary_w = fresh
                    dossier_data["weather"] = fresh
                else:
                    primary_w["sunrise"] = fresh.get("sunrise", "")
                    primary_w["sunset"] = fresh.get("sunset", "")
                    if primary_w.get("uv_index_max") is None:
                        primary_w["uv_index_max"] = fresh.get("uv_index_max")
        dossier_data["weather_by_date"] = [primary_w]

    # If the synthesizer returned a hotel address inside origin_label, keep it in
    # the live response for the user's own session, while never logging it.
    try:
        dossier = CourseDossier.model_validate(dossier_data)
    except Exception as exc:
        logger.error("dossier_validation_failed", trace_id=trace_id, error=str(exc))
        raise HTTPException(
            status_code=502,
            detail=f"Dossier schema validation failed. Trace ID: {trace_id}",
        ) from exc

    # Create (or seed) a coordinator chat session holding a lightweight dossier copy
    chat_dossier_dict = dossier.model_dump()
    chat_dossier_dict["drive"]["route_geometry"] = []  # keep chat context compact
    chat_dossier_dict["drive"]["origin_label"] = get_redactor().redact_text(
        chat_dossier_dict["drive"].get("origin_label", "")
    )

    chat_session = await session_service.create_session(
        app_name=coordinator_runner.app_name,
        user_id=request.user_id,
        state={
            "trace_id": trace_id,
            "course_dossier": json.dumps(chat_dossier_dict),
            "golfer_profile_summary": profile_summary,
        },
    )

    # Non-blocking async memory consolidation
    schedule_session_memory_consolidation(memory_service, updated_session)

    logger.info(
        "research_request_completed",
        trace_id=trace_id,
        dossier_id=dossier.dossier_id,
        audit_passed=dossier.quality_audit.passed if dossier.quality_audit else None,
    )

    return {
        "session_id": chat_session.id,
        "trace_id": trace_id,
        "dossier": dossier.model_dump(),
        "traces": [ev.model_dump() for ev in trace_buffer.get(trace_id)],
    }


# ---------------------------------------------------------------------------
# Conversational Concierge & HITL Confirmation Endpoints
# ---------------------------------------------------------------------------


@app.post("/api/chat", response_model=ChatResponse)
async def chat_with_concierge(request: ChatRequest) -> ChatResponse:
    """Send a follow-up question to the GolfTripCoordinatorAgent."""
    trace_id = uuid.uuid4().hex
    decision = evaluate_user_prompt(request.message)
    if not decision.allowed:
        return ChatResponse(
            session_id=request.session_id,
            trace_id=trace_id,
            reply=decision.user_message,
            traces=[
                TraceEvent(
                    timestamp=datetime.now(UTC).isoformat(),
                    trace_id=trace_id,
                    phase="guardrail",
                    actor="GuardrailPolicyPlugin",
                    summary=f"Blocked request: {decision.reason_code}",
                    status="blocked",
                )
            ],
        )

    from google.genai import types

    from clubhouse_concierge.agent import get_runtime_bundle

    bundle = get_runtime_bundle()
    session_service = bundle["session_service"]
    memory_service = bundle["memory_service"]
    coordinator_runner = bundle["coordinator_runner"]

    session = None
    if request.session_id:
        try:
            session = await session_service.get_session(
                app_name=coordinator_runner.app_name,
                user_id=request.user_id,
                session_id=request.session_id,
            )
        except Exception:
            session = None

    if session is None:
        profile = get_store().get_profile(request.user_id)
        session = await session_service.create_session(
            app_name=coordinator_runner.app_name,
            user_id=request.user_id,
            state={
                "trace_id": trace_id,
                "course_dossier": request.course_context or "",
                "golfer_profile_summary": _format_profile_summary(profile),
            },
        )
    else:
        if hasattr(session, "state") and isinstance(session.state, dict):
            session.state["trace_id"] = trace_id

    prompt_text = request.message
    if request.course_context and not (
        getattr(session, "state", {}) or {}
    ).get("course_dossier"):
        prompt_text = f"Active course: {request.course_context}\n\nQuestion: {request.message}"

    reply_text = ""
    pending_confirmation: PendingConfirmation | None = None

    with tracer.start_as_current_span("api.chat"):
        message = types.Content(role="user", parts=[types.Part(text=prompt_text)])
        async for event in coordinator_runner.run_async(
            user_id=request.user_id,
            session_id=session.id,
            new_message=message,
        ):
            conf = _extract_confirmation_from_event(event)
            if conf is not None:
                pending_confirmation = conf
            text = _extract_event_text(event)
            if text:
                reply_text = text

        updated = await session_service.get_session(
            app_name=coordinator_runner.app_name,
            user_id=request.user_id,
            session_id=session.id,
        )
        schedule_session_memory_consolidation(memory_service, updated)

    if pending_confirmation and not reply_text:
        reply_text = pending_confirmation.prompt

    return ChatResponse(
        session_id=session.id,
        trace_id=trace_id,
        reply=reply_text or "I didn't receive a response. Please try asking again.",
        pending_confirmation=pending_confirmation,
        traces=trace_buffer.get(trace_id),
    )


@app.post("/api/confirm-tool", response_model=ChatResponse)
async def confirm_hitl_tool(request: ConfirmToolRequest) -> ChatResponse:
    """Resume a paused ADK ``adk_request_confirmation`` tool execution."""
    from google.genai import types

    from clubhouse_concierge.agent import get_runtime_bundle

    trace_id = uuid.uuid4().hex
    bundle = get_runtime_bundle()
    coordinator_runner = bundle["coordinator_runner"]

    fn_response = types.Part(
        function_response=types.FunctionResponse(
            id=request.confirmation_id,
            name="adk_request_confirmation",
            response={"confirmed": request.approved},
        )
    )
    message = types.Content(role="user", parts=[fn_response])

    reply_text = ""
    with tracer.start_as_current_span("api.confirm_tool"):
        async for event in coordinator_runner.run_async(
            user_id=request.user_id,
            session_id=request.session_id,
            new_message=message,
        ):
            text = _extract_event_text(event)
            if text:
                reply_text = text

    logger.info(
        "hitl_tool_confirmation_processed",
        trace_id=trace_id,
        approved=request.approved,
    )
    return ChatResponse(
        session_id=request.session_id,
        trace_id=trace_id,
        reply=reply_text
        or (
            "Confirmed and completed."
            if request.approved
            else "Cancelled — no calendar hold was created."
        ),
        traces=trace_buffer.get(trace_id),
    )


@app.post("/api/export/pdf")
async def export_dossier_pdf(dossier: CourseDossier) -> Response:
    """Export a CourseDossier as a downloadable A4 PDF with all clickable links."""
    data = dossier.model_dump()
    # Scrub street-level hotel address before rendering/exporting if present
    data["drive"]["origin_label"] = get_redactor().redact_text(
        data["drive"].get("origin_label", "")
    )
    clean = CourseDossier.model_validate(data)
    pdf_bytes = render_dossier_pdf(clean)
    safe_slug = (
        re.sub(r"[^a-z0-9]+", "-", clean.course.course_name.lower()).strip("-") or "dossier"
    )
    eu_date_slug = format_eu_date(clean.target_date).replace(".", "-")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="clubhouse-{safe_slug}-{eu_date_slug}.pdf"'
        },
    )


@app.post("/api/export/trip-pdf")
async def export_trip_pdf(request: TripPdfExportRequest) -> Response:
    """Export multiple saved CourseDossiers into one combined A4 PDF with all links."""
    clean_dossiers: list[CourseDossier] = []
    redactor = get_redactor()
    for dossier in request.dossiers:
        data = dossier.model_dump()
        data["drive"]["origin_label"] = redactor.redact_text(
            data["drive"].get("origin_label", "")
        )
        clean_dossiers.append(CourseDossier.model_validate(data))

    pdf_bytes = render_trip_pdf(clean_dossiers, trip_title=request.trip_title)
    safe_slug = re.sub(r"[^a-z0-9]+", "-", request.trip_title.lower()).strip("-") or "golf-trip"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="clubhouse-{safe_slug}.pdf"'
        },
    )


# ---------------------------------------------------------------------------
# Booking Holds & .ics Calendar Export
# ---------------------------------------------------------------------------


@app.post("/api/holds", response_model=BookingHoldRecord)
async def create_hold_direct(request: BookingHoldRequest) -> BookingHoldRecord:
    """Create a booking hold after explicit user confirmation in the UI modal."""
    result = create_tee_time_hold_and_ics(**request.model_dump())
    if result.get("status") == "error":
        raise HTTPException(status_code=400, detail=result.get("message", "Invalid hold request"))
    return BookingHoldRecord.model_validate(result)


@app.get("/api/holds", response_model=list[BookingHoldRecord])
async def list_holds() -> list[BookingHoldRecord]:
    """List confirmed personal tee-time calendar holds."""
    return get_store().list_holds()


@app.get("/api/holds/{hold_id}/ics")
async def download_hold_ics(hold_id: str) -> PlainTextResponse:
    """Download an RFC 5545 ``.ics`` calendar file for a booking hold."""
    record = get_store().get_hold(hold_id)
    if record is None:
        raise HTTPException(status_code=404, detail="Booking hold not found.")
    ics_body = render_booking_hold_ics(record)
    safe_slug = re.sub(r"[^a-z0-9]+", "-", record.request.course_name.lower()).strip("-") or "round"
    return PlainTextResponse(
        content=ics_body,
        media_type="text/calendar; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="golf-{safe_slug}-{record.request.play_date}.ics"'
        },
    )


# ---------------------------------------------------------------------------
# Saved Courses & Multi-Course Comparison
# ---------------------------------------------------------------------------


@app.get("/api/courses", response_model=list[CourseDossier])
async def list_saved_courses(
    user_id: str = Query(default="default-golfer"),
) -> list[CourseDossier]:
    """Return all saved course dossiers for the user."""
    return get_store().list_courses(user_id)


@app.post("/api/courses", response_model=CourseDossier)
async def save_course(
    dossier: CourseDossier,
    user_id: str = Query(default="default-golfer"),
) -> CourseDossier:
    """Save a researched course dossier (scrubbing hotel address before storage)."""
    data = dossier.model_dump()
    if not data.get("dossier_id"):
        data["dossier_id"] = f"course-{uuid.uuid4().hex[:10]}"
    if not data.get("created_at"):
        data["created_at"] = datetime.now(UTC).isoformat()
    # Scrub street-level PII from origin_label before persisting
    data["drive"]["origin_label"] = get_redactor().redact_text(
        data["drive"].get("origin_label", "")
    )
    clean = CourseDossier.model_validate(data)
    return get_store().save_course(user_id, clean)


@app.delete("/api/courses/{dossier_id}")
async def delete_saved_course(
    dossier_id: str,
    user_id: str = Query(default="default-golfer"),
) -> dict[str, bool]:
    """Remove a saved course dossier."""
    deleted = get_store().delete_course(user_id, dossier_id)
    if not deleted:
        raise HTTPException(status_code=404, detail="Saved course not found.")
    return {"deleted": True}


# ---------------------------------------------------------------------------
# Golfer Profile Preferences (Async PII-Scrubbed Persistence)
# ---------------------------------------------------------------------------


@app.get("/api/profile", response_model=GolferProfile)
async def get_profile(
    user_id: str = Query(default="default-golfer"),
) -> GolferProfile:
    """Fetch the golfer's saved preferences."""
    return get_store().get_profile(user_id)


@app.put("/api/profile", response_model=GolferProfile)
async def update_profile(profile: GolferProfile) -> GolferProfile:
    """Update golfer preferences asynchronously with PII scrubbing."""
    clean_data = profile.model_dump()
    clean_data["notes"] = get_redactor().redact_text(clean_data.get("notes", ""))
    clean = GolferProfile.model_validate(clean_data)
    schedule_profile_persistence(get_store(), clean)
    return clean


# ---------------------------------------------------------------------------
# Static React SPA Mount (Production / Cloud Run)
# ---------------------------------------------------------------------------

if FRONTEND_DIST.exists():
    assets_dir = FRONTEND_DIST / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=assets_dir), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str) -> FileResponse:
        if full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="API route not found.")
        candidate = FRONTEND_DIST / full_path
        if candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST / "index.html")
