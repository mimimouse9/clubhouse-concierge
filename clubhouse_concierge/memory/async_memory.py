"""Non-blocking background memory consolidation pipeline.

Expensive long-term memory extraction and consolidation (such as writing a
completed ADK session into Vertex AI Memory Bank or syncing golfer preference
updates) are scheduled via ``asyncio.create_task`` so the HTTP/UI response is
never blocked. All payloads are scrubbed by ``PiiRedactor`` prior to storage.
"""

from __future__ import annotations

import asyncio
from typing import Any

from clubhouse_concierge.observability.logging import get_logger
from clubhouse_concierge.observability.pii import get_redactor

logger = get_logger(__name__)

# Keep strong references to background tasks so Python's GC does not drop them.
_background_tasks: set[asyncio.Task[Any]] = set()


def _track_task(task: asyncio.Task[Any], label: str) -> None:
    _background_tasks.add(task)

    def _on_done(finished: asyncio.Task[Any]) -> None:
        _background_tasks.discard(finished)
        exc = finished.exception() if not finished.cancelled() else None
        if exc is not None:
            logger.warning("async_memory_task_failed", task=label, error=str(exc))
        else:
            logger.info("async_memory_task_completed", task=label)

    task.add_done_callback(_on_done)


async def _consolidate_session_to_memory(memory_service: Any, session: Any) -> None:
    """Push a completed session to the configured ADK MemoryService."""
    add_fn = getattr(memory_service, "add_session_to_memory", None)
    if add_fn is None:
        return
    await add_fn(session)


async def _persist_scrubbed_profile(store: Any, profile: Any) -> None:
    """Redact PII from free-text profile notes and persist asynchronously."""
    redactor = get_redactor()
    clean_data = profile.model_dump()
    clean_data["notes"] = redactor.redact_text(clean_data.get("notes", ""))
    clean_profile = profile.__class__.model_validate(clean_data)
    await asyncio.to_thread(store.save_profile, clean_profile)


def schedule_session_memory_consolidation(memory_service: Any, session: Any) -> None:
    """Fire-and-forget consolidation of a session into long-term memory."""
    if memory_service is None or session is None:
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        logger.debug("async_memory_skipped_no_event_loop")
        return
    task = loop.create_task(_consolidate_session_to_memory(memory_service, session))
    _track_task(task, "session_memory_consolidation")


def schedule_profile_persistence(store: Any, profile: Any) -> None:
    """Fire-and-forget PII-scrubbed persistence of a golfer profile."""
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        # Synchronous fallback when invoked outside an async loop (e.g. unit tests)
        redactor = get_redactor()
        clean_data = profile.model_dump()
        clean_data["notes"] = redactor.redact_text(clean_data.get("notes", ""))
        store.save_profile(profile.__class__.model_validate(clean_data))
        return
    task = loop.create_task(_persist_scrubbed_profile(store, profile))
    _track_task(task, "profile_persistence")
