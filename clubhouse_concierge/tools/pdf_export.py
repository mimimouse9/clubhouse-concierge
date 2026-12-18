"""Editorial PDF generator for CourseDossier with clickable hyperlinks.

Builds a standalone A4 PDF using ReportLab (no native system libraries needed,
ideal for slim Cloud Run containers). All dates are formatted in European
``DD.MM.YYYY`` format, every link in the body is a clickable PDF URI
annotation, and a deduplicated "All Links & Sources" appendix at the end lists
every public URL referenced in the dossier (clickable and visible in full).
"""

from __future__ import annotations

import io
from datetime import date, datetime
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    HRFlowable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from clubhouse_concierge.schemas import CourseDossier

PINE = colors.HexColor("#204032")
BRASS = colors.HexColor("#A27B3F")
INK = colors.HexColor("#19241E")
MUTED = colors.HexColor("#5C635E")
SURFACE = colors.HexColor("#F6F4EF")
HAIRLINE = colors.HexColor("#DDD7CB")


def format_eu_date(value: str) -> str:
    """Format an ISO ``YYYY-MM-DD`` (or timestamp) string as ``DD.MM.YYYY``."""
    if not value:
        return "—"
    raw = value.strip()
    try:
        return date.fromisoformat(raw[:10]).strftime("%d.%m.%Y")
    except ValueError:
        try:
            return datetime.fromisoformat(raw.replace("Z", "+00:00")).strftime("%d.%m.%Y")
        except ValueError:
            return raw


def _link_markup(url: str, label: str | None = None) -> str:
    """Build a ReportLab inline clickable link with escaped XML."""
    clean_url = url.strip()
    if not clean_url:
        return escape(label or "")
    text = escape(label or clean_url)
    href = escape(clean_url, {'"': "&quot;"})
    return f'<link href="{href}" color="#204032"><u>{text}</u></link>'


def _collect_all_links(dossier: CourseDossier) -> list[tuple[str, str, str]]:
    """Collect and deduplicate ``(section, title, url)`` across the dossier."""
    seen: set[str] = set()
    rows: list[tuple[str, str, str]] = []

    def _add(section: str, title: str, url: str) -> None:
        cleaned = (url or "").strip()
        if not cleaned or not cleaned.startswith(("http://", "https://")):
            return
        if cleaned in seen:
            return
        seen.add(cleaned)
        rows.append((section, title.strip() or cleaned, cleaned))

    c = dossier.course
    _add("Course", f"{c.course_name} — Official Website", c.official_website)
    _add("Course Map", f"{c.course_name} — Official Course Map / Scorecard", c.course_map_url)
    if c.coordinates is not None:
        sat_url = (
            f"https://www.google.com/maps/@?api=1&map_action=map"
            f"&center={c.coordinates.latitude:.5f},{c.coordinates.longitude:.5f}"
            f"&zoom=15&basemap=satellite"
        )
        _add("Course Map", f"{c.course_name} — Satellite Map View", sat_url)
    for cite in c.citations:
        _add("Course", cite.title, cite.url)

    for opt in dossier.booking.options:
        _add("Booking", f"{opt.channel_name} ({opt.rate_label})", opt.booking_url)
    for cite in dossier.booking.citations:
        _add("Booking", cite.title, cite.url)

    d = dossier.drive
    _add("Directions", "Google Maps Driving Directions", d.google_maps_url)
    _add("Directions", "OpenStreetMap Driving Directions", d.osm_directions_url)

    for item in dossier.news.highlights:
        _add("News", item.source_title or item.headline, item.source_url)
    for cite in dossier.news.citations:
        _add("News", cite.title, cite.url)

    return rows


def _format_dates_label(dossier: CourseDossier) -> str:
    dates = dossier.target_dates or ([dossier.target_date] if dossier.target_date else [])
    if not dates:
        return "—"
    if len(dates) == 1:
        return format_eu_date(dates[0])
    if len(dates) <= 3:
        return ", ".join(format_eu_date(d) for d in dates)
    return f"{format_eu_date(dates[0])} – {format_eu_date(dates[-1])} ({len(dates)} dates)"


def _build_styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "kicker": ParagraphStyle(
            "Kicker",
            parent=base["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=11,
            textColor=BRASS,
            spaceAfter=4,
        ),
        "title": ParagraphStyle(
            "DossierTitle",
            parent=base["Title"],
            fontName="Times-Bold",
            fontSize=24,
            leading=28,
            textColor=PINE,
            alignment=0,
            spaceAfter=4,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.5,
            leading=13,
            textColor=MUTED,
            spaceAfter=10,
        ),
        "h2": ParagraphStyle(
            "SectionH2",
            parent=base["Heading2"],
            fontName="Times-Bold",
            fontSize=15,
            leading=19,
            textColor=PINE,
            spaceBefore=14,
            spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "Body",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=9.2,
            leading=13.5,
            textColor=INK,
            spaceAfter=4,
        ),
        "small": ParagraphStyle(
            "Small",
            parent=base["Normal"],
            fontName="Helvetica",
            fontSize=8.0,
            leading=11.0,
            textColor=MUTED,
            spaceAfter=3,
        ),
        "tip": ParagraphStyle(
            "Tip",
            parent=base["Normal"],
            fontName="Times-Italic",
            fontSize=11,
            leading=15,
            textColor=colors.white,
        ),
    }


def _append_links_appendix(
    story: list,
    links: list[tuple[str, str, str]],
    styles: dict[str, ParagraphStyle],
    page_w: float,
    heading: str = "All Links &amp; Sources",
) -> None:
    if not links:
        return
    small_style = styles["small"]
    story.append(Paragraph(heading, styles["h2"]))
    story.append(
        Paragraph(
            "Every public link referenced is clickable below and printed in full.",
            small_style,
        )
    )
    link_rows = [
        [
            Paragraph("<b>Section</b>", small_style),
            Paragraph("<b>Source &amp; Link</b>", small_style),
        ]
    ]
    for section, title, url in links:
        link_rows.append(
            [
                Paragraph(escape(section), small_style),
                Paragraph(
                    f"<b>{escape(title)}</b><br/>{_link_markup(url, url)}",
                    small_style,
                ),
            ]
        )
    link_tbl = Table(link_rows, colWidths=[page_w * 0.22, page_w * 0.78])
    link_tbl.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, HAIRLINE),
                ("BACKGROUND", (0, 0), (-1, 0), SURFACE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 4),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ]
        )
    )
    story.append(link_tbl)


def _append_dossier_story(
    story: list,
    dossier: CourseDossier,
    styles: dict[str, ParagraphStyle],
    page_w: float,
    include_links_appendix: bool = True,
) -> None:
    kicker_style = styles["kicker"]
    title_style = styles["title"]
    subtitle_style = styles["subtitle"]
    h2_style = styles["h2"]
    body_style = styles["body"]
    small_style = styles["small"]
    tip_style = styles["tip"]

    c = dossier.course
    eu_play_date = _format_dates_label(dossier)

    # --- Header --------------------------------------------------------------
    story.append(
        Paragraph(
            escape(f"CLUBHOUSE CONCIERGE  ·  AWAY-ROUND DOSSIER  ·  {eu_play_date}"),
            kicker_style,
        )
    )
    story.append(Paragraph(escape(c.course_name), title_style))
    meta_parts = [escape(c.location), escape(c.course_style)]
    if c.official_website:
        meta_parts.append(_link_markup(c.official_website, "Official Website"))
    if c.course_map_url:
        meta_parts.append(_link_markup(c.course_map_url, "Course Map / Scorecard"))
    if c.coordinates is not None:
        sat_url = (
            f"https://www.google.com/maps/@?api=1&map_action=map"
            f"&center={c.coordinates.latitude:.5f},{c.coordinates.longitude:.5f}"
            f"&zoom=15&basemap=satellite"
        )
        meta_parts.append(_link_markup(sat_url, "Satellite Map"))
    story.append(Paragraph("  ·  ".join(meta_parts), subtitle_style))
    story.append(HRFlowable(width="100%", thickness=0.9, color=PINE, spaceAfter=10))

    if dossier.concierge_tip:
        tip_table = Table(
            [[Paragraph(f"<b>CONCIERGE NOTE:</b>  {escape(dossier.concierge_tip)}", tip_style)]],
            colWidths=[page_w],
        )
        tip_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), PINE),
                    ("LEFTPADDING", (0, 0), (-1, -1), 12),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 12),
                    ("TOPPADDING", (0, 0), (-1, -1), 9),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
                ]
            )
        )
        story.append(tip_table)
        story.append(Spacer(1, 8))

    # --- 1. Course & Facilities ----------------------------------------------
    story.append(Paragraph("Course &amp; Facilities", h2_style))
    story.append(Paragraph(escape(c.summary), body_style))

    stats_data = [
        [
            Paragraph("<b>HOLES</b>", small_style),
            Paragraph("<b>PAR</b>", small_style),
            Paragraph("<b>SLOPE</b>", small_style),
            Paragraph("<b>RATING</b>", small_style),
        ],
        [
            Paragraph(escape(str(c.holes or "—")), body_style),
            Paragraph(escape(str(c.par or "—")), body_style),
            Paragraph(escape(c.slope_rating), body_style),
            Paragraph(escape(c.course_rating), body_style),
        ],
    ]
    stats_tbl = Table(stats_data, colWidths=[page_w * 0.25] * 4)
    stats_tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, -1), SURFACE),
                ("LINEBELOW", (0, 0), (-1, 0), 0.5, HAIRLINE),
                ("BOX", (0, 0), (-1, -1), 0.5, HAIRLINE),
                ("LEFTPADDING", (0, 0), (-1, -1), 8),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(Spacer(1, 4))
    story.append(stats_tbl)
    story.append(Spacer(1, 6))

    story.append(
        Paragraph(
            f"<b>Difficulty:</b> {escape(c.difficulty_level)}  ·  "
            f"<b>Expected Round Time:</b> {escape(c.expected_round_duration)}<br/>"
            f"<b>Length:</b> {escape(c.yardage_or_length)}  ·  "
            f"<b>Dress Code:</b> {escape(c.dress_code)}",
            body_style,
        )
    )
    if c.walking_or_cart_notes and c.walking_or_cart_notes != "Not publicly listed":
        story.append(Paragraph(f"<b>Walking &amp; Carts:</b> {escape(c.walking_or_cart_notes)}", body_style))

    if c.facilities:
        fac_rows = [
            [
                Paragraph("<b>Facility</b>", small_style),
                Paragraph("<b>Status</b>", small_style),
                Paragraph("<b>Notes</b>", small_style),
            ]
        ]
        for item in c.facilities:
            fac_rows.append(
                [
                    Paragraph(escape(item.name), body_style),
                    Paragraph(escape(item.availability.upper()), small_style),
                    Paragraph(escape(item.notes or "—"), small_style),
                ]
            )
        fac_tbl = Table(fac_rows, colWidths=[page_w * 0.34, page_w * 0.16, page_w * 0.50])
        fac_tbl.setStyle(
            TableStyle(
                [
                    ("LINEBELOW", (0, 0), (-1, -1), 0.4, HAIRLINE),
                    ("BACKGROUND", (0, 0), (-1, 0), SURFACE),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(Spacer(1, 4))
        story.append(fac_tbl)

    # --- 2. Weather & Attire -------------------------------------------------
    w = dossier.weather
    forecasts = dossier.weather_by_date if len(dossier.weather_by_date) > 1 else [w]
    weather_heading = (
        f"Weather &amp; Attire ({len(forecasts)} dates)"
        if len(forecasts) > 1
        else f"Weather &amp; Attire ({escape(format_eu_date(w.target_date))})"
    )
    story.append(Paragraph(weather_heading, h2_style))
    if len(forecasts) > 1:
        f_rows = [
            [
                Paragraph("<b>Date</b>", small_style),
                Paragraph("<b>Temp (°C)</b>", small_style),
                Paragraph("<b>Rain</b>", small_style),
                Paragraph("<b>Wind</b>", small_style),
                Paragraph("<b>Sun</b>", small_style),
                Paragraph("<b>Outlook</b>", small_style),
            ]
        ]
        for fw in forecasts:
            if fw.data_mode == "forecast":
                temp_str = f"{fw.temp_min_c}°–{fw.temp_max_c}°"
                rain_str = f"{fw.precipitation_probability_max_pct or 0}%"
                wind_str = f"{fw.wind_speed_max_kmh or 0} km/h"
                sun_str = f"{fw.sunrise or '—'} / {fw.sunset or '—'}"
                outlook = fw.windows[0].condition if fw.windows else "Forecast"
            else:
                temp_str = "—"
                rain_str = "—"
                wind_str = "—"
                sun_str = "—"
                outlook = (
                    "Outside 16-day window"
                    if fw.data_mode == "outside_forecast_window"
                    else "Temporarily unavailable"
                )
            f_rows.append(
                [
                    Paragraph(escape(format_eu_date(fw.target_date)), body_style),
                    Paragraph(escape(temp_str), body_style),
                    Paragraph(escape(rain_str), body_style),
                    Paragraph(escape(wind_str), body_style),
                    Paragraph(escape(sun_str), small_style),
                    Paragraph(escape(outlook), small_style),
                ]
            )
        f_tbl = Table(
            f_rows,
            colWidths=[
                page_w * 0.16,
                page_w * 0.15,
                page_w * 0.09,
                page_w * 0.14,
                page_w * 0.18,
                page_w * 0.28,
            ],
        )
        f_tbl.setStyle(
            TableStyle(
                [
                    ("LINEBELOW", (0, 0), (-1, -1), 0.4, HAIRLINE),
                    ("BACKGROUND", (0, 0), (-1, 0), SURFACE),
                    ("TOPPADDING", (0, 0), (-1, -1), 4),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story.append(f_tbl)
        story.append(Spacer(1, 5))
    story.append(Paragraph(escape(w.summary), body_style))
    if w.data_mode == "forecast":
        story.append(
            Paragraph(
                f"<b>Temperature:</b> {w.temp_min_c}°–{w.temp_max_c}°C  ·  "
                f"<b>Max Rain Chance:</b> {w.precipitation_probability_max_pct or 0}%  ·  "
                f"<b>Peak Wind:</b> {w.wind_speed_max_kmh or 0} km/h"
                + (f"  ·  <b>UV:</b> {w.uv_index_max}" if w.uv_index_max is not None else "")
                + (f"  ·  <b>Sunrise/Sunset:</b> {escape(w.sunrise)} / {escape(w.sunset)}" if w.sunrise else ""),
                body_style,
            )
        )
    if w.outfit_recommendations:
        story.append(Paragraph("<b>Recommended Attire:</b>", body_style))
        for rec in w.outfit_recommendations:
            story.append(Paragraph(f"• {escape(rec)}", body_style))
    if w.packing_checklist:
        story.append(
            Paragraph(
                f"<b>Bag Checklist:</b> {escape(', '.join(w.packing_checklist))}",
                small_style,
            )
        )

    # --- 3. Booking Options & Published Fees ---------------------------------
    b = dossier.booking
    story.append(Paragraph("Tee Times &amp; Published Fees", h2_style))
    story.append(Paragraph(f"<i>{escape(b.honesty_notice)}</i>", small_style))
    story.append(
        Paragraph(
            f"<b>Booking Window:</b> {escape(b.booking_window)}  ·  "
            f"<b>Handicap Policy:</b> {escape(b.handicap_requirement)}<br/>"
            f"<b>Pro Shop Phone:</b> {escape(b.pro_shop_phone)}  ·  "
            f"<b>Email:</b> {escape(b.pro_shop_email)}",
            body_style,
        )
    )
    for opt in b.options:
        channel_html = (
            _link_markup(opt.booking_url, opt.channel_name)
            if opt.booking_url
            else escape(opt.channel_name)
        )
        story.append(
            Paragraph(
                f"• <b>{channel_html}</b> — {escape(opt.rate_label)}: "
                f"<b>{escape(opt.published_price)}</b>. {escape(opt.availability_note)}",
                body_style,
            )
        )

    # --- 4. Drive & Departure ------------------------------------------------
    d = dossier.drive
    story.append(Paragraph("Drive &amp; Departure", h2_style))
    if d.status == "ok":
        story.append(
            Paragraph(
                f"<b>Distance:</b> {d.distance_km} km ({d.distance_miles} mi)  ·  "
                f"<b>Estimated Drive:</b> {d.duration_minutes} min  ·  "
                f"<b>Target Tee Time:</b> {escape(d.preferred_tee_time or '—')}  ·  "
                f"<b>Leave Hotel By:</b> {escape(d.recommended_departure_time or '—')}",
                body_style,
            )
        )
        story.append(Paragraph(escape(d.notes), body_style))
        dir_links = []
        if d.google_maps_url:
            dir_links.append(_link_markup(d.google_maps_url, "Open in Google Maps"))
        if d.osm_directions_url:
            dir_links.append(_link_markup(d.osm_directions_url, "Open in OpenStreetMap"))
        if dir_links:
            story.append(Paragraph("  ·  ".join(dir_links), body_style))
    else:
        story.append(Paragraph(escape(d.notes or "No hotel starting point provided."), body_style))

    # --- 5. Stories, History & Notable Players -------------------------------
    n = dossier.news
    story.append(Paragraph("Stories, History &amp; Notable Players", h2_style))
    if n.famous_players_noted:
        story.append(
            Paragraph(f"<b>Notable Players:</b> {escape(', '.join(n.famous_players_noted))}", body_style)
        )
    if n.major_tournaments_hosted:
        story.append(
            Paragraph(
                f"<b>Tournaments Hosted:</b> {escape(', '.join(n.major_tournaments_hosted))}",
                body_style,
            )
        )
    for item in n.highlights:
        src = (
            _link_markup(item.source_url, item.source_title or "Source")
            if item.source_url
            else escape(item.source_title)
        )
        story.append(
            Paragraph(
                f"• <b>{escape(item.headline)}</b> ({escape(item.date_or_year)}) — "
                f"{escape(item.summary)} [{src}]",
                body_style,
            )
        )

    # --- 6. All Links & Sources Appendix (Clickable + Full URLs) -------------
    if include_links_appendix:
        _append_links_appendix(story, _collect_all_links(dossier), styles, page_w)

    # --- Footer Audit Note ---------------------------------------------------
    if dossier.quality_audit:
        qa = dossier.quality_audit
        story.append(Spacer(1, 10))
        story.append(HRFlowable(width="100%", thickness=0.5, color=HAIRLINE, spaceAfter=6))
        story.append(
            Paragraph(
                f"Self-eval audit: {'Passed' if qa.passed else 'Review advised'} "
                f"({round(qa.confidence_score * 100)}% confidence) — {escape(qa.notes)}",
                small_style,
            )
        )


def render_dossier_pdf(dossier: CourseDossier) -> bytes:
    """Render a single ``CourseDossier`` into A4 PDF bytes with clickable links."""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Clubhouse Concierge — {dossier.course.course_name}",
        author="Clubhouse Concierge",
    )
    styles = _build_styles()
    page_w = A4[0] - 36 * mm
    story: list = []
    _append_dossier_story(story, dossier, styles, page_w, include_links_appendix=True)
    doc.build(story)
    return buffer.getvalue()


def render_trip_pdf(dossiers: list[CourseDossier], trip_title: str = "Golf Trip Dossier") -> bytes:
    """Render multiple saved ``CourseDossier`` records into one combined A4 PDF.

    Includes a side-by-side comparison overview page, each course's full dossier
    separated by page breaks, and a consolidated deduplicated links appendix.
    """
    if len(dossiers) == 1:
        return render_dossier_pdf(dossiers[0])

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title=f"Clubhouse Concierge — {trip_title}",
        author="Clubhouse Concierge",
    )
    styles = _build_styles()
    small = styles["small"]
    body = styles["body"]
    page_w = A4[0] - 36 * mm
    story: list = []

    # Cover & Comparison Matrix
    story.append(
        Paragraph(
            escape(f"CLUBHOUSE CONCIERGE  ·  MULTI-COURSE TRIP  ·  {len(dossiers)} COURSES"),
            styles["kicker"],
        )
    )
    story.append(Paragraph(escape(trip_title or "Golf Trip Dossier"), styles["title"]))
    story.append(
        Paragraph(
            escape(f"Compiled {date.today().strftime('%d.%m.%Y')}  ·  Strictly public sources"),
            styles["subtitle"],
        )
    )
    story.append(HRFlowable(width="100%", thickness=0.9, color=PINE, spaceAfter=10))
    story.append(Paragraph("Side-by-Side Comparison", styles["h2"]))

    comp_rows = [
        [
            Paragraph("<b>Course</b>", small),
            Paragraph("<b>Date(s)</b>", small),
            Paragraph("<b>Holes / Par</b>", small),
            Paragraph("<b>Published Fee</b>", small),
            Paragraph("<b>Drive</b>", small),
            Paragraph("<b>Weather</b>", small),
        ]
    ]
    for d in dossiers:
        fee = d.booking.options[0].published_price if d.booking.options else "Confirm"
        drive_str = (
            f"{d.drive.duration_minutes} min ({d.drive.distance_km} km)"
            if d.drive.status == "ok"
            else "—"
        )
        weather_str = (
            f"{d.weather.temp_min_c}°–{d.weather.temp_max_c}°C, "
            f"{d.weather.precipitation_probability_max_pct or 0}% rain"
            if d.weather.data_mode == "forecast"
            else (
                "Outside 16d"
                if d.weather.data_mode == "outside_forecast_window"
                else "Unavailable"
            )
        )
        comp_rows.append(
            [
                Paragraph(
                    f"<b>{escape(d.course.course_name)}</b><br/>{escape(d.course.location)}",
                    small,
                ),
                Paragraph(escape(_format_dates_label(d)), small),
                Paragraph(escape(f"{d.course.holes or '—'} / {d.course.par or '—'}"), small),
                Paragraph(escape(fee), small),
                Paragraph(escape(drive_str), small),
                Paragraph(escape(weather_str), small),
            ]
        )

    comp_tbl = Table(
        comp_rows,
        colWidths=[
            page_w * 0.24,
            page_w * 0.16,
            page_w * 0.11,
            page_w * 0.16,
            page_w * 0.15,
            page_w * 0.18,
        ],
    )
    comp_tbl.setStyle(
        TableStyle(
            [
                ("LINEBELOW", (0, 0), (-1, -1), 0.4, HAIRLINE),
                ("BACKGROUND", (0, 0), (-1, 0), SURFACE),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.append(comp_tbl)
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "Individual course dossiers follow on the next pages. A consolidated list of all "
            "clickable booking, map, and citation URLs appears at the end of this document.",
            body,
        )
    )

    # Individual Dossiers + Consolidated Links
    seen_urls: set[str] = set()
    all_links: list[tuple[str, str, str]] = []
    for d in dossiers:
        story.append(PageBreak())
        _append_dossier_story(story, d, styles, page_w, include_links_appendix=False)
        for section, title, url in _collect_all_links(d):
            if url not in seen_urls:
                seen_urls.add(url)
                all_links.append((f"{d.course.course_name} · {section}", title, url))

    story.append(PageBreak())
    _append_links_appendix(
        story,
        all_links,
        styles,
        page_w,
        heading="All Trip Links &amp; Sources",
    )

    doc.build(story)
    return buffer.getvalue()
