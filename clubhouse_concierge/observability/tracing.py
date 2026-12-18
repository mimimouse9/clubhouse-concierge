"""OpenTelemetry distributed tracing setup (Cloud Trace in GCP, no-op locally)."""

from __future__ import annotations

from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter

_configured = False


def configure_tracing(
    *,
    service_name: str = "clubhouse-concierge",
    enable_cloud_trace: bool = False,
    project_id: str = "",
    enable_console_export: bool = False,
) -> trace.Tracer:
    """Initialize the global OpenTelemetry TracerProvider once."""
    global _configured
    if not _configured:
        resource = Resource.create({"service.name": service_name})
        provider = TracerProvider(resource=resource)

        if enable_cloud_trace and project_id:  # pragma: no cover - requires live GCP
            try:
                from opentelemetry.exporter.cloud_trace import CloudTraceSpanExporter

                exporter = CloudTraceSpanExporter(project_id=project_id)
                provider.add_span_processor(BatchSpanProcessor(exporter))
            except Exception:
                # Never block app startup if trace exporter lacks credentials locally
                pass
        elif enable_console_export:
            provider.add_span_processor(BatchSpanProcessor(ConsoleSpanExporter()))

        trace.set_tracer_provider(provider)
        _configured = True

    return trace.get_tracer(service_name)


def get_tracer(name: str = "clubhouse-concierge") -> trace.Tracer:
    """Return an OpenTelemetry tracer."""
    return trace.get_tracer(name)


def current_trace_id_hex() -> str:
    """Return the active 32-char hex OpenTelemetry trace ID, if any."""
    span = trace.get_current_span()
    ctx = span.get_span_context() if span else None
    if ctx and ctx.is_valid:
        return format(ctx.trace_id, "032x")
    return ""
