from __future__ import annotations

from dataclasses import dataclass, field

from ai_physicist.mcp.types import McpServerConfig


@dataclass
class SimulationCategoryConfig:
    description: str = "General simulation tasks"
    model: str | None = None
    variant: str | None = None
    prompt_append: str | None = None
    solver_mcp: str | None = None
    is_unstable_agent: bool = False


@dataclass
class AgentOverrideConfig:
    model: str | None = None
    variant: str | None = None
    prompt_append: str | None = None


@dataclass
class ExperimentalConfig:
    safe_hook_creation: bool = True
    task_system: bool = True


@dataclass
class BackgroundTaskConfig:
    max_parallel_per_key: int = 2


@dataclass
class McpCompatibilityConfig:
    claude_code_loader: bool = True
    skill_loader: bool = True


@dataclass
class AiPhysicistConfig:
    system_default_model: str = "openai/gpt-5.2"
    disabled_hooks: list[str] = field(default_factory=list)
    disabled_agents: list[str] = field(default_factory=list)
    disabled_tools: list[str] = field(default_factory=list)
    disabled_skills: list[str] = field(default_factory=list)
    disabled_mcps: list[str] = field(default_factory=list)
    default_solver_mcp: str | None = "solver_core"
    categories: dict[str, SimulationCategoryConfig] = field(default_factory=dict)
    agents: dict[str, AgentOverrideConfig] = field(default_factory=dict)
    mcp_servers: dict[str, McpServerConfig] = field(default_factory=dict)
    mcp_compat: McpCompatibilityConfig = field(default_factory=McpCompatibilityConfig)
    experimental: ExperimentalConfig = field(default_factory=ExperimentalConfig)
    background_task: BackgroundTaskConfig = field(default_factory=BackgroundTaskConfig)


DEFAULT_CATEGORIES: dict[str, SimulationCategoryConfig] = {
    "quick-scan": SimulationCategoryConfig(
        description="Fast exploratory simulations and sanity checks",
        model="openai/gpt-5-mini",
        solver_mcp="solver_core",
    ),
    "high-fidelity": SimulationCategoryConfig(
        description="High-accuracy solver configurations and stability-sensitive simulations",
        model="anthropic/claude-opus-4-6",
        variant="max",
        solver_mcp="solver_stability",
    ),
    "inverse-problem": SimulationCategoryConfig(
        description="Parameter estimation, calibration, and inverse modeling",
        model="openai/gpt-5.2",
        variant="high",
        solver_mcp="solver_core",
    ),
    "uncertainty": SimulationCategoryConfig(
        description="Uncertainty quantification, Monte Carlo, and sensitivity analysis",
        model="google/gemini-3-pro",
        variant="high",
        solver_mcp="solver_uq",
    ),
}
