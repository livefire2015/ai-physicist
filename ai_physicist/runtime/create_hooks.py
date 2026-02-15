"""Three-tier hook factory — core, continuation, physics.

Replaces the original 3 inline hooks with the full factory system from
ai_physicist.hooks, while preserving the original tool-argument-guard
as a local hook (it depends on runtime-specific routing logic).
"""

from __future__ import annotations

from typing import Any

from ai_physicist.hooks.create_continuation_hooks import create_continuation_hooks
from ai_physicist.hooks.create_core_hooks import create_core_hooks
from ai_physicist.hooks.create_physics_hooks import create_physics_hooks
from ai_physicist.runtime.config_types import AiPhysicistConfig
from ai_physicist.shared import log, safe_create_hook

from .types import CreatedHooks, Managers


def create_hooks(config: AiPhysicistConfig, managers: Managers) -> CreatedHooks:
    disabled = {name.lower() for name in config.disabled_hooks}

    def is_enabled(name: str) -> bool:
        return name.lower() not in disabled

    safe = config.experimental.safe_hook_creation

    hooks = CreatedHooks()

    # --- Local hook: tool-argument-guard (runtime-specific routing logic) ---
    if is_enabled("tool-argument-guard"):
        hook = safe_create_hook(
            "tool-argument-guard",
            _create_tool_argument_guard,
            enabled=safe,
        )
        if hook:
            hooks.tool_before.append(hook)

    # --- Local hook: continuation-monitor (depends on managers.background_manager) ---
    if is_enabled("continuation-monitor"):
        def _create_continuation_monitor():
            def on_event(event: dict[str, Any]) -> None:
                if event.get("type") != "session.idle":
                    return
                session_id = str(event.get("session_id", ""))
                if not session_id:
                    return
                running = [
                    task
                    for task in managers.background_manager.get_tasks_by_parent_session(session_id)
                    if task.status == "running"
                ]
                if running:
                    log(
                        "[continuation-hook] Session idle with active background simulations",
                        {"session_id": session_id, "running": len(running)},
                    )
            return on_event

        hook = safe_create_hook("continuation-monitor", _create_continuation_monitor, enabled=safe)
        if hook:
            hooks.event_hooks.append(hook)

    # --- Tier 1: Core hooks (parameter bounds, result truncator, resource monitor) ---
    core = create_core_hooks(is_enabled, safe)
    hooks.tool_before.extend(core["tool_before"])
    hooks.tool_after.extend(core["tool_after"])
    hooks.event_hooks.extend(core["event_hooks"])

    # --- Tier 2: Continuation hooks (completion reminder, stop guard, background notify) ---
    continuation = create_continuation_hooks(is_enabled, safe)
    hooks.tool_before.extend(continuation["tool_before"])
    hooks.tool_after.extend(continuation["tool_after"])
    hooks.event_hooks.extend(continuation["event_hooks"])

    # --- Tier 3: Physics hooks (conservation, convergence, stability, units) ---
    physics = create_physics_hooks(is_enabled, safe)
    hooks.tool_before.extend(physics["tool_before"])
    hooks.tool_after.extend(physics["tool_after"])
    hooks.event_hooks.extend(physics["event_hooks"])

    log(
        "[create-hooks] hook system initialized",
        {
            "tool_before": len(hooks.tool_before),
            "tool_after": len(hooks.tool_after),
            "event_hooks": len(hooks.event_hooks),
        },
    )

    return hooks


def _create_tool_argument_guard():
    """Ensure run_simulation calls have required routing arguments."""
    def guard(tool_name: str, args: dict[str, Any], _session_id: str) -> None:
        if tool_name != "run_simulation":
            return
        has_session = bool(args.get("session_id"))
        has_category = bool(args.get("category"))
        has_agent = bool(args.get("subagent_type"))
        if not has_session and not (has_category or has_agent):
            raise ValueError("run_simulation requires category or subagent_type for new sessions")
        if args.get("run_in_background") is None:
            args["run_in_background"] = False
    return guard
