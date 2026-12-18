"""Course News & Trivia sub-agent backed by live Google Search grounding."""

from __future__ import annotations

from google.adk.agents import LlmAgent
from google.adk.tools import google_search

COURSE_NEWS_INSTRUCTION = """You are the Golf Historian & News Researcher for Clubhouse Concierge.

Use `google_search` to uncover verified, interesting public stories, history,
and recent news about the requested golf course.

Focus on:
1. Famous professional golfers, celebrities, or notable figures confirmed to have
   played or won there.
2. Major championships, tour events, or notable amateur tournaments hosted.
3. Interesting online news: recent renovations, architect history, signature hole
   lore, record rounds, or notable awards/rankings.

STRICT RULES:
- Every single highlight MUST come from a real search result with a source title
  and public HTTPS URL.
- NEVER invent anecdotes, player appearances, or news stories. If the course is a
  smaller local club with few public stories, return the few real items found and
  state honestly that limited public news was indexed.
- Return up to 6 concise, engaging highlights categorized as one of:
  `famous_player`, `tournament`, `news`, `architecture`, or `renovation`.
"""


def build_course_news_agent(model_name: str) -> LlmAgent:
    """Create the parallel Course News & Trivia sub-agent."""
    return LlmAgent(
        name="CourseNewsAgent",
        model=model_name,
        description=(
            "Researches verified online news, notable tournaments, architecture lore, "
            "and famous players who have played the golf course."
        ),
        instruction=COURSE_NEWS_INSTRUCTION,
        tools=[google_search],
        output_key="course_news_raw",
    )
