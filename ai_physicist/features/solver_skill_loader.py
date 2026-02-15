from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
import re
from typing import Any

import yaml

from ai_physicist.mcp.types import McpServerConfig
from ai_physicist.shared import log

from .claude_code_mcp_loader import transform_mcp_server

_FRONTMATTER_PATTERN = re.compile(r"^---\r?\n([\s\S]*?)\r?\n---")


@dataclass
class LoadedSkillSolverConfig:
    name: str
    path: str
    scope: str
    mcp_config: dict[str, McpServerConfig]


@dataclass
class SkillMcpLoadResult:
    servers: dict[str, McpServerConfig]
    loaded_skills: list[LoadedSkillSolverConfig]


def _parse_skill_mcp_from_frontmatter(content: str) -> dict[str, Any] | None:
    match = _FRONTMATTER_PATTERN.match(content)
    if not match:
        return None

    try:
        frontmatter = yaml.safe_load(match.group(1))
    except Exception:  # noqa: BLE001
        return None

    if not isinstance(frontmatter, dict):
        return None

    mcp = frontmatter.get("mcp")
    if not isinstance(mcp, dict):
        return None
    return mcp


def _load_mcp_json_from_skill_dir(skill_dir: Path) -> dict[str, Any] | None:
    mcp_json_path = skill_dir / "mcp.json"
    if not mcp_json_path.exists():
        return None

    try:
        payload = json.loads(mcp_json_path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        return None

    if not isinstance(payload, dict):
        return None

    mcp_servers = payload.get("mcpServers")
    if isinstance(mcp_servers, dict):
        return mcp_servers

    # Allow direct map shape where each key is a server object.
    if payload and all(isinstance(value, dict) for value in payload.values()):
        return payload

    return None


def _normalize_skill_server(name: str, raw_server: dict[str, Any]) -> McpServerConfig:
    server_type = str(raw_server.get("type") or "").lower()

    if server_type in {"local", "remote", "builtin"}:
        normalized: McpServerConfig = {
            **raw_server,
            "type": server_type,
            "enabled": bool(raw_server.get("enabled", True)),
        }

        if server_type == "local":
            command = raw_server.get("command")
            if isinstance(command, str):
                args = raw_server.get("args") if isinstance(raw_server.get("args"), list) else []
                normalized["command"] = [command, *[str(item) for item in args]]
            elif isinstance(command, list):
                normalized["command"] = [str(item) for item in command]
            else:
                raise ValueError(f'Skill MCP server "{name}" requires command for local type')

            env = raw_server.get("environment") or raw_server.get("env")
            if isinstance(env, dict):
                normalized["environment"] = {str(key): str(value) for key, value in env.items()}

        if server_type == "remote":
            url = raw_server.get("url")
            if not isinstance(url, str) or not url:
                raise ValueError(f'Skill MCP server "{name}" requires url for remote type')
            normalized["url"] = url
            headers = raw_server.get("headers")
            if isinstance(headers, dict):
                normalized["headers"] = {str(key): str(value) for key, value in headers.items()}

        if server_type == "builtin":
            handler = raw_server.get("handler")
            if not isinstance(handler, str) or not handler:
                raise ValueError(f'Skill MCP server "{name}" requires handler for builtin type')
            normalized["handler"] = handler

        return normalized

    transformed = transform_mcp_server(name, raw_server)
    transformed["enabled"] = bool(raw_server.get("enabled", True))
    return transformed


def _resolve_skill_md_path(path: Path) -> Path | None:
    if path.is_file() and path.suffix.lower() == ".md":
        return path

    if not path.is_dir():
        return None

    direct = path / "SKILL.md"
    if direct.exists():
        return direct

    named = path / f"{path.name}.md"
    if named.exists():
        return named

    return None


def _load_skill_mcp(skill_path: Path, scope: str) -> LoadedSkillSolverConfig | None:
    try:
        content = skill_path.read_text(encoding="utf-8")
    except Exception:  # noqa: BLE001
        return None

    frontmatter_mcp = _parse_skill_mcp_from_frontmatter(content)
    mcp_json_mcp = _load_mcp_json_from_skill_dir(skill_path.parent)
    selected = mcp_json_mcp or frontmatter_mcp

    if not isinstance(selected, dict) or not selected:
        return None

    mcp_config: dict[str, McpServerConfig] = {}
    for server_name, raw_server in selected.items():
        if not isinstance(server_name, str) or not isinstance(raw_server, dict):
            continue

        if bool(raw_server.get("disabled")):
            mcp_config[server_name] = {
                "type": "builtin",
                "handler": "disabled",
                "enabled": False,
            }
            continue

        try:
            normalized = _normalize_skill_server(server_name, raw_server)
        except Exception as error:  # noqa: BLE001
            log(
                "[skill-mcp-loader] Failed to normalize skill MCP server",
                {"skill": skill_path.name, "server": server_name, "error": str(error)},
            )
            continue

        normalized["source"] = scope
        mcp_config[server_name] = normalized

    if not mcp_config:
        return None

    return LoadedSkillSolverConfig(
        name=skill_path.parent.name,
        path=str(skill_path),
        scope=scope,
        mcp_config=mcp_config,
    )


def _discover_skills(skills_dir: Path, scope: str) -> list[LoadedSkillSolverConfig]:
    if not skills_dir.exists() or not skills_dir.is_dir():
        return []

    loaded: list[LoadedSkillSolverConfig] = []
    for entry in sorted(skills_dir.iterdir(), key=lambda item: item.name):
        if entry.name.startswith("."):
            continue

        skill_md_path = _resolve_skill_md_path(entry)
        if skill_md_path is None:
            continue

        skill_mcp = _load_skill_mcp(skill_md_path, scope)
        if skill_mcp is None:
            continue

        loaded.append(skill_mcp)

    return loaded


def load_skill_mcp_configs(project_dir: Path, extra_skill_dirs: list[Path] | None = None) -> SkillMcpLoadResult:
    roots: list[tuple[Path, str]] = [
        (Path.home() / ".ai-physicist" / "skills", "skill-user"),
        (project_dir / ".ai-physicist" / "skills", "skill-project"),
    ]

    for extra in extra_skill_dirs or []:
        roots.append((extra, "skill-project"))

    loaded_skills: list[LoadedSkillSolverConfig] = []
    for path, scope in roots:
        loaded_skills.extend(_discover_skills(path, scope))

    merged_servers: dict[str, McpServerConfig] = {}
    for skill in loaded_skills:
        for server_name, server_config in skill.mcp_config.items():
            if not bool(server_config.get("enabled", True)):
                merged_servers.pop(server_name, None)
                continue
            merged_servers[server_name] = server_config

    return SkillMcpLoadResult(servers=merged_servers, loaded_skills=loaded_skills)
