from __future__ import annotations

from typing import Any

from ai_physicist.agents import AgentConfig
from ai_physicist.runtime.config_types import AiPhysicistConfig
from ai_physicist.tools import (
    DelegateSimulationArgs,
    DelegateSimulationTool,
    SolverMcpArgs,
    ToolContext,
    background_cancel,
    background_output,
    execute_solver_mcp,
)
from ai_physicist.tools.define_simulation import define_simulation
from ai_physicist.tools.dimensional_analysis import dimensional_analysis
from ai_physicist.tools.modify_parameters import modify_parameters
from ai_physicist.tools.search_results import search_results
from ai_physicist.tools.validate_results import validate_results

from .types import CreatedTools, Managers


def create_tools(
    config: AiPhysicistConfig,
    agents: dict[str, AgentConfig],
    managers: Managers,
) -> CreatedTools:
    delegate_tool = DelegateSimulationTool(
        config=config,
        agents=agents,
        session_store=managers.session_store,
        background_manager=managers.background_manager,
        solver_mcp_manager=managers.solver_mcp_manager,
        solver_mcp_servers=managers.solver_mcp_servers,
    )

    def run_simulation(args: dict[str, Any], session_id: str) -> str:
        raw_load_skills = args.get("load_skills")
        parent_agent_raw = args.get("_parent_agent")
        parent_agent = parent_agent_raw if isinstance(parent_agent_raw, str) else None
        raw_depth = args.get("_delegation_depth", 0)
        try:
            delegation_depth = int(raw_depth)
        except (TypeError, ValueError):
            delegation_depth = 0
        parsed = DelegateSimulationArgs(
            description=str(args.get("description", "simulation task")),
            prompt=str(args.get("prompt", "")),
            schema=args.get("schema"),
            load_skills=list(raw_load_skills) if isinstance(raw_load_skills, list) else [],
            category=args.get("category"),
            subagent_type=args.get("subagent_type"),
            solver_mcp=args.get("solver_mcp"),
            run_in_background=bool(args.get("run_in_background", False)),
            session_id=args.get("session_id"),
        )
        return delegate_tool.execute(
            parsed,
            ToolContext(
                session_id=session_id,
                call_id=str(args.get("call_id", "call")),
                parent_agent=parent_agent,
                delegation_depth=max(delegation_depth, 0),
            ),
        )

    def solver_mcp(args: dict[str, Any], session_id: str) -> str:
        mcp_name = str(args.get("mcp_name", "")).strip()
        if not mcp_name:
            raise ValueError("solver_mcp requires mcp_name")

        parsed = SolverMcpArgs(
            mcp_name=mcp_name,
            tool_name=args.get("tool_name"),
            resource_name=args.get("resource_name"),
            prompt_name=args.get("prompt_name"),
            arguments=args.get("arguments"),
            grep=args.get("grep"),
        )
        return execute_solver_mcp(
            args=parsed,
            manager=managers.solver_mcp_manager,
            server_contexts=managers.solver_mcp_servers,
            session_id=session_id,
        )

    def read_background_output(args: dict[str, Any], _: str) -> str:
        return background_output(managers.background_manager, str(args.get("task_id", "")))

    def cancel_background(args: dict[str, Any], session_id: str) -> str:
        return background_cancel(
            manager=managers.background_manager,
            task_id=args.get("task_id"),
            all_tasks=bool(args.get("all", False)),
            parent_session_id=session_id,
        )

    all_tools = {
        # Core simulation tools
        "run_simulation": run_simulation,
        "define_simulation": define_simulation,
        "modify_parameters": modify_parameters,
        # Validation & analysis
        "validate_results": validate_results,
        "dimensional_analysis": dimensional_analysis,
        # Search & exploration
        "search_results": search_results,
        # MCP solver access
        "solver_mcp": solver_mcp,
        # Background task management
        "background_output": read_background_output,
        "background_cancel": cancel_background,
    }

    disabled = {name.lower() for name in config.disabled_tools}
    filtered = {name: handler for name, handler in all_tools.items() if name.lower() not in disabled}
    return CreatedTools(filtered_tools=filtered, delegate_tool=delegate_tool)
