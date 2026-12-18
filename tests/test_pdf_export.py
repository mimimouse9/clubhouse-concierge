"""Tests for European date formatting and PDF dossier export with clickable links."""

from __future__ import annotations

from clubhouse_concierge.schemas import (
    BookingBrief,
    BookingOption,
    CoordinatePoint,
    CourseDossier,
    CourseNewsBrief,
    CourseProfile,
    DriveLogistics,
    FacilityItem,
    NewsHighlight,
    QualityAudit,
    SourceCitation,
    WeatherOutfitBrief,
)
from clubhouse_concierge.tools.pdf_export import (
    _collect_all_links,
    format_eu_date,
    render_dossier_pdf,
    render_trip_pdf,
)


def _sample_dossier() -> CourseDossier:
    return CourseDossier(
        dossier_id="course-test1",
        created_at="2026-06-01T12:00:00Z",
        target_date="2026-06-15",
        course=CourseProfile(
            course_name="Old Course at St Andrews",
            location="St Andrews, Scotland",
            official_website="https://standrews.com",
            holes=18,
            par=72,
            difficulty_level="Challenging links",
            course_style="Links",
            summary="Historic coastal links course in Fife, Scotland.",
            facilities=[
                FacilityItem(name="Halfway House", availability="available", notes="Near the turn"),
                FacilityItem(name="Pro Shop", availability="available", notes=""),
            ],
            citations=[SourceCitation(title="Official Site", url="https://standrews.com")],
        ),
        weather=WeatherOutfitBrief(
            target_date="2026-06-15",
            data_mode="forecast",
            summary="Mild and breezy links weather.",
            temp_min_c=11.0,
            temp_max_c=18.0,
            precipitation_probability_max_pct=15,
            wind_speed_max_kmh=20.0,
            sunrise="04:22",
            sunset="22:02",
            outfit_recommendations=["Moisture-wicking polo with a windproof layer."],
            packing_checklist=["Windproof jacket", "Cap"],
        ),
        booking=BookingBrief(
            options=[
                BookingOption(
                    channel_name="St Andrews Links Trust",
                    rate_label="18 holes",
                    published_price="Check booking link",
                    availability_note="Confirm live slot availability on the booking link.",
                    booking_url="https://standrews.com/play/visitor-tee-times",
                )
            ],
            citations=[
                SourceCitation(title="Green Fees", url="https://standrews.com/play/green-fees")
            ],
        ),
        news=CourseNewsBrief(
            famous_players_noted=["Jack Nicklaus"],
            highlights=[
                NewsHighlight(
                    headline="Home of Golf Heritage",
                    category="tournament",
                    date_or_year="1873",
                    summary="Frequent host of The Open Championship.",
                    source_title="The Open",
                    source_url="https://www.theopen.com/heritage",
                )
            ],
        ),
        drive=DriveLogistics(
            status="ok",
            distance_km=12.4,
            distance_miles=7.7,
            duration_minutes=18,
            preferred_tee_time="09:00",
            recommended_departure_time="07:42",
            google_maps_url="https://www.google.com/maps/dir/?api=1&destination=56.3433,-2.8027",
            osm_directions_url="https://www.openstreetmap.org/directions?route=56.33,-2.79;56.3433,-2.8027",
            notes="Free-flow estimate.",
        ),
        concierge_tip="Allow extra time for links wind on the closing stretch.",
        quality_audit=QualityAudit(passed=True, confidence_score=0.95, notes="Grounded."),
    )


def test_format_eu_date() -> None:
    assert format_eu_date("2026-06-15") == "15.06.2026"
    assert format_eu_date("2026-01-05T09:30:00Z") == "05.01.2026"
    assert format_eu_date("") == "—"


def test_collect_all_links_deduplicates() -> None:
    links = _collect_all_links(_sample_dossier())
    urls = [url for _, _, url in links]
    assert len(urls) == len(set(urls))
    assert "https://standrews.com" in urls
    assert "https://standrews.com/play/visitor-tee-times" in urls
    assert "https://standrews.com/play/green-fees" in urls
    assert "https://www.theopen.com/heritage" in urls
    assert "https://www.google.com/maps/dir/?api=1&destination=56.3433,-2.8027" in urls
    assert "https://www.openstreetmap.org/directions?route=56.33,-2.79;56.3433,-2.8027" in urls


def test_render_dossier_pdf_contains_uri_annotations() -> None:
    pdf_bytes = render_dossier_pdf(_sample_dossier())
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 2000
    assert b"/URI (https://standrews.com)" in pdf_bytes
    assert b"/URI (https://standrews.com/play/visitor-tee-times)" in pdf_bytes
    assert b"/URI (https://www.theopen.com/heritage)" in pdf_bytes
    assert b"/URI (https://www.google.com/maps/dir/?api=1&destination=56.3433,-2.8027)" in pdf_bytes


def test_render_trip_pdf_combines_courses_maps_and_multi_dates() -> None:
    first = _sample_dossier()
    first.course.course_map_url = "https://standrews.com/course/old-course"
    first.course.coordinates = CoordinatePoint(latitude=56.3433, longitude=-2.8027)
    first.target_dates = ["2026-06-15", "2026-06-16"]
    first.weather_by_date = [
        first.weather,
        first.weather.model_copy(update={"target_date": "2026-06-16", "temp_max_c": 19.0}),
    ]

    second = _sample_dossier().model_copy(deep=True)
    second.dossier_id = "course-test2"
    second.course.course_name = "Pinehurst No. 2"
    second.course.official_website = "https://www.pinehurst.com"

    pdf_bytes = render_trip_pdf([first, second], trip_title="Sample Golf Trip")
    assert pdf_bytes.startswith(b"%PDF-")
    assert b"/URI (https://standrews.com/course/old-course)" in pdf_bytes
    assert b"basemap=satellite" in pdf_bytes
    assert b"/URI (https://www.pinehurst.com)" in pdf_bytes
