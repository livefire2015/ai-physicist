"""Core hook factory — fundamental simulation lifecycle hooks.

Tier 1 of the three-tier hook system (core, continuation, physics).
"""

from __future__ import annotations

import json
import time
from typing import Any

from ai_physicist.shared.logger import log
from ai_physicist.shared.safe_create_hook import safe_create_hook


def create_core_hooks(
    is_hook_enabled: Any,
    safe_hook_enabled: bool,
) -> dict[str, Any]:
    """Create core hooks: resource monitor, parameter bounds guard, result truncator."""
    hooks: dict[str, Any] = {
        "tool_before": [],
        "tool_after": [],
        "event_hooks": [],
    }

    # --- Parameter Bounds Guard (ToolBefore) ---
    if is_hook_enabled("parameter-bounds-guard"):
        hook = safe_create_hook(
            "parameter-bounds-guard",
            _create_parameter_bounds_guard,
            enabled=safe_hook_enabled,
        )
        if hook:
            hooks["tool_before"].append(hook)

    # --- Result Truncator (ToolAfter) ---
    if is_hook_enabled("result-truncator"):
        hook = safe_create_hook(
            "result-truncator",
            _create_result_truncator,
            enabled=safe_hook_enabled,
        )
        if hook:
            hooks["tool_after"].append(hook)

    # --- Resource Monitor (ToolAfter) ---
    if is_hook_enabled("resource-monitor"):
        hook = safe_create_hook(
            "resource-monitor",
            _create_resource_monitor,
            enabled=safe_hook_enabled,
        )
        if hook:
            hooks["tool_after"].append(hook)

    return hooks


def _create_parameter_bounds_guard():
    """Block simulation runs with clearly invalid parameters."""
    from ai_physicist.schemas.base import SimulationSchema
    from ai_physicist.schemas.validation import ParameterBoundsChecker

    checker = ParameterBoundsChecker()

    def guard(tool_name: str, args: dict[str, Any], session_id: str) -> None:
        if tool_name not in ("run_simulation", "define_simulation"):
            return

        schema_raw = args.get("schema")
        if not isinstance(schema_raw, (dict, str)):
            return

        try:
            if isinstance(schema_raw, str):
                schema_raw = json.loads(schema_raw)
            schema = SimulationSchema.model_validate(schema_raw)
        except Exception:
            return  # Let the tool handler deal with parse errors

        issues = checker.check(schema)
        if issues:
            issue_list = "; ".join(issues)
            raise ValueError(f"Parameter bounds violation: {issue_list}")

    return guard


def _create_result_truncator():
    """Truncate tool output exceeding 16K characters."""
    MAX_CHARS = 16384

    def truncate(tool_name: str, args: dict[str, Any], output: str, session_id: str) -> str:
        if len(output) <= MAX_CHARS:
            return output
        truncated = output[:MAX_CHARS]
        log("[result-truncator] output truncated", {"tool": tool_name, "original": len(output)})
        return f"{truncated}\n\n... [OUTPUT TRUNCATED: {len(output)} chars → {MAX_CHARS} chars]"

    return truncate


def _create_resource_monitor():
    """Track simulation execution time and warn on slow runs."""
    session_start_times: dict[str, float] = {}
    SLOW_THRESHOLD = 30.0  # seconds

    def monitor(tool_name: str, args: dict[str, Any], output: str, session_id: str) -> str:
        if tool_name != "run_simulation":
            return output

        now = time.time()
        key = f"{session_id}:{tool_name}"
        start = session_start_times.pop(key, now)
        elapsed = now - start

        if elapsed > SLOW_THRESHOLD:
            output += (
                f"\n\n<resource-warning>"
                f"\nSimulation took {elapsed:.1f}s (threshold: {SLOW_THRESHOLD}s)."
                f"\nConsider: smaller grid, fewer time steps, or a more efficient solver."
                f"\n</resource-warning>"
            )

        return output

    return monitor
