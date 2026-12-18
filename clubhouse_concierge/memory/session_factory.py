"""Factory for ADK SessionService and MemoryService.

When ``VERTEX_AGENT_ENGINE_ID`` and a GCP project are configured (e.g., on
Cloud Run in ``us-east4``), this wires ``VertexAiSessionService`` and
``VertexAiMemoryBankService`` for fully managed persistent conversation state
and cross-session memory consolidation. Otherwise it falls back cleanly to
ADK's in-memory services for rapid local development and unit tests.
"""

from __future__ import annotations

from typing import Any

from clubhouse_concierge.config import Settings
from clubhouse_concierge.observability.logging import get_logger

logger = get_logger(__name__)


def build_session_and_memory_services(settings: Settings) -> tuple[Any, Any]:
    """Instantiate ``(session_service, memory_service)`` for the ADK Runner."""
    if settings.has_gcp_project and settings.vertex_agent_engine_id:
        try:  # pragma: no cover - requires live Vertex AI Agent Engine
            from google.adk.memory import VertexAiMemoryBankService
            from google.adk.sessions import VertexAiSessionService

            session_service = VertexAiSessionService(
                project=settings.google_cloud_project,
                location=settings.google_cloud_location,
                agent_engine_id=settings.vertex_agent_engine_id,
            )
            memory_service = VertexAiMemoryBankService(
                project=settings.google_cloud_project,
                location=settings.google_cloud_location,
                agent_engine_id=settings.vertex_agent_engine_id,
            )
            logger.info(
                "memory_services_initialized",
                backend="vertex_ai_agent_engine",
                location=settings.google_cloud_location,
            )
            return session_service, memory_service
        except Exception as exc:
            logger.warning(
                "vertex_memory_init_failed_falling_back",
                error=str(exc),
                fallback="in_memory",
            )

    from google.adk.memory import InMemoryMemoryService
    from google.adk.sessions import InMemorySessionService

    logger.info("memory_services_initialized", backend="in_memory")
    return InMemorySessionService(), InMemoryMemoryService()
