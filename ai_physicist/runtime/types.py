from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Any, Callable

from ai_physicist.agents import AgentConfig
from ai_physicist.features import BackgroundManager, SessionStore, SolverMcpManager
from ai_physicist.features.solver_mcp_manager import SolverMcpServerContext
from ai_physicist.features.solver_skill_loader import LoadedSkillSolverConfig
from ai_physicist.mcp.types import LoadedMcpServer
from ai_physicist.runtime.config_types import AiPhysicistConfig
from ai_physicist.shared.llm_client import LLMClient

if TYPE_CHECKING:
    from ai_physicist.tools.delegate_simulation import DelegateSimulationTool


ToolHandler = Callable[[dict[str, Any], str], str]
ToolBeforeHook = Callable[[str, dict[str, Any], str], None]
ToolAfterHook = Callable[[str, dict[str, Any], str, str], str]
EventHook = Callable[[dict[str, Any]], None]


@dataclass
class Managers:
    session_store: SessionStore
    background_manager: BackgroundManager
    solver_mcp_manager: SolverMcpManager
    solver_mcp_servers: dict[str, SolverMcpServerContext]
    config_handler: Callable[[dict[str, Any]], None]
    llm_client: LLMClient = field(default_factory=LLMClient)
    loaded_external_mcp: list[LoadedMcpServer] = field(default_factory=list)
    loaded_skill_mcp: list[LoadedSkillSolverConfig] = field(default_factory=list)


@dataclass
class CreatedTools:
    filtered_tools: dict[str, ToolHandler]
    delegate_tool: DelegateSimulationTool | None = None


@dataclass
class CreatedHooks:
    tool_before: list[ToolBeforeHook] = field(default_factory=list)
    tool_after: list[ToolAfterHook] = field(default_factory=list)
    event_hooks: list[EventHook] = field(default_factory=list)


@dataclass
class RuntimeContext:
    directory: Path
    available_models: frozenset[str]
    connected_providers: tuple[str, ...]


@dataclass
class RuntimeBundle:
    context: RuntimeContext
    config: AiPhysicistConfig
    agents: dict[str, AgentConfig]
    managers: Managers
    tools: CreatedTools
    hooks: CreatedHooks
