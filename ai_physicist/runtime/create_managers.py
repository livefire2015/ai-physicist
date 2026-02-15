from __future__ import annotations

from pathlib import Path
from typing import Any

from ai_physicist.agents import AgentConfig
from ai_physicist.features import BackgroundManager, SessionStore, SolverMcpManager
from ai_physicist.features.claude_code_mcp_loader import load_mcp_configs
from ai_physicist.features.solver_mcp_manager import SolverMcpServerContext
from ai_physicist.features.solver_skill_loader import LoadedSkillSolverConfig, load_skill_mcp_configs
from ai_physicist.mcp import create_builtin_solver_mcps
from ai_physicist.mcp.types import LoadedMcpServer, McpServerConfig
from ai_physicist.runtime.config_types import AiPhysicistConfig
from ai_physicist.runtime.plugin_state import ModelCacheState
from ai_physicist.shared import log

from .types import Managers


def _build_solver_mcp_layers(
    config: AiPhysicistConfig,
    directory: Path,
) -> tuple[
    dict[str, SolverMcpServerContext],
    list[LoadedMcpServer],
    list[LoadedSkillSolverConfig],
]:
    builtin_servers = create_builtin_solver_mcps(config.disabled_mcps)
    claude_result = load_mcp_configs(directory) if config.mcp_compat.claude_code_loader else None
    skill_result = load_skill_mcp_configs(directory) if config.mcp_compat.skill_loader else None

    merged: dict[str, McpServerConfig] = {
        **builtin_servers,
        **config.mcp_servers,
        **(claude_result.servers if claude_result else {}),
        **(skill_result.servers if skill_result else {}),
    }

    disabled = {name.lower() for name in config.disabled_mcps}
    merged = {name: server for name, server in merged.items() if name.lower() not in disabled}

    skill_name_lookup: dict[str, str] = {}
    if skill_result is not None:
        for loaded_skill in skill_result.loaded_skills:
            for server_name, server_config in loaded_skill.mcp_config.items():
                if not bool(server_config.get("enabled", True)):
                    continue
                skill_name_lookup[server_name] = loaded_skill.name

    contexts: dict[str, SolverMcpServerContext] = {}
    for server_name, server_config in merged.items():
        contexts[server_name] = SolverMcpServerContext(
            config=server_config,
            skill_name=skill_name_lookup.get(server_name),
        )

    external_loaded = claude_result.loaded_servers if claude_result else []
    skill_loaded = skill_result.loaded_skills if skill_result else []
    return contexts, external_loaded, skill_loaded


def create_managers(
    directory: Path,
    config: AiPhysicistConfig,
    model_cache_state: ModelCacheState,
    agents: dict[str, AgentConfig],
    llm_client: Any = None,
) -> Managers:
    session_store = SessionStore()
    background_manager = BackgroundManager(max_parallel_per_key=config.background_task.max_parallel_per_key)
    solver_mcp_manager = SolverMcpManager()

    solver_mcp_servers, loaded_external_mcp, loaded_skill_mcp = _build_solver_mcp_layers(config, directory)

    def config_handler(target: dict[str, Any]) -> None:
        target["default_agent"] = "simulation-engineer"
        target["agents"] = {name: {"model": agent.model, "mode": agent.mode} for name, agent in agents.items()}
        target["model_cache"] = model_cache_state.context_limit_cache
        target["mcp"] = {
            name: {
                "type": server_context.config.get("type"),
                "source": server_context.config.get("source", "unknown"),
                "enabled": bool(server_context.config.get("enabled", True)),
            }
            for name, server_context in solver_mcp_servers.items()
        }
        target["mcp_loader"] = {
            "external_loaded_servers": len(loaded_external_mcp),
            "skill_loaded_servers": sum(len(skill.mcp_config) for skill in loaded_skill_mcp),
        }
        log("[config-handler] Applied runtime config", {"agent_count": len(agents), "mcp_count": len(solver_mcp_servers)})

    managers = Managers(
        session_store=session_store,
        background_manager=background_manager,
        solver_mcp_manager=solver_mcp_manager,
        solver_mcp_servers=solver_mcp_servers,
        config_handler=config_handler,
        loaded_external_mcp=loaded_external_mcp,
        loaded_skill_mcp=loaded_skill_mcp,
    )
    if llm_client is not None:
        managers.llm_client = llm_client
    return managers
