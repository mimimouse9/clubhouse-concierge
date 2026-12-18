"""Clubhouse Concierge — multi-agent travel golf planner built with Google ADK."""

from __future__ import annotations

__all__ = ["app", "root_agent"]


def __getattr__(name: str):
    """Lazy-export ``app`` and ``root_agent`` for ADK CLI discovery."""
    if name in {"app", "root_agent"}:
        from clubhouse_concierge import agent as agent_module

        return getattr(agent_module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
