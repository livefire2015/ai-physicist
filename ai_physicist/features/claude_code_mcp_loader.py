from __future__ import annotations

import json
import os
from pathlib import Path
import re
from typing import Any

from ai_physicist.mcp.types import (
    LoadedMcpServer,
    McpLoadResult,
    McpScope,
    McpServerConfig,
    RawClaudeCodeMcpServer,
)
from ai_physicist.shared import log

_ENV_VAR_PATTERN = re.compile(r"\$\{([^}]+)\}|\$([A-Za-z_][A-Za-z0-9_]*)")


def _expand_env_value(value: str) -> str:
    def replacer(match: re.Match[str]) -> str:
        env_name = match.group(1) or match.group(2)
        return os.getenv(env_name, "")

    return _ENV_VAR_PATTERN.sub(replacer, value)


def _expand_env_in_object(payload: Any) -> Any:
    if isinstance(payload, str):
        return _expand_env_value(payload)
    if isinstance(payload, list):
        return [_expand_env_in_object(item) for item in payload]
    if isinstance(payload, dict):
        return {str(key): _expand_env_in_object(value) for key, value in payload.items()}
    return payload


def transform_mcp_server(name: str, server: RawClaudeCodeMcpServer) -> McpServerConfig:
    expanded = _expand_env_in_object(server)
    server_type = str(expanded.get("type") or "stdio").lower()

    if server_type in {"http", "sse"}:
        url = expanded.get("url")
        if not isinstance(url, str) or not url:
            raise ValueError(f'MCP server "{name}" requires url for type "{server_type}"')

        remote: McpServerConfig = {
            "type": "remote",
            "url": url,
            "enabled": True,
        }

        headers = expanded.get("headers")
        if isinstance(headers, dict) and headers:
            remote["headers"] = {str(key): str(value) for key, value in headers.items()}

        return remote

    if server_type == "remote":
        url = expanded.get("url")
        if not isinstance(url, str) or not url:
            raise ValueError(f'MCP server "{name}" requires url for remote type')

        remote: McpServerConfig = {
            "type": "remote",
            "url": url,
            "enabled": bool(expanded.get("enabled", True)),
        }
        headers = expanded.get("headers")
        if isinstance(headers, dict) and headers:
            remote["headers"] = {str(key): str(value) for key, value in headers.items()}
        return remote

    if server_type == "builtin":
        handler = expanded.get("handler")
        if not isinstance(handler, str) or not handler:
            raise ValueError(f'MCP server "{name}" requires handler for builtin type')
        builtin: McpServerConfig = {
            "type": "builtin",
            "handler": handler,
            "enabled": bool(expanded.get("enabled", True)),
        }
        metadata = expanded.get("metadata")
        if isinstance(metadata, dict):
            builtin["metadata"] = metadata
        return builtin

    command = expanded.get("command")
    if not isinstance(command, str) or not command:
        raise ValueError(f'MCP server "{name}" requires command for stdio/local type')

    args = expanded.get("args") if isinstance(expanded.get("args"), list) else []
    local: McpServerConfig = {
        "type": "local",
        "command": [command, *[str(item) for item in args]],
        "enabled": True,
    }

    env = expanded.get("env") or expanded.get("environment")
    if isinstance(env, dict) and env:
        local["environment"] = {str(key): str(value) for key, value in env.items()}

    return local


def get_mcp_config_paths(cwd: Path | None = None) -> list[tuple[Path, McpScope]]:
    current_dir = cwd or Path.cwd()
    return [
        (Path.home() / ".claude.json", "user"),
        (Path.home() / ".claude" / ".mcp.json", "user"),
        (current_dir / ".mcp.json", "project"),
        (current_dir / ".claude" / ".mcp.json", "local"),
    ]


def _load_mcp_config_file(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None

    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except Exception as error:  # noqa: BLE001
        log("[claude-mcp-loader] Failed to parse MCP config", {"path": str(path), "error": str(error)})
        return None

    if not isinstance(payload, dict):
        return None
    return payload


def load_mcp_configs(cwd: Path | None = None) -> McpLoadResult:
    servers: dict[str, McpServerConfig] = {}
    loaded_servers: list[LoadedMcpServer] = []

    for path, scope in get_mcp_config_paths(cwd):
        payload = _load_mcp_config_file(path)
        if payload is None:
            continue

        raw_servers = payload.get("mcpServers")
        if not isinstance(raw_servers, dict):
            continue

        for name, raw_config in raw_servers.items():
            if not isinstance(name, str) or not isinstance(raw_config, dict):
                continue

            if bool(raw_config.get("disabled")):
                servers.pop(name, None)
                loaded_servers = [loaded for loaded in loaded_servers if loaded.name != name]
                log("[claude-mcp-loader] Disabled MCP server", {"name": name, "path": str(path)})
                continue

            try:
                transformed = transform_mcp_server(name, raw_config)
            except Exception as error:  # noqa: BLE001
                log(
                    "[claude-mcp-loader] Failed to transform MCP server",
                    {"name": name, "path": str(path), "error": str(error)},
                )
                continue

            transformed["source"] = f"claude-{scope}"
            servers[name] = transformed
            loaded_servers = [loaded for loaded in loaded_servers if loaded.name != name]
            loaded_servers.append(LoadedMcpServer(name=name, scope=scope, config=transformed, path=str(path)))
            log("[claude-mcp-loader] Loaded MCP server", {"name": name, "scope": scope, "path": str(path)})

    return McpLoadResult(servers=servers, loaded_servers=loaded_servers)
