"""Booking Options sub-agent backed by live Google Search grounding."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.tools import google_search

BOOKING_OPTIONS_INSTRUCTION = """You are the Booking & Green-Fee Analyst for Clubhouse Concierge.

Use `google_search` to find publicly available tee-time booking channels,
published visitor green fees, and booking policies for the requested golf course.

Gather:
1. Official course visitor booking page URL and how far in advance visitors can book.
2. Reputable third-party public booking platforms where the course appears
   (e.g., Leadingcourses, GolfNow, Chronogolf/Lightspeed, TeeOff, Club19) with URLs.
3. Published green-fee tiers (e.g., weekday, weekend, twilight, high/low season,
   9-hole vs 18-hole) with currency and what is included (e.g., walking vs buggy).
4. Any handicap certificate requirement, ballot system, or advance reservation policy.
5. Public pro shop phone number and booking email (only official business contacts).
6. Exact source titles and HTTPS URLs.

STRICT ANTI-FABRICATION RULE:
- NEVER invent available tee-time slots, slot counts (e.g., "3 slots left at 09:20"),
  or unverified prices.
- If live inventory is not explicitly indexed on a public page, set
  `availability_note` to clearly say: "Confirm live slot availability directly on the booking link."
- Always keep `live_inventory_verified` as `false` unless an exact real-time
  public tee sheet for that date explicitly displays the slots.
"""


def build_booking_options_agent(model_name: str) -> LlmAgent:
    """Create the parallel Booking Options & Green-Fee sub-agent."""
    return LlmAgent(
        name="BookingOptionsAgent",
        model=model_name,
        description=(
            "Finds publicly listed green fees, booking channels, advance booking "
            "windows, and direct reservation URLs without fabricating live slots."
        ),
        instruction=BOOKING_OPTIONS_INSTRUCTION,
        tools=[google_search],
        output_key="booking_options_raw",
    )
