"""Continuation hook factory — multi-step plan orchestration.

Tier 2 of the three-tier hook system. Handles plan continuation (Laplace
boulder analog), stop guards, and background task notifications.
"""

from __future__ import annotations

import time
from typing import Any

from ai_physicist.shared.logger import log
from ai_physicist.shared.safe_create_hook import safe_create_hook


def create_continuation_hooks(
    is_hook_enabled: Any,
    safe_hook_enabled: bool,
) -> dict[str, Any]:
    """Create continuation hooks for multi-step plan management."""
    hooks: dict[str, Any] = {
        "tool_before": [],
        "tool_after": [],
        "event_hooks": [],
    }

    # --- Simulation Completion Reminder (ToolAfter) ---
    if is_hook_enabled("simulation-completion-reminder"):
        hook = safe_create_hook(
            "simulation-completion-reminder",
            _create_completion_reminder,
            enabled=safe_hook_enabled,
        )
        if hook:
            hooks["tool_after"].append(hook)

    # --- Stop Continuation Guard (Event) ---
    if is_hook_enabled("stop-continuation-guard"):
        hook = safe_create_hook(
            "stop-continuation-guard",
            _create_stop_continuation_guard,
            enabled=safe_hook_enabled,
        )
        if hook:
            hooks["event_hooks"].append(hook)

    # --- Background Notification (ToolAfter) ---
    if is_hook_enabled("background-notification"):
        hook = safe_create_hook(
            "background-notification",
            _create_background_notification,
            enabled=safe_hook_enabled,
        )
        if hook:
            hooks["tool_after"].append(hook)

    return hooks


def _create_completion_reminder():
    """Append verification reminder after synchronous simulation runs."""
    reminded_sessions: set[str] = set()

    def remind(tool_name: str, args: dict[str, Any], output: str, session_id: str) -> str:
        if tool_name != "run_simulation":
            return output
        if args.get("run_in_background"):
            return output
        if session_id in reminded_sessions:
            return output

        reminded_sessions.add(session_id)
        return (
            f"{output}\n\n"
            "<verification-reminder>\n"
            "MANDATORY: Before reporting results, verify:\n"
            "1. Conservation laws satisfied (energy_drift, mass_drift < 1%)\n"
            "2. Convergence achieved (check convergence_history)\n"
            "3. Physical plausibility (metrics within expected ranges)\n"
            "</verification-reminder>"
        )

    return remind


def _create_stop_continuation_guard():
    """Prevent infinite simulation continuation loops."""
    session_continuation_count: dict[str, int] = {}
    MAX_CONTINUATIONS = 10

    def guard(event: dict[str, Any]) -> None:
        event_type = event.get("type")
        session_id = event.get("session_id", "")

        if event_type == "session.idle":
            count = session_continuation_count.get(session_id, 0)
            if count >= MAX_CONTINUATIONS:
                log(
                    "[stop-continuation-guard] max continuations reached",
                    {"session_id": session_id, "count": count},
                )
                event["blocked"] = True
                return
            session_continuation_count[session_id] = count + 1

        if event_type == "session.deleted":
            session_continuation_count.pop(session_id, None)

    return guard


def _create_background_notification():
    """Format background task completion notifications."""

    def notify(tool_name: str, args: dict[str, Any], output: str, session_id: str) -> str:
        if tool_name != "background_output":
            return output
        if "completed" in output.lower():
            return f"{output}\n\n<background-complete>Background simulation finished. Review results above.</background-complete>"
        return output

    return notify
