"""Plugin interface — the main runtime object for ai-physicist.

Provides execute_tool, chat_message (LLM-powered), and handle_event.
chat_message routes through the primary agent (Newton) using litellm,
with a full tool-use loop: LLM -> tool calls -> execute -> feed back -> repeat.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ai_physicist.agents import AgentConfig
from ai_physicist.shared import log

from .types import RuntimeBundle

# Tool JSON schemas exposed to the LLM during chat_message.
_TOOL_SCHEMAS: list[dict[str, Any]] = [
    {
        "type": "function",
        "function": {
            "name": "run_simulation",
            "description": (
                "Run a numerical simulation. The schema.kind MUST be one of the supported "
                "built-in solvers: 'harmonic_oscillator', 'heat_diffusion_1d', or 'monte_carlo_pi'. "
                "Other kinds require a solver_mcp backend."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "description": {"type": "string", "description": "Short description of the simulation task"},
                    "prompt": {"type": "string", "description": "Detailed prompt for the subagent"},
                    "schema": {
                        "type": "object",
                        "description": (
                            "Simulation schema. 'kind' must be 'harmonic_oscillator', 'heat_diffusion_1d', "
                            "or 'monte_carlo_pi'. Parameters vary by kind: harmonic_oscillator accepts "
                            "omega, damping, x0, v0, dt, steps; heat_diffusion_1d accepts nx, nt, alpha, "
                            "dx, dt, peak_temperature; monte_carlo_pi accepts samples, seed."
                        ),
                    },
                    "category": {
                        "type": "string",
                        "enum": ["quick-scan", "high-fidelity", "inverse-problem", "uncertainty"],
                        "description": "Simulation category for model/solver routing",
                    },
                    "solver_mcp": {"type": "string", "description": "MCP solver backend to use"},
                    "run_in_background": {"type": "boolean", "description": "Run asynchronously"},
                },
                "required": ["description"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "solver_mcp",
            "description": "Execute a tool, read a resource, or run a prompt on a specific MCP solver backend.",
            "parameters": {
                "type": "object",
                "properties": {
                    "mcp_name": {"type": "string", "description": "Name of the MCP solver"},
                    "tool_name": {"type": "string", "description": "Tool to execute on the solver"},
                    "resource_name": {"type": "string", "description": "Resource to read from the solver"},
                    "prompt_name": {"type": "string", "description": "Prompt to run on the solver"},
                    "arguments": {"type": "object", "description": "Arguments for the tool/resource/prompt"},
                },
                "required": ["mcp_name"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "background_output",
            "description": "Read the output of a background simulation task.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "string", "description": "Background task ID"},
                },
                "required": ["task_id"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "background_cancel",
            "description": "Cancel a background simulation task.",
            "parameters": {
                "type": "object",
                "properties": {
                    "task_id": {"type": "string", "description": "Specific task ID to cancel"},
                    "all": {"type": "boolean", "description": "Cancel all tasks for this session"},
                },
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "define_simulation",
            "description": (
                "Create a simulation schema with validation. Returns YAML and validation report. "
                "The 'kind' field MUST be one of: 'harmonic_oscillator', 'heat_diffusion_1d', "
                "'monte_carlo_pi'. These are the only kinds the local runner supports."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "schema": {
                        "type": "object",
                        "description": (
                            "Schema object. Required field 'kind' must be 'harmonic_oscillator', "
                            "'heat_diffusion_1d', or 'monte_carlo_pi'. Required field 'parameters' "
                            "is a dict of parameter name -> value. "
                            "harmonic_oscillator: omega, damping, x0, v0, dt, steps. "
                            "heat_diffusion_1d: nx, nt, alpha, dx, dt, peak_temperature. "
                            "monte_carlo_pi: samples, seed."
                        ),
                    },
                },
                "required": ["schema"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "modify_parameters",
            "description": "Modify specific parameters in an existing simulation schema.",
            "parameters": {
                "type": "object",
                "properties": {
                    "schema": {"type": "object", "description": "Existing simulation schema"},
                    "updates": {"type": "object", "description": "Parameter name -> new value mapping"},
                },
                "required": ["schema", "updates"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "validate_results",
            "description": "Validate simulation results: conservation laws, convergence, NaN/Inf checks.",
            "parameters": {
                "type": "object",
                "properties": {
                    "results": {"type": "object", "description": "Simulation results with metrics, conservation_checks, convergence_history"},
                },
                "required": ["results"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "dimensional_analysis",
            "description": "Check dimensional consistency of a simulation schema (unit checking).",
            "parameters": {
                "type": "object",
                "properties": {
                    "schema": {"type": "object", "description": "Simulation schema to analyze"},
                },
                "required": ["schema"],
            },
        },
    },
    {
        "type": "function",
        "function": {
            "name": "search_results",
            "description": "Search past experiment results by kind, query text, or metric range.",
            "parameters": {
                "type": "object",
                "properties": {
                    "query": {"type": "string", "description": "Text to search for in results"},
                    "kind": {"type": "string", "description": "Filter by simulation kind"},
                    "metric": {"type": "string", "description": "Metric name to filter by"},
                    "metric_min": {"type": "number", "description": "Minimum metric value"},
                    "metric_max": {"type": "number", "description": "Maximum metric value"},
                },
            },
        },
    },
]


@dataclass
class AiPhysicistRuntime:
    bundle: RuntimeBundle

    def __post_init__(self) -> None:
        delegate_tool = self.bundle.tools.delegate_tool
        if delegate_tool is not None and hasattr(delegate_tool, "bind_agent_runner"):
            delegate_tool.bind_agent_runner(self._run_agent_session)

    def execute_tool(
        self,
        tool_name: str,
        args: dict[str, Any],
        session_id: str = "main",
        *,
        parent_agent: str | None = None,
        delegation_depth: int = 0,
    ) -> str:
        """Execute a tool directly, running before/after hooks."""
        handler = self.bundle.tools.filtered_tools.get(tool_name)
        if handler is None:
            raise ValueError(f"Unknown or disabled tool: {tool_name}")

        for hook in self.bundle.hooks.tool_before:
            hook(tool_name, args, session_id)

        handler_args = dict(args)
        if tool_name == "run_simulation":
            if parent_agent is not None:
                handler_args["_parent_agent"] = parent_agent
            handler_args["_delegation_depth"] = max(delegation_depth, 0)

        output = handler(handler_args, session_id)

        for hook in self.bundle.hooks.tool_after:
            output = hook(tool_name, args, output, session_id)

        return output

    def chat_message(self, message: str, session_id: str = "main") -> str:
        """Route a user message through the primary agent (Newton) with LLM + tool-use loop."""
        log("[chat.message] received", {"session_id": session_id, "message_preview": message[:120]})

        agent = self._resolve_primary_agent()
        self.bundle.managers.session_store.ensure(session_id, agent=agent.name, model=agent.model)
        return self._run_agent_session(agent, message, session_id, delegation_depth=0)

    def handle_event(self, event: dict[str, Any]) -> None:
        """Dispatch event to all registered event hooks."""
        for hook in self.bundle.hooks.event_hooks:
            hook(event)

    def export_runtime_config(self) -> dict[str, Any]:
        """Export the current runtime configuration for inspection."""
        payload: dict[str, Any] = {}
        self.bundle.managers.config_handler(payload)
        return payload

    def _run_agent_session(
        self,
        agent: AgentConfig,
        message: str,
        session_id: str,
        delegation_depth: int,
    ) -> str:
        llm = self.bundle.managers.llm_client
        self.bundle.managers.session_store.ensure(session_id, agent=agent.name, model=agent.model)
        history = self.bundle.managers.session_store.get_history(session_id)
        tool_schemas = self._tool_schemas_for_agent(agent)

        response = llm.run_agent_loop(
            system_prompt=agent.prompt,
            user_message=self._build_user_message(message, history),
            model=agent.model,
            tools=tool_schemas,
            tool_executor=lambda fn, args, sid: self._execute_agent_tool(
                agent,
                fn,
                args,
                sid,
                delegation_depth=delegation_depth,
            ),
            temperature=agent.temperature,
            session_id=session_id,
        )

        self.bundle.managers.session_store.append(session_id, message, role="user")
        self.bundle.managers.session_store.append(session_id, response, role="assistant")
        return response

    def _execute_agent_tool(
        self,
        agent: AgentConfig,
        tool_name: str,
        args: dict[str, Any],
        session_id: str,
        *,
        delegation_depth: int,
    ) -> str:
        if not self._is_tool_allowed(agent, tool_name):
            log("[agent-tool] blocked", {"agent": agent.name, "tool": tool_name})
            return f"Tool `{tool_name}` is denied for agent `{agent.name}`."

        return self.execute_tool(
            tool_name,
            args,
            session_id,
            parent_agent=agent.name,
            delegation_depth=delegation_depth,
        )

    def _tool_schemas_for_agent(self, agent: AgentConfig) -> list[dict[str, Any]]:
        allowed: list[dict[str, Any]] = []
        for schema in _TOOL_SCHEMAS:
            tool_name = self._tool_name_from_schema(schema)
            if not tool_name:
                continue
            if self._is_tool_allowed(agent, tool_name):
                allowed.append(schema)
        return allowed

    @staticmethod
    def _tool_name_from_schema(schema: dict[str, Any]) -> str:
        fn = schema.get("function")
        if not isinstance(fn, dict):
            return ""
        name = fn.get("name")
        return name if isinstance(name, str) else ""

    @staticmethod
    def _is_tool_allowed(agent: AgentConfig, tool_name: str) -> bool:
        permission = agent.permission or {}
        direct = permission.get(tool_name)
        wildcard = permission.get("*")

        if isinstance(direct, str):
            return direct.lower() != "deny"
        if isinstance(wildcard, str):
            return wildcard.lower() != "deny"
        return True

    def _resolve_primary_agent(self) -> AgentConfig:
        """Find the primary orchestrator agent (simulation-engineer / Newton)."""
        for name in ("simulation-engineer", "newton"):
            if name in self.bundle.agents:
                return self.bundle.agents[name]
        for agent in self.bundle.agents.values():
            if agent.mode == "primary":
                return agent
        return next(iter(self.bundle.agents.values()))

    @staticmethod
    def _build_user_message(message: str, history: list[str]) -> str:
        """Combine user message with recent session history for context."""
        if not history:
            return message

        recent = history[-10:]
        context_lines = []
        for entry in recent:
            truncated = entry[:500] + "..." if len(entry) > 500 else entry
            context_lines.append(truncated)

        context = "\n".join(context_lines)
        return f"<conversation-history>\n{context}\n</conversation-history>\n\n{message}"
