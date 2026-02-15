from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any

from ai_physicist.agents import AgentConfig
from ai_physicist.features import (
    BackgroundManager,
    LaunchInput,
    ResumeInput,
    SessionStore,
    SimulationSchema,
    run_simulation_schema,
)
from ai_physicist.features.solver_mcp_manager import (
    SolverMcpClientInfo,
    SolverMcpManager,
    SolverMcpServerContext,
)
from ai_physicist.runtime.config_types import AiPhysicistConfig
from ai_physicist.shared import log


@dataclass
class ToolContext:
    session_id: str
    call_id: str
    parent_agent: str | None = None


@dataclass
class DelegateSimulationArgs:
    description: str
    prompt: str
    schema: dict[str, Any] | None = None
    load_skills: list[str] | None = None
    category: str | None = None
    subagent_type: str | None = None
    solver_mcp: str | None = None
    run_in_background: bool = False
    session_id: str | None = None


class DelegateSimulationTool:
    def __init__(
        self,
        config: AiPhysicistConfig,
        agents: dict[str, AgentConfig],
        session_store: SessionStore,
        background_manager: BackgroundManager,
        solver_mcp_manager: SolverMcpManager,
        solver_mcp_servers: dict[str, SolverMcpServerContext],
    ) -> None:
        self._config = config
        self._agents = agents
        self._session_store = session_store
        self._background_manager = background_manager
        self._solver_mcp_manager = solver_mcp_manager
        self._solver_mcp_servers = solver_mcp_servers
        self._session_schemas: dict[str, SimulationSchema] = {}

    @property
    def name(self) -> str:
        return "run_simulation"

    def _parse_schema(self, raw_schema: dict[str, Any] | str | None, session_id: str | None = None) -> SimulationSchema:
        if isinstance(raw_schema, str):
            parsed = json.loads(raw_schema)
        else:
            parsed = raw_schema

        if parsed is None:
            if session_id and session_id in self._session_schemas:
                return self._session_schemas[session_id]
            raise ValueError("schema is required for new simulation tasks")

        if not isinstance(parsed, dict):
            raise ValueError("schema must be a JSON object")

        kind = parsed.get("kind")
        if not isinstance(kind, str):
            raise ValueError("schema.kind must be a string")

        return SimulationSchema.model_validate(parsed)

    def _resolve_agent(self, args: DelegateSimulationArgs) -> AgentConfig:
        if args.category:
            agent_name = "simulation-engineer"
        elif args.subagent_type:
            agent_name = args.subagent_type
        elif args.session_id:
            existing = self._session_store.get(args.session_id)
            if existing is None:
                raise ValueError("Unknown session_id. Provide category or subagent_type for new sessions.")
            agent_name = existing.agent
        else:
            raise ValueError("Provide either category or subagent_type")

        normalized = agent_name.lower()
        for name, config in self._agents.items():
            if name.lower() == normalized:
                return config
        raise ValueError(f"Unknown agent: {agent_name}")

    def _resolve_solver_mcp(self, args: DelegateSimulationArgs) -> str | None:
        if isinstance(args.solver_mcp, str) and args.solver_mcp.strip():
            return args.solver_mcp.strip()

        if args.category:
            category = self._config.categories.get(args.category)
            if category and category.solver_mcp:
                return category.solver_mcp

        return self._config.default_solver_mcp

    @staticmethod
    def _normalize_mcp_result(schema: SimulationSchema, payload: Any) -> tuple[str, dict[str, float], list[float]]:
        if not isinstance(payload, dict):
            return (
                f"MCP solver returned non-structured payload ({type(payload).__name__}).",
                {},
                [],
            )

        summary = str(payload.get("summary", "MCP solver completed schema execution."))

        metrics: dict[str, float] = {}
        raw_metrics = payload.get("metrics")
        if isinstance(raw_metrics, dict):
            for key, value in raw_metrics.items():
                try:
                    metrics[str(key)] = float(value)
                except (TypeError, ValueError):
                    continue

        samples: list[float] = []
        raw_samples = payload.get("samples")
        if isinstance(raw_samples, list):
            for value in raw_samples:
                try:
                    samples.append(float(value))
                except (TypeError, ValueError):
                    continue

        if not metrics and "kind" in payload:
            metrics = {"kind_match": 1.0 if str(payload.get("kind")) == schema.kind else 0.0}

        return summary, metrics, samples

    def _run(
        self,
        session_id: str,
        prompt: str,
        schema: SimulationSchema,
        agent: AgentConfig,
        solver_mcp: str | None,
    ) -> str:
        if solver_mcp:
            context = self._solver_mcp_servers.get(solver_mcp)
            if context is None:
                raise ValueError(
                    f'Unknown solver_mcp "{solver_mcp}". Available: {", ".join(sorted(self._solver_mcp_servers)) or "none"}'
                )

            info = SolverMcpClientInfo(server_name=solver_mcp, session_id=session_id, skill_name=context.skill_name)
            payload = self._solver_mcp_manager.call_tool(
                info=info,
                context=context,
                name="run_schema",
                args={
                    "schema": schema.model_dump(mode="json", exclude_none=True),
                    "prompt": prompt,
                    "agent": agent.name,
                },
            )
            summary, metrics_dict, samples_list = self._normalize_mcp_result(schema, payload)
            source = f"mcp:{solver_mcp}"
        else:
            result = run_simulation_schema(schema)
            summary = result.summary
            metrics_dict = result.metrics
            samples_list = result.samples
            source = "local-runner"

        self._session_store.append(session_id, f"PROMPT: {prompt}")
        self._session_store.append(session_id, f"SUMMARY: {summary}")

        metrics = "\n".join(f"- {name}: {value:.6f}" for name, value in metrics_dict.items())
        samples = ", ".join(f"{sample:.6f}" for sample in samples_list[:8])

        metrics_section = metrics if metrics else "- (none)"
        samples_section = samples if samples else "(none)"

        return (
            f"Simulation completed by `{agent.name}` using model `{agent.model}`.\n\n"
            f"Schema: {schema.kind}\n"
            f"Execution source: {source}\n"
            f"Summary: {summary}\n\n"
            f"Metrics:\n{metrics_section}\n\n"
            f"Samples: {samples_section}\n\n"
            f"<task_metadata>\nsession_id: {session_id}\nagent: {agent.name}\nsolver_mcp: {solver_mcp or 'none'}\n</task_metadata>"
        )

    def execute(self, args: DelegateSimulationArgs, context: ToolContext) -> str:
        agent = self._resolve_agent(args)
        solver_mcp = self._resolve_solver_mcp(args)

        if args.session_id:
            schema = self._parse_schema(args.schema, args.session_id)
            self._session_schemas[args.session_id] = schema
            if args.run_in_background:
                task = self._background_manager.resume(
                    ResumeInput(
                        session_id=args.session_id,
                        prompt=args.prompt,
                        parent_session_id=context.session_id,
                    ),
                    run_fn=lambda prompt: self._run(args.session_id or "", prompt, schema, agent, solver_mcp),
                )
                return (
                    f"Background simulation resumed.\n\n"
                    f"Task ID: {task.id}\n"
                    f"Session ID: {task.session_id}\n"
                    f"Status: {task.status}"
                )

            return self._run(args.session_id, args.prompt, schema, agent, solver_mcp)

        session = self._session_store.create(agent=agent.name, model=agent.model, parent_id=context.session_id)
        schema = self._parse_schema(args.schema, session.id)
        self._session_schemas[session.id] = schema

        if args.run_in_background:
            task = self._background_manager.launch(
                LaunchInput(
                    description=args.description,
                    prompt=args.prompt,
                    agent=agent.name,
                    parent_session_id=context.session_id,
                    session_id=session.id,
                    metadata={
                        "category": args.category,
                        "skills": args.load_skills or [],
                        "solver_mcp": solver_mcp,
                    },
                ),
                run_fn=lambda prompt: self._run(session.id, prompt, schema, agent, solver_mcp),
            )
            log("[delegate-simulation] background task launched", {"task_id": task.id, "session_id": session.id})
            return (
                f"Background simulation launched.\n\n"
                f"Task ID: {task.id}\n"
                f"Session ID: {session.id}\n"
                f"Agent: {agent.name}\n"
                f"Status: {task.status}"
            )

        return self._run(session.id, args.prompt, schema, agent, solver_mcp)
