from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from ai_physicist.features.claude_code_mcp_loader import transform_mcp_server
from ai_physicist.mcp.types import McpServerConfig
from ai_physicist.shared import log

from .config_types import (
    AgentOverrideConfig,
    AiPhysicistConfig,
    BackgroundTaskConfig,
    DEFAULT_CATEGORIES,
    ExperimentalConfig,
    McpCompatibilityConfig,
    SimulationCategoryConfig,
)


def _deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    result = dict(base)
    for key, value in override.items():
        base_value = result.get(key)
        if isinstance(base_value, dict) and isinstance(value, dict):
            result[key] = _deep_merge(base_value, value)
        elif isinstance(base_value, list) and isinstance(value, list):
            result[key] = list(dict.fromkeys([*base_value, *value]))
        else:
            result[key] = value
    return result


def _read_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        with path.open("r", encoding="utf-8") as handle:
            payload = json.load(handle)
        if not isinstance(payload, dict):
            raise ValueError("Config root must be a JSON object")
        return payload
    except Exception as error:  # noqa: BLE001
        log("[plugin-config] Failed to load config", {"path": str(path), "error": str(error)})
        return None


def _map_categories(raw: dict[str, Any] | None) -> dict[str, SimulationCategoryConfig]:
    result = {name: SimulationCategoryConfig(**asdict(value)) for name, value in DEFAULT_CATEGORIES.items()}
    if not raw:
        return result
    for name, config in raw.items():
        if not isinstance(config, dict):
            continue
        base = asdict(result.get(name, SimulationCategoryConfig()))
        merged = _deep_merge(base, config)
        result[name] = SimulationCategoryConfig(**merged)
    return result


def _map_agents(raw: dict[str, Any] | None) -> dict[str, AgentOverrideConfig]:
    if not raw:
        return {}
    mapped: dict[str, AgentOverrideConfig] = {}
    for name, override in raw.items():
        if not isinstance(override, dict):
            continue
        mapped[name] = AgentOverrideConfig(
            model=override.get("model"),
            variant=override.get("variant"),
            prompt_append=override.get("prompt_append"),
        )
    return mapped


def _normalize_mcp_server(name: str, server: dict[str, Any]) -> McpServerConfig:
    server_type = str(server.get("type") or "").lower()

    if server_type in {"builtin", "local", "remote"}:
        normalized: McpServerConfig = {
            "type": server_type,
            "enabled": bool(server.get("enabled", True)),
        }

        if server_type == "builtin":
            handler = server.get("handler")
            if not isinstance(handler, str) or not handler:
                raise ValueError(f'MCP server "{name}" requires handler for builtin type')
            normalized["handler"] = handler

        if server_type == "local":
            command = server.get("command")
            if isinstance(command, str):
                args = server.get("args") if isinstance(server.get("args"), list) else []
                normalized["command"] = [command, *[str(item) for item in args]]
            elif isinstance(command, list):
                normalized["command"] = [str(item) for item in command]
            else:
                raise ValueError(f'MCP server "{name}" requires command for local type')

            environment = server.get("environment") or server.get("env")
            if isinstance(environment, dict):
                normalized["environment"] = {str(key): str(value) for key, value in environment.items()}

        if server_type == "remote":
            url = server.get("url")
            if not isinstance(url, str) or not url:
                raise ValueError(f'MCP server "{name}" requires url for remote type')
            normalized["url"] = url

            headers = server.get("headers")
            if isinstance(headers, dict):
                normalized["headers"] = {str(key): str(value) for key, value in headers.items()}

        metadata = server.get("metadata")
        if isinstance(metadata, dict):
            normalized["metadata"] = metadata

        return normalized

    return transform_mcp_server(name, server)


def _map_mcp_servers(raw: dict[str, Any] | None) -> dict[str, McpServerConfig]:
    if not raw:
        return {}

    mapped: dict[str, McpServerConfig] = {}
    for name, server in raw.items():
        if not isinstance(name, str) or not isinstance(server, dict):
            continue

        if bool(server.get("disabled")):
            continue

        try:
            normalized = _normalize_mcp_server(name, server)
        except Exception as error:  # noqa: BLE001
            log("[plugin-config] Invalid MCP server config", {"name": name, "error": str(error)})
            continue

        normalized.setdefault("source", "config")
        mapped[name] = normalized

    return mapped


def load_plugin_config(directory: Path) -> AiPhysicistConfig:
    user_path = Path.home() / ".ai-physicist" / "config.json"
    project_path = directory / ".ai-physicist" / "config.json"

    user_config = _read_json(user_path) or {}
    project_config = _read_json(project_path) or {}
    merged = _deep_merge(user_config, project_config)

    categories = _map_categories(merged.get("categories"))
    agents = _map_agents(merged.get("agents"))
    mcp_servers = _map_mcp_servers(merged.get("mcp") if isinstance(merged.get("mcp"), dict) else None)

    experimental_payload = merged.get("experimental") if isinstance(merged.get("experimental"), dict) else {}
    background_payload = merged.get("background_task") if isinstance(merged.get("background_task"), dict) else {}
    mcp_payload = merged.get("mcp_compat") if isinstance(merged.get("mcp_compat"), dict) else {}

    claude_code_payload = merged.get("claude_code") if isinstance(merged.get("claude_code"), dict) else {}
    claude_code_mcp_toggle = claude_code_payload.get("mcp", True)
    if not isinstance(claude_code_mcp_toggle, bool):
        claude_code_mcp_toggle = True

    config = AiPhysicistConfig(
        system_default_model=merged.get("system_default_model") or "openai/gpt-5.2",
        disabled_hooks=list(merged.get("disabled_hooks", [])),
        disabled_agents=list(merged.get("disabled_agents", [])),
        disabled_tools=list(merged.get("disabled_tools", [])),
        disabled_skills=list(merged.get("disabled_skills", [])),
        disabled_mcps=list(merged.get("disabled_mcps", [])),
        default_solver_mcp=merged.get("default_solver_mcp") or "solver_core",
        categories=categories,
        agents=agents,
        mcp_servers=mcp_servers,
        mcp_compat=McpCompatibilityConfig(
            claude_code_loader=bool(mcp_payload.get("claude_code_loader", claude_code_mcp_toggle)),
            skill_loader=bool(mcp_payload.get("skill_loader", True)),
        ),
        experimental=ExperimentalConfig(
            safe_hook_creation=experimental_payload.get("safe_hook_creation", True),
            task_system=experimental_payload.get("task_system", True),
        ),
        background_task=BackgroundTaskConfig(
            max_parallel_per_key=background_payload.get("max_parallel_per_key", 2),
        ),
    )

    log(
        "[plugin-config] Loaded merged configuration",
        {
            "user_path": str(user_path),
            "project_path": str(project_path),
            "category_count": len(config.categories),
            "agent_override_count": len(config.agents),
            "mcp_server_count": len(config.mcp_servers),
        },
    )
    return config
