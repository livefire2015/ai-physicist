from __future__ import annotations

from dataclasses import dataclass
import json
from typing import Any, Callable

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
    delegation_depth: int = 0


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


AgentRunner = Callable[[AgentConfig, str, str, int], str]


class DelegateSimulationTool:
    _PRIMARY_DELEGATORS = frozenset({
        "simulation-engineer",
        "deep-simulation-engineer",
        "orchestration-physicist",
    })
    _MAX_DELEGATION_DEPTH = 4

    def __init__(
        self,
        config: AiPhysicistConfig,
        agents: dict[str, AgentConfig],
        session_store: SessionStore,
        background_manager: BackgroundManager,
        solver_mcp_manager: SolverMcpManager,
        solver_mcp_servers: dict[str, SolverMcpServerContext],
        agent_runner: AgentRunner | None = None,
    ) -> None:
        self._config = config
        self._agents = agents
        self._session_store = session_store
        self._background_manager = background_manager
        self._solver_mcp_manager = solver_mcp_manager
        self._solver_mcp_servers = solver_mcp_servers
        self._agent_runner = agent_runner
        self._session_schemas: dict[str, SimulationSchema] = {}

    @property
    def name(self) -> str:
        return "run_simulation"

    def bind_agent_runner(self, runner: AgentRunner) -> None:
        self._agent_runner = runner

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

    def _resolve_named_agent(self, agent_name: str) -> AgentConfig:
        normalized = agent_name.lower()
        for name, config in self._agents.items():
            if name.lower() == normalized:
                return config
        raise ValueError(f"Unknown agent: {agent_name}")

    def _resolve_delegated_agent(self, args: DelegateSimulationArgs) -> AgentConfig:
        if args.subagent_type:
            agent_name = args.subagent_type
        elif args.category:
            # Category routing mirrors Sisyphus -> Sisyphus-Junior:
            # category maps to the worker and model/solver can vary by category.
            agent_name = "worker"
        elif args.session_id:
            existing = self._session_store.get(args.session_id)
            if existing is None:
                raise ValueError("Unknown session_id. Provide category or subagent_type for new sessions.")
            agent_name = existing.agent
        else:
            raise ValueError("Provide either category or subagent_type")
        return self._resolve_named_agent(agent_name)

    def _resolve_actor_agent(self, context: ToolContext) -> AgentConfig:
        if context.parent_agent:
            return self._resolve_named_agent(context.parent_agent)

        worker = self._agents.get("worker")
        if worker is not None:
            return worker
        return next(iter(self._agents.values()))

    def _resolve_solver_mcp(self, args: DelegateSimulationArgs) -> str | None:
        if isinstance(args.solver_mcp, str) and args.solver_mcp.strip():
            return args.solver_mcp.strip()

        if args.category:
            category = self._config.categories.get(args.category)
            if category and category.solver_mcp:
                return category.solver_mcp

        return self._config.default_solver_mcp

    @staticmethod
    def _build_delegation_prompt(
        args: DelegateSimulationArgs,
        schema: SimulationSchema,
        solver_mcp: str | None,
        prompt: str,
    ) -> str:
        schema_payload = schema.model_dump(mode="json", exclude_none=True)
        schema_json = json.dumps(schema_payload, indent=2, sort_keys=True)
        schema_note = ""
        if len(schema_json) > 6000:
            params = schema_payload.get("parameters")
            parameter_keys = sorted(params.keys()) if isinstance(params, dict) else []
            schema_preview = {
                "kind": schema_payload.get("kind"),
                "parameter_count": len(parameter_keys),
                "parameter_keys_preview": parameter_keys[:40],
                "schema_truncated": True,
            }
            schema_json = json.dumps(schema_preview, indent=2, sort_keys=True)
            schema_note = "Schema was truncated to reduce prompt size. Use tools to inspect details if needed."
        sections: list[str] = []

        if prompt.strip():
            sections.append(prompt.strip())
        else:
            sections.append(args.description.strip() or "Execute the delegated simulation task.")

        metadata_lines = [f"- Description: {args.description.strip() or 'simulation task'}"]
        if args.category:
            metadata_lines.append(f"- Category: {args.category}")
        if args.load_skills:
            metadata_lines.append(f"- Requested skills: {', '.join(args.load_skills)}")
        if solver_mcp:
            metadata_lines.append(f"- Preferred solver_mcp: {solver_mcp}")
        sections.append("Delegation metadata:\n" + "\n".join(metadata_lines))
        if schema_note:
            sections.append(schema_note)
        sections.append(f"Schema (JSON):\n```json\n{schema_json}\n```")
        sections.append(
            "Execute the task with available tools, then report STATUS, METRICS, "
            "VERIFICATION, WARNINGS, and a concise recommendation."
        )
        return "\n\n".join(section for section in sections if section)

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

    def _run_schema(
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

    def _run_delegated_agent(
        self,
        *,
        session_id: str,
        args: DelegateSimulationArgs,
        schema: SimulationSchema,
        agent: AgentConfig,
        solver_mcp: str | None,
        context: ToolContext,
        prompt: str,
    ) -> str:
        if self._agent_runner is None:
            log("[delegate-simulation] agent runner not bound; falling back to direct schema execution", {"agent": agent.name})
            return self._run_schema(session_id, prompt, schema, agent, solver_mcp)

        delegated_prompt = self._build_delegation_prompt(args, schema, solver_mcp, prompt)
        response = self._agent_runner(agent, delegated_prompt, session_id, context.delegation_depth + 1)
        return (
            f"Delegated simulation completed by `{agent.name}` using model `{agent.model}`.\n\n"
            f"{response}\n\n"
            f"<task_metadata>\nsession_id: {session_id}\nagent: {agent.name}\nsolver_mcp: {solver_mcp or 'none'}\n</task_metadata>"
        )

    def _should_delegate(self, args: DelegateSimulationArgs, context: ToolContext) -> bool:
        has_delegation_target = bool(args.category or args.subagent_type or args.session_id)
        if not has_delegation_target:
            return False
        if not context.parent_agent:
            return True
        return context.parent_agent.lower() in self._PRIMARY_DELEGATORS

    def _execute_delegation(self, args: DelegateSimulationArgs, context: ToolContext) -> str:
        if context.delegation_depth >= self._MAX_DELEGATION_DEPTH:
            return (
                f"Delegation depth limit reached ({self._MAX_DELEGATION_DEPTH}).\n"
                "Run the simulation directly in this session instead of delegating further."
            )

        agent = self._resolve_delegated_agent(args)
        solver_mcp = self._resolve_solver_mcp(args)
        prompt = args.prompt.strip() or args.description

        if args.session_id:
            schema = self._parse_schema(args.schema, args.session_id)
            self._session_schemas[args.session_id] = schema
            if args.run_in_background:
                task = self._background_manager.resume(
                    ResumeInput(
                        session_id=args.session_id,
                        prompt=prompt,
                        parent_session_id=context.session_id,
                    ),
                    run_fn=lambda task_prompt: self._run_delegated_agent(
                        session_id=args.session_id or "",
                        args=args,
                        schema=schema,
                        agent=agent,
                        solver_mcp=solver_mcp,
                        context=context,
                        prompt=task_prompt,
                    ),
                )
                return (
                    f"Background simulation resumed.\n\n"
                    f"Task ID: {task.id}\n"
                    f"Session ID: {task.session_id}\n"
                    f"Status: {task.status}"
                )

            return self._run_delegated_agent(
                session_id=args.session_id,
                args=args,
                schema=schema,
                agent=agent,
                solver_mcp=solver_mcp,
                context=context,
                prompt=prompt,
            )

        session = self._session_store.create(agent=agent.name, model=agent.model, parent_id=context.session_id)
        schema = self._parse_schema(args.schema, session.id)
        self._session_schemas[session.id] = schema

        if args.run_in_background:
            task = self._background_manager.launch(
                LaunchInput(
                    description=args.description,
                    prompt=prompt,
                    agent=agent.name,
                    parent_session_id=context.session_id,
                    session_id=session.id,
                    metadata={
                        "category": args.category,
                        "skills": args.load_skills or [],
                        "solver_mcp": solver_mcp,
                        "delegation_depth": context.delegation_depth + 1,
                    },
                ),
                run_fn=lambda task_prompt: self._run_delegated_agent(
                    session_id=session.id,
                    args=args,
                    schema=schema,
                    agent=agent,
                    solver_mcp=solver_mcp,
                    context=context,
                    prompt=task_prompt,
                ),
            )
            log("[delegate-simulation] background task launched", {"task_id": task.id, "session_id": session.id})
            return (
                f"Background simulation launched.\n\n"
                f"Task ID: {task.id}\n"
                f"Session ID: {session.id}\n"
                f"Agent: {agent.name}\n"
                f"Status: {task.status}"
            )

        return self._run_delegated_agent(
            session_id=session.id,
            args=args,
            schema=schema,
            agent=agent,
            solver_mcp=solver_mcp,
            context=context,
            prompt=prompt,
        )

    def _execute_direct(self, args: DelegateSimulationArgs, context: ToolContext) -> str:
        agent = self._resolve_actor_agent(context)
        solver_mcp = self._resolve_solver_mcp(args)
        session_id = args.session_id or context.session_id
        schema = self._parse_schema(args.schema, session_id)
        self._session_schemas[session_id] = schema
        prompt = args.prompt.strip() or args.description

        if args.run_in_background:
            task = self._background_manager.launch(
                LaunchInput(
                    description=args.description,
                    prompt=prompt,
                    agent=agent.name,
                    parent_session_id=context.session_id,
                    session_id=session_id,
                    metadata={
                        "category": args.category,
                        "skills": args.load_skills or [],
                        "solver_mcp": solver_mcp,
                        "execution_mode": "direct",
                    },
                ),
                run_fn=lambda task_prompt: self._run_schema(session_id, task_prompt, schema, agent, solver_mcp),
            )
            return (
                f"Background simulation launched.\n\n"
                f"Task ID: {task.id}\n"
                f"Session ID: {task.session_id}\n"
                f"Agent: {agent.name}\n"
                f"Status: {task.status}"
            )

        return self._run_schema(session_id, prompt, schema, agent, solver_mcp)

    def execute(self, args: DelegateSimulationArgs, context: ToolContext) -> str:
        if self._should_delegate(args, context):
            return self._execute_delegation(args, context)
        return self._execute_direct(args, context)
