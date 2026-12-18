"""Strict Pydantic v2 schemas for tools, agents, persistence, and APIs.

Every model is intentionally explicit so that tool arguments, LLM structured
outputs, and dashboard payloads are validated before reaching downstream code
or the UI.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

# ---------------------------------------------------------------------------
# Common & Citation Schemas
# ---------------------------------------------------------------------------


class SourceCitation(BaseModel):
    """Reference link backing a publicly sourced fact."""

    title: str = Field(..., min_length=1, description="Short source title or publisher name.")
    url: str = Field(..., min_length=1, description="Public HTTPS URL of the source.")


class CoordinatePoint(BaseModel):
    """WGS84 latitude/longitude pair."""

    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)


class ToolErrorResponse(BaseModel):
    """Structured error returned to the LLM with actionable recovery guidance."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["error"] = "error"
    error_code: str = Field(..., description="Machine-readable error identifier.")
    message: str = Field(..., description="Human-readable summary of what failed.")
    recovery_guidance: str = Field(
        ...,
        description="Concrete instructions telling the agent how to recover or inform the user.",
    )
    retryable: bool = Field(default=False, description="Whether retrying the call may succeed.")


# ---------------------------------------------------------------------------
# Geocoding Tool Schemas
# ---------------------------------------------------------------------------


class GeocodeResult(BaseModel):
    """Resolved geographic coordinates from OpenStreetMap Nominatim."""

    model_config = ConfigDict(extra="forbid")

    status: Literal["ok"] = "ok"
    query: str
    display_name: str
    latitude: float = Field(..., ge=-90.0, le=90.0)
    longitude: float = Field(..., ge=-180.0, le=180.0)
    source: str = "OpenStreetMap Nominatim"


# ---------------------------------------------------------------------------
# Course Profile Schemas
# ---------------------------------------------------------------------------


class FacilityItem(BaseModel):
    """On-site golf course amenity and its verified availability status."""

    name: str = Field(..., description="Facility name, e.g. 'Halfway House & Restrooms'.")
    availability: Literal["available", "unavailable", "limited", "unverified"] = Field(
        ...,
        description="Use 'unverified' if not explicitly confirmed by public sources.",
    )
    notes: str = Field(default="", description="Brief factual detail (e.g., 'Between holes 9 and 10').")


class CourseProfile(BaseModel):
    """Structured factual overview of a golf course."""

    course_name: str
    location: str = Field(..., description="City, region/state, and country.")
    official_website: str = Field(default="", description="Official course URL if found.")
    course_map_url: str = Field(
        default="",
        description="Official course layout map, hole-by-hole guide, or scorecard URL if found.",
    )
    coordinates: CoordinatePoint | None = Field(
        default=None,
        description="WGS84 latitude/longitude of the golf course clubhouse/grounds.",
    )
    holes: int | None = Field(default=None, ge=1, le=108, description="Number of holes (e.g., 18, 9, 27).")
    par: int | None = Field(default=None, ge=20, le=80)
    yardage_or_length: str = Field(default="Not publicly listed")
    slope_rating: str = Field(default="Not publicly listed")
    course_rating: str = Field(default="Not publicly listed")
    difficulty_level: str = Field(
        default="Unverified",
        description="Concise assessment (e.g., 'Challenging — championship links').",
    )
    course_style: str = Field(default="Not specified", description="e.g., Links, Parkland, Heathland, Desert.")
    expected_round_duration: str = Field(
        default="Typically 4h 00m – 4h 30m (confirm with pro shop)",
        description="Published pace of play or typical duration.",
    )
    dress_code: str = Field(default="Not publicly listed")
    walking_or_cart_notes: str = Field(default="Not publicly listed")
    summary: str = Field(..., description="2–3 sentence editorial overview of the course.")
    facilities: list[FacilityItem] = Field(
        default_factory=list,
        description="Key amenities: halfway house, restrooms, parking, club/cart rentals, pro shop, range, dining.",
    )
    citations: list[SourceCitation] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Weather & Outfit Schemas
# ---------------------------------------------------------------------------


class WeatherWindow(BaseModel):
    """Forecast slice for a portion of the playing day (morning/midday/afternoon)."""

    label: str = Field(..., description="e.g., 'Morning (08:00–11:00)'.")
    temp_c: float
    feels_like_c: float
    precipitation_probability_pct: int = Field(..., ge=0, le=100)
    wind_kmh: float = Field(..., ge=0.0)
    wind_gust_kmh: float | None = Field(default=None, ge=0.0)
    condition: str


class WeatherOutfitBrief(BaseModel):
    """Weather forecast from Open-Meteo paired with practical golf attire advice."""

    target_date: str
    data_mode: Literal["forecast", "outside_forecast_window", "unavailable"] = Field(
        ...,
        description="Explicitly marks whether live 16-day forecast data was available.",
    )
    summary: str
    temp_min_c: float | None = None
    temp_max_c: float | None = None
    precipitation_probability_max_pct: int | None = Field(default=None, ge=0, le=100)
    wind_speed_max_kmh: float | None = Field(default=None, ge=0.0)
    uv_index_max: float | None = Field(default=None, ge=0.0)
    sunrise: str = Field(default="")
    sunset: str = Field(default="")
    windows: list[WeatherWindow] = Field(default_factory=list)
    outfit_recommendations: list[str] = Field(
        default_factory=list,
        description="Actionable layering, footwear, rain gear, and sun protection tips.",
    )
    packing_checklist: list[str] = Field(default_factory=list)
    source: str = Field(default="Open-Meteo Public Weather API")


# ---------------------------------------------------------------------------
# Booking Options & Fees Schemas (Strictly Public, Never Fabricated)
# ---------------------------------------------------------------------------


class BookingOption(BaseModel):
    """A publicly listed booking channel or published green-fee tier."""

    channel_name: str = Field(..., description="e.g., 'Official Course Website', 'Leadingcourses', 'GolfNow'.")
    rate_label: str = Field(..., description="e.g., 'Visitor 18-hole weekday (high season)'.")
    published_price: str = Field(
        ...,
        description="Published price or range with currency, or 'Check booking link for live rate'.",
    )
    availability_note: str = Field(
        ...,
        description="Honest note — never fabricate live tee-time slot counts.",
    )
    booking_url: str = Field(default="", description="Direct public URL to inspect or book.")
    includes_notes: str = Field(default="", description="e.g., 'Walking; buggy extra'.")


class BookingBrief(BaseModel):
    """Publicly sourced booking & fee guidance."""

    live_inventory_verified: bool = Field(
        default=False,
        description="Always false unless exact real-time slots are returned by a public endpoint.",
    )
    honesty_notice: str = Field(
        default=(
            "Rates and channels below come from publicly available web sources. "
            "Real-time tee-time slot availability must be confirmed directly on the booking link."
        )
    )
    booking_window: str = Field(default="Not publicly listed")
    handicap_requirement: str = Field(default="Not publicly listed")
    pro_shop_phone: str = Field(default="Not publicly listed")
    pro_shop_email: str = Field(default="Not publicly listed")
    options: list[BookingOption] = Field(default_factory=list)
    citations: list[SourceCitation] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Course News & Trivia Schemas
# ---------------------------------------------------------------------------


class NewsHighlight(BaseModel):
    """Notable public news item, tournament, or famous-player trivia."""

    headline: str
    category: Literal["famous_player", "tournament", "news", "architecture", "renovation"]
    date_or_year: str = Field(default="Unspecified")
    summary: str
    source_title: str
    source_url: str = Field(default="")


class CourseNewsBrief(BaseModel):
    """Collection of verified online news and notable history for the course."""

    famous_players_noted: list[str] = Field(default_factory=list)
    major_tournaments_hosted: list[str] = Field(default_factory=list)
    highlights: list[NewsHighlight] = Field(default_factory=list)
    citations: list[SourceCitation] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Driving Logistics & Departure Calculator Schemas
# ---------------------------------------------------------------------------


class DriveLogistics(BaseModel):
    """Driving route from hotel to golf course via OpenStreetMap / OSRM."""

    status: Literal["ok", "not_requested", "unavailable"] = "not_requested"
    origin_label: str = Field(default="", description="Hotel or starting area (redacted in logs).")
    destination_label: str = Field(default="")
    distance_km: float | None = Field(default=None, ge=0.0)
    distance_miles: float | None = Field(default=None, ge=0.0)
    duration_minutes: int | None = Field(default=None, ge=0)
    recommended_buffer_minutes: int = Field(default=15, ge=0)
    warmup_minutes: int = Field(default=45, ge=0)
    preferred_tee_time: str = Field(default="", description="HH:MM (24h) if supplied.")
    recommended_departure_time: str = Field(
        default="",
        description="Calculated HH:MM departure from hotel.",
    )
    origin_coords: CoordinatePoint | None = None
    destination_coords: CoordinatePoint | None = None
    route_geometry: list[list[float]] = Field(
        default_factory=list,
        description="Ordered [lat, lon] pairs for rendering the OSRM polyline on Leaflet.",
    )
    google_maps_url: str = Field(default="")
    osm_directions_url: str = Field(default="")
    notes: str = Field(default="")
    source: str = Field(default="OSRM & OpenStreetMap (free-flow estimate; check live traffic)")


# ---------------------------------------------------------------------------
# Quality Self-Evaluation Schema
# ---------------------------------------------------------------------------


class QualityAudit(BaseModel):
    """Self-evaluation result produced by QualitySelfEvalAgent."""

    passed: bool
    confidence_score: float = Field(..., ge=0.0, le=1.0)
    fabrications_detected: bool = Field(default=False)
    missing_fields: list[str] = Field(default_factory=list)
    notes: str = Field(default="")


# ---------------------------------------------------------------------------
# Unified Dashboard Dossier Schema
# ---------------------------------------------------------------------------


class CourseDossier(BaseModel):
    """Complete synthesized golf trip dossier returned to the React dashboard."""

    dossier_id: str = Field(default="")
    created_at: str = Field(default="")
    target_date: str
    target_dates: list[str] = Field(
        default_factory=list,
        description="All requested play dates (ISO YYYY-MM-DD, sorted).",
    )
    course: CourseProfile
    weather: WeatherOutfitBrief
    weather_by_date: list[WeatherOutfitBrief] = Field(
        default_factory=list,
        description="Per-date Open-Meteo forecasts when multiple play dates are requested.",
    )
    booking: BookingBrief
    news: CourseNewsBrief
    drive: DriveLogistics
    concierge_tip: str = Field(
        default="",
        description="One concise, high-value tip tailored to the course, weather, and golfer profile.",
    )
    quality_audit: QualityAudit | None = None


# ---------------------------------------------------------------------------
# Golfer Profile & HITL Booking Hold Schemas
# ---------------------------------------------------------------------------


class GolferProfile(BaseModel):
    """Persisted golfer preferences (PII-scrubbed before logging/memory)."""

    model_config = ConfigDict(extra="forbid")

    user_id: str = Field(default="default-golfer")
    display_alias: str = Field(default="Travelling Golfer")
    handicap_index: float | None = Field(default=None, ge=-10.0, le=54.0)
    mobility_preference: Literal["walking", "pull_trolley", "buggy_cart", "caddie", "no_preference"] = (
        "walking"
    )
    needs_club_rental: bool = False
    preferred_warmup_minutes: int = Field(default=45, ge=0, le=180)
    outfit_sensitivity: Literal["runs_cold", "balanced", "runs_warm"] = "balanced"
    preferred_currency: str = Field(default="EUR", min_length=3, max_length=3)
    notes: str = Field(default="", max_length=500)


class BookingHoldRequest(BaseModel):
    """Validated input for creating a HITL-confirmed tee-time calendar hold."""

    model_config = ConfigDict(extra="forbid")

    course_name: str = Field(..., min_length=2)
    course_location: str = Field(..., min_length=2)
    play_date: str = Field(..., description="ISO date YYYY-MM-DD.")
    tee_time: str = Field(..., description="HH:MM (24-hour local time).")
    players: int = Field(default=1, ge=1, le=4)
    booking_channel: str = Field(default="Official Course Website")
    booking_url: str = Field(default="")
    estimated_green_fee: str = Field(default="Confirm on booking link")
    estimated_duration_minutes: int = Field(default=255, ge=60, le=420)
    departure_time: str = Field(default="")
    notes: str = Field(default="")

    @field_validator("play_date")
    @classmethod
    def validate_iso_date(cls, value: str) -> str:
        date.fromisoformat(value)
        return value

    @field_validator("tee_time")
    @classmethod
    def validate_hhmm(cls, value: str) -> str:
        datetime.strptime(value, "%H:%M")
        return value


class BookingHoldRecord(BaseModel):
    """Stored tee-time calendar hold & booking handoff summary."""

    model_config = ConfigDict(extra="forbid")

    hold_id: str
    status: Literal["confirmed_calendar_hold"] = "confirmed_calendar_hold"
    created_at: str
    request: BookingHoldRequest
    ics_download_path: str
    handoff_message: str
    payment_disclaimer: str = (
        "This is a personal calendar hold and booking handoff record only. "
        "No payment has been charged and no live tee time was reserved with the course."
    )


# ---------------------------------------------------------------------------
# Trace Event & API Request/Response Schemas
# ---------------------------------------------------------------------------


class TraceEvent(BaseModel):
    """Observability event displayed in the UI's collapsible Agent Trace drawer."""

    model_config = ConfigDict(extra="forbid")

    timestamp: str
    trace_id: str
    phase: Literal["agent_start", "agent_end", "tool_intent", "tool_outcome", "model_call", "guardrail", "memory"]
    actor: str
    model: str = ""
    summary: str
    status: Literal["ok", "blocked", "error", "pending"] = "ok"
    duration_ms: int | None = None
    metadata: dict[str, object] = Field(default_factory=dict)


class ResearchRequest(BaseModel):
    """API request to research a golf course and generate a dashboard dossier."""

    model_config = ConfigDict(extra="forbid")

    course_name: str = Field(..., min_length=2, max_length=160)
    play_date: str = Field(..., description="Primary ISO date YYYY-MM-DD.")
    play_dates: list[str] = Field(
        default_factory=list,
        max_length=7,
        description="Optional list of up to 7 ISO dates YYYY-MM-DD to compare weather for the same course.",
    )
    hotel_location: str = Field(default="", max_length=240)
    preferred_tee_time: str = Field(default="", max_length=5)
    warmup_minutes: int | None = Field(default=None, ge=0, le=180)
    user_id: str = Field(default="default-golfer")
    session_id: str | None = None

    @field_validator("play_date")
    @classmethod
    def validate_play_date(cls, value: str) -> str:
        date.fromisoformat(value)
        return value

    @field_validator("play_dates")
    @classmethod
    def validate_play_dates(cls, values: list[str]) -> list[str]:
        cleaned: list[str] = []
        for item in values:
            date.fromisoformat(item)
            if item not in cleaned:
                cleaned.append(item)
        return sorted(cleaned)

    @field_validator("preferred_tee_time")
    @classmethod
    def validate_tee_time(cls, value: str) -> str:
        if value:
            datetime.strptime(value, "%H:%M")
        return value


class ChatRequest(BaseModel):
    """API request for follow-up Q&A scoped to the active golf course."""

    model_config = ConfigDict(extra="forbid")

    message: str = Field(..., min_length=1, max_length=2000)
    session_id: str
    user_id: str = Field(default="default-golfer")
    course_context: str = Field(default="")


class PendingConfirmation(BaseModel):
    """HITL tool confirmation challenge surfaced to the UI."""

    model_config = ConfigDict(extra="forbid")

    confirmation_id: str
    tool_name: str
    arguments: dict[str, object]
    prompt: str


class ChatResponse(BaseModel):
    """API response from the conversational concierge."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    trace_id: str
    reply: str
    pending_confirmation: PendingConfirmation | None = None
    traces: list[TraceEvent] = Field(default_factory=list)


class ConfirmToolRequest(BaseModel):
    """API request approving or rejecting a paused HITL tool confirmation."""

    model_config = ConfigDict(extra="forbid")

    session_id: str
    user_id: str = Field(default="default-golfer")
    confirmation_id: str
    approved: bool


class TripPdfExportRequest(BaseModel):
    """API request to export one or more saved course dossiers into a single PDF."""

    trip_title: str = Field(default="Golf Trip Dossier", max_length=120)
    dossiers: list[CourseDossier] = Field(..., min_length=1, max_length=20)
