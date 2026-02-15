from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Literal, TypedDict


McpScope = Literal["user", "project", "local", "skill-user", "skill-project"]


class RawClaudeCodeMcpServer(TypedDict, total=False):
    type: Literal["http", "sse", "stdio", "local", "remote", "builtin"]
    url: str
    command: str
    args: list[str]
    env: dict[str, str]
    headers: dict[str, str]
    oauth: dict[str, Any] | bool
    disabled: bool
    handler: str
    environment: dict[str, str]
    metadata: dict[str, Any]


class McpLocalConfig(TypedDict, total=False):
    type: Literal["local"]
    command: list[str]
    environment: dict[str, str]
    enabled: bool
    source: str
    metadata: dict[str, Any]


class McpRemoteConfig(TypedDict, total=False):
    type: Literal["remote"]
    url: str
    headers: dict[str, str]
    enabled: bool
    source: str
    metadata: dict[str, Any]


class McpBuiltinConfig(TypedDict, total=False):
    type: Literal["builtin"]
    handler: str
    enabled: bool
    source: str
    metadata: dict[str, Any]


McpServerConfig = McpLocalConfig | McpRemoteConfig | McpBuiltinConfig


@dataclass
class LoadedMcpServer:
    name: str
    scope: McpScope
    config: McpServerConfig
    path: str | None = None


@dataclass
class McpLoadResult:
    servers: dict[str, McpServerConfig]
    loaded_servers: list[LoadedMcpServer]
