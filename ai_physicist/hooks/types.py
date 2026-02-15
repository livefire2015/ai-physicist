"""Hook type definitions for the ai-physicist lifecycle system.

Mirrors oh-my-opencode's hook lifecycle:
- ToolBeforeHook: Called before tool execution (can block by raising)
- ToolAfterHook: Called after tool execution (can transform output)
- EventHook: Called on session lifecycle events
- MessageTransformHook: Transform messages before sending to LLM
"""

from __future__ import annotations

from typing import Any, Protocol


class ToolBeforeHook(Protocol):
    """Called before tool execution. Raise ValueError to block."""

    def __call__(self, tool_name: str, args: dict[str, Any], session_id: str) -> None: ...


class ToolAfterHook(Protocol):
    """Called after tool execution. Returns potentially modified output."""

    def __call__(self, tool_name: str, args: dict[str, Any], output: str, session_id: str) -> str: ...


class EventHook(Protocol):
    """Called on lifecycle events (session.idle, session.error, etc.)."""

    def __call__(self, event: dict[str, Any]) -> None: ...


class MessageTransformHook(Protocol):
    """Transform messages before sending to LLM."""

    def __call__(self, messages: list[dict[str, Any]], session_id: str) -> list[dict[str, Any]]: ...
