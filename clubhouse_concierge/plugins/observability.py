"""ADK observability plugin: Intent vs. Outcome logging, OTel spans, UI trace feed.

Captures every agent invocation and tool execution with:
- Structured JSON logs (PII-scrubbed automatically by structlog processor)
- Explicit **intent** before a tool runs (``before_tool_callback``)
- Explicit **outcome** after a tool completes (``after_tool_callback``) or fails
  (``on_tool_error_callback``)
- OpenTelemetry trace IDs linking spans end to end
- An in-memory ring buffer keyed by ``trace_id`` so the React UI's collapsible
  Agent Trace drawer can render live execution details without polling logs.
"""

from __future__ import annotations

import threading
import time
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from typing import Any

from clubhouse_concierge.observability.logging import get_logger
from clubhouse_concierge.observability.pii import get_redactor
from clubhouse_concierge.observability.tracing import current_trace_id_hex, get_tracer
from clubhouse_concierge.schemas import TraceEvent

logger = get_logger(__name__)


class TraceBuffer:
    """Thread-safe bounded store of recent ``TraceEvent`` objects per trace ID."""

    def __init__(self, max_traces: int = 100) -> None:
        self._lock = threading.Lock()
        self._max_traces = max_traces
        self._events: dict[str, list[TraceEvent]] = defaultdict(list)
        self._order: list[str] = []

    def record(self, event: TraceEvent) -> None:
        with self._lock:
            if event.trace_id not in self._events:
                self._order.append(event.trace_id)
                while len(self._order) > self._max_traces:
                    oldest = self._order.pop(0)
                    self._events.pop(oldest, None)
            self._events[event.trace_id].append(event)

    def get(self, trace_id: str) -> list[TraceEvent]:
        with self._lock:
            return list(self._events.get(trace_id, []))


trace_buffer = TraceBuffer()


def _utc_now_iso() -> str:
    return datetime.now(UTC).isoformat()


def _summarize_outcome(result: Any) -> tuple[str, str]:
    """Derive ``(status, short_summary)`` from a tool return payload."""
    if isinstance(result, dict):
        if result.get("status") == "error":
            return "error", str(result.get("message", "Tool returned an error"))[:180]
        if result.get("status") == "confirmed_calendar_hold":
            return "ok", f"Created hold {result.get('hold_id', '')}".strip()
        if "distance_km" in result:
            return (
                "ok",
                f"Route resolved: {result.get('distance_km')} km, {result.get('duration_minutes')} min",
            )
        if "data_mode" in result:
            return "ok", f"Weather mode={result.get('data_mode')}"
        return "ok", f"Returned keys: {', '.join(list(result.keys())[:5])}"
    return "ok", str(result)[:180]


def build_observability_plugin() -> Any:
    """Construct the ADK ``BasePlugin`` capturing intent vs. outcome & traces."""
    from google.adk.plugins.base_plugin import BasePlugin

    tracer = get_tracer("clubhouse-concierge.plugin")
    redactor = get_redactor()

    class ObservabilityPlugin(BasePlugin):
        """Records structured intent/outcome logs and UI trace events."""

        def __init__(self) -> None:
            super().__init__(name="clubhouse_observability")
            self._tool_starts: dict[str, float] = {}
            self._agent_starts: dict[str, float] = {}

        def _trace_id(self, context: Any) -> str:
            state = getattr(context, "state", None)
            if state is not None and "trace_id" in state:
                return str(state["trace_id"])
            otel_id = current_trace_id_hex()
            if otel_id:
                return otel_id
            return str(getattr(context, "invocation_id", "local-trace"))

        async def before_agent_callback(
            self,
            *,
            agent: Any,
            callback_context: Any,
        ) -> Any | None:
            agent_name = getattr(agent, "name", "agent")
            model_name = str(getattr(agent, "model", ""))
            tid = self._trace_id(callback_context)
            self._agent_starts[f"{tid}:{agent_name}"] = time.perf_counter()

            logger.info(
                "agent_invocation_started",
                trace_id=tid,
                agent=agent_name,
                model=model_name,
            )
            trace_buffer.record(
                TraceEvent(
                    timestamp=_utc_now_iso(),
                    trace_id=tid,
                    phase="agent_start",
                    actor=agent_name,
                    model=model_name,
                    summary=f"Started {agent_name}",
                    status="pending",
                )
            )
            return None

        async def after_agent_callback(
            self,
            *,
            agent: Any,
            callback_context: Any,
        ) -> Any | None:
            agent_name = getattr(agent, "name", "agent")
            model_name = str(getattr(agent, "model", ""))
            tid = self._trace_id(callback_context)
            started = self._agent_starts.pop(f"{tid}:{agent_name}", None)
            duration_ms = int((time.perf_counter() - started) * 1000) if started else None

            logger.info(
                "agent_invocation_completed",
                trace_id=tid,
                agent=agent_name,
                model=model_name,
                duration_ms=duration_ms,
            )
            trace_buffer.record(
                TraceEvent(
                    timestamp=_utc_now_iso(),
                    trace_id=tid,
                    phase="agent_end",
                    actor=agent_name,
                    model=model_name,
                    summary=f"Completed {agent_name}",
                    status="ok",
                    duration_ms=duration_ms,
                )
            )
            return None

        async def before_tool_callback(
            self,
            *,
            tool: Any,
            tool_args: dict[str, Any],
            tool_context: Any,
        ) -> dict[str, Any] | None:
            tool_name = getattr(tool, "name", "tool")
            agent_name = getattr(tool_context, "agent_name", "agent")
            tid = self._trace_id(tool_context)
            call_id = getattr(tool_context, "function_call_id", None) or uuid.uuid4().hex[:12]
            key = f"{tid}:{tool_name}:{call_id}"
            self._tool_starts[f"{tid}:{agent_name}:{tool_name}:{call_id}"] = time.perf_counter()
            safe_args = redactor.redact_payload(tool_args)

            with tracer.start_as_current_span(f"tool.intent.{tool_name}") as span:
                span.set_attribute("agent.name", agent_name)
                span.set_attribute("tool.name", tool_name)
                span.set_attribute("event.kind", "intent")

            logger.info(
                "tool_intent",
                trace_id=tid,
                invocation_key=key,
                agent=agent_name,
                tool=tool_name,
                intended_args=safe_args,
            )
            trace_buffer.record(
                TraceEvent(
                    timestamp=_utc_now_iso(),
                    trace_id=tid,
                    phase="tool_intent",
                    actor=f"{agent_name} -> {tool_name}",
                    summary=f"Intends to call {tool_name}",
                    status="pending",
                    metadata={"args": safe_args},
                )
            )
            return None

        async def after_tool_callback(
            self,
            *,
            tool: Any,
            tool_args: dict[str, Any],
            tool_context: Any,
            result: Any,
        ) -> Any | None:
            tool_name = getattr(tool, "name", "tool")
            agent_name = getattr(tool_context, "agent_name", "agent")
            tid = self._trace_id(tool_context)
            call_id = getattr(tool_context, "function_call_id", None) or ""
            started = self._tool_starts.pop(f"{tid}:{agent_name}:{tool_name}:{call_id}", None)
            duration_ms = int((time.perf_counter() - started) * 1000) if started else None

            status, summary = _summarize_outcome(result)
            safe_args = redactor.redact_payload(tool_args)

            with tracer.start_as_current_span(f"tool.outcome.{tool_name}") as span:
                span.set_attribute("agent.name", agent_name)
                span.set_attribute("tool.name", tool_name)
                span.set_attribute("tool.status", status)
                if duration_ms is not None:
                    span.set_attribute("tool.duration_ms", duration_ms)

            logger.info(
                "tool_outcome",
                trace_id=tid,
                agent=agent_name,
                tool=tool_name,
                intended_args=safe_args,
                outcome_status=status,
                outcome_summary=summary,
                duration_ms=duration_ms,
            )
            trace_buffer.record(
                TraceEvent(
                    timestamp=_utc_now_iso(),
                    trace_id=tid,
                    phase="tool_outcome",
                    actor=f"{agent_name} -> {tool_name}",
                    summary=summary,
                    status="error" if status == "error" else "ok",
                    duration_ms=duration_ms,
                )
            )
            return None

        async def on_tool_error_callback(
            self,
            *,
            tool: Any,
            tool_args: dict[str, Any],
            tool_context: Any,
            error: Exception,
        ) -> dict[str, Any] | None:
            tool_name = getattr(tool, "name", "tool")
            agent_name = getattr(tool_context, "agent_name", "agent")
            tid = self._trace_id(tool_context)
            self._tool_starts.pop(f"{tid}:{tool_name}", None)

            logger.error(
                "tool_execution_exception",
                trace_id=tid,
                agent=agent_name,
                tool=tool_name,
                error=str(error),
            )
            trace_buffer.record(
                TraceEvent(
                    timestamp=_utc_now_iso(),
                    trace_id=tid,
                    phase="tool_outcome",
                    actor=f"{agent_name} -> {tool_name}",
                    summary=f"Exception: {error}",
                    status="error",
                )
            )
            return {
                "status": "error",
                "error_code": "tool_unexpected_exception",
                "message": f"Tool '{tool_name}' encountered an unexpected error.",
                "recovery_guidance": (
                    "Do not fabricate data. Inform the user this lookup is temporarily "
                    "unavailable and continue assembling the remaining dossier sections."
                ),
                "retryable": True,
            }

    return ObservabilityPlugin()
