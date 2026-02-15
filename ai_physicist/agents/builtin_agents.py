"""Built-in agent factory — creates all 11 named agents.

Agent hierarchy (maps from oh-my-opencode):
  Primary:     Newton (Sisyphus), Feynman (Hephaestus), Laplace (Atlas)
  Consultants: Einstein (Oracle), Noether (Metis), Dirac (Momus), Euler (Prometheus)
  Exploration: Maxwell (Explore), Curie (Librarian)
  Workers:     Boltzmann (Sisyphus-Junior)
  Utility:     Hubble (Multimodal Looker)
"""

from __future__ import annotations

from dataclasses import asdict

from ai_physicist.runtime.config_types import AiPhysicistConfig, SimulationCategoryConfig
from ai_physicist.shared.agent_tool_restrictions import get_agent_tool_restrictions
from ai_physicist.shared.model_requirements import AGENT_MODEL_REQUIREMENTS
from ai_physicist.shared.model_resolution import ModelResolutionRequest, resolve_model_pipeline

from .boltzmann import BOLTZMANN_PROMPT
from .curie import CURIE_PROMPT
from .dirac import DIRAC_PROMPT
from .dynamic_prompt_builder import (
    build_category_skill_guide,
    build_delegation_table,
    build_key_triggers_section,
    build_tool_selection_table,
)
from .einstein import EINSTEIN_PROMPT
from .euler import EULER_PROMPT
from .feynman import FEYNMAN_PROMPT
from .hubble import HUBBLE_PROMPT
from .laplace import LAPLACE_PROMPT
from .maxwell import MAXWELL_PROMPT
from .newton import NEWTON_PROMPT
from .noether import NOETHER_PROMPT
from .types import (
    AgentConfig,
    AgentPromptMetadata,
    AvailableAgent,
    AvailableCategory,
    AvailableSkill,
    DelegationTrigger,
)


# --- Agent name mapping (old name -> new name) ---
# Kept for backward compatibility. The agent system uses the old names
# internally (for config references) and the new names in prompts.
AGENT_ALIASES: dict[str, str] = {
    "simulation-engineer": "newton",
    "deep-simulation-engineer": "feynman",
    "orchestration-physicist": "laplace",
    "solver-specialist": "euler",
    "validation-physicist": "dirac",
    "result-analyst": "einstein",
    "parameter-sweeper": "noether",
    "schema-explorer": "maxwell",
    "reference-librarian": "curie",
    "worker": "boltzmann",
    "visualization": "hubble",
}


def _metadata() -> dict[str, AgentPromptMetadata]:
    return {
        "simulation-engineer": AgentPromptMetadata(
            category="utility",
            cost="EXPENSIVE",
            triggers=(
                DelegationTrigger("General simulation", "Any simulation request that needs orchestration"),
            ),
            prompt_alias="Newton",
            key_trigger="New simulation request -> route through Newton (simulation-engineer)",
        ),
        "deep-simulation-engineer": AgentPromptMetadata(
            category="specialist",
            cost="EXPENSIVE",
            triggers=(
                DelegationTrigger("Complex simulation", "Iterative refinement or multi-approach problem-solving"),
            ),
            prompt_alias="Feynman",
            key_trigger="Complex physics requiring iteration -> delegate to Feynman (deep-simulation-engineer)",
        ),
        "orchestration-physicist": AgentPromptMetadata(
            category="utility",
            cost="EXPENSIVE",
            triggers=(
                DelegationTrigger("Plan orchestration", "Multi-step simulation campaign with dependencies"),
            ),
            prompt_alias="Laplace",
            key_trigger="Parameter sweep or multi-step campaign -> delegate to Laplace (orchestration-physicist)",
        ),
        "solver-specialist": AgentPromptMetadata(
            category="specialist",
            cost="EXPENSIVE",
            triggers=(
                DelegationTrigger("PDE/ODE solvers", "Non-trivial discretization or integration stability is required"),
            ),
            use_when=("Need numerical stability analysis", "Need robust solver choices for stiff systems"),
            avoid_when=("Simple sanity runs",),
            prompt_alias="Euler",
            key_trigger="Stability-sensitive integration mentioned -> delegate to Euler (solver-specialist)",
        ),
        "parameter-sweeper": AgentPromptMetadata(
            category="specialist",
            cost="CHEAP",
            triggers=(
                DelegationTrigger("Pre-analysis", "Need symmetry identification or constraint extraction"),
            ),
            use_when=("Need conservation law identification", "Need dimensional pre-flight"),
            avoid_when=("Simple single-parameter run",),
            prompt_alias="Noether",
            key_trigger="Pre-analysis or symmetry check -> delegate to Noether (parameter-sweeper)",
        ),
        "validation-physicist": AgentPromptMetadata(
            category="advisor",
            cost="EXPENSIVE",
            triggers=(
                DelegationTrigger("Validation", "Need conservation-law checks or dimensional consistency"),
            ),
            prompt_alias="Dirac",
            key_trigger="Model credibility or validation needed -> consult Dirac (validation-physicist)",
        ),
        "result-analyst": AgentPromptMetadata(
            category="advisor",
            cost="CHEAP",
            triggers=(
                DelegationTrigger("Advisory", "Need decision framework or physics advice"),
            ),
            prompt_alias="Einstein",
        ),
        "schema-explorer": AgentPromptMetadata(
            category="exploration",
            cost="FREE",
            triggers=(
                DelegationTrigger("Data exploration", "Need fast search of schemas, results, experiments"),
            ),
            prompt_alias="Maxwell",
        ),
        "reference-librarian": AgentPromptMetadata(
            category="exploration",
            cost="CHEAP",
            triggers=(
                DelegationTrigger("Literature", "Need equations, references, or published baseline methods"),
            ),
            prompt_alias="Curie",
        ),
        "worker": AgentPromptMetadata(
            category="utility",
            cost="CHEAP",
            triggers=(
                DelegationTrigger("Task execution", "Single simulation task with clear parameters"),
            ),
            prompt_alias="Boltzmann",
        ),
        "visualization": AgentPromptMetadata(
            category="utility",
            cost="CHEAP",
            triggers=(
                DelegationTrigger("Visualization", "Need output analysis or plot description"),
            ),
            prompt_alias="Hubble",
        ),
    }


def _build_prompts(
    available_agents: list[AvailableAgent],
    categories: list[AvailableCategory],
    skills: list[AvailableSkill],
) -> dict[str, str]:
    """Build prompts for all agents, injecting dynamic sections into templates."""
    key_triggers = build_key_triggers_section(available_agents)
    tool_table = build_tool_selection_table(available_agents)
    delegation = build_delegation_table(available_agents)
    category_guide = build_category_skill_guide(categories, skills)

    # Newton gets dynamic sections injected
    newton_prompt = NEWTON_PROMPT.format(
        key_triggers=key_triggers,
        tool_table=tool_table,
        delegation_table=delegation,
        category_guide=category_guide,
    )

    return {
        "simulation-engineer": newton_prompt,
        "deep-simulation-engineer": FEYNMAN_PROMPT,
        "orchestration-physicist": LAPLACE_PROMPT,
        "solver-specialist": EULER_PROMPT,
        "parameter-sweeper": NOETHER_PROMPT,
        "validation-physicist": DIRAC_PROMPT,
        "result-analyst": EINSTEIN_PROMPT,
        "schema-explorer": MAXWELL_PROMPT,
        "reference-librarian": CURIE_PROMPT,
        "worker": BOLTZMANN_PROMPT,
        "visualization": HUBBLE_PROMPT,
    }


def _resolve_model(
    config: AiPhysicistConfig,
    agent_name: str,
    ui_selected_model: str | None,
    available_models: frozenset[str],
    connected_providers: tuple[str, ...],
    category_default_model: str | None = None,
) -> tuple[str, str | None] | None:
    requirement = AGENT_MODEL_REQUIREMENTS.get(agent_name)
    override = config.agents.get(agent_name)
    request = ModelResolutionRequest(
        ui_selected_model=ui_selected_model,
        user_model=override.model if override else None,
        category_default_model=category_default_model,
        fallback_chain=requirement.fallback_chain if requirement else (),
        available_models=available_models,
        connected_providers=connected_providers,
        system_default_model=config.system_default_model,
    )
    resolution = resolve_model_pipeline(request)
    if resolution is None:
        return None
    variant = override.variant if override and override.variant else resolution.variant
    return resolution.model, variant


def _build_available_categories(config: AiPhysicistConfig) -> list[AvailableCategory]:
    categories: list[AvailableCategory] = []
    for name, category_config in config.categories.items():
        categories.append(
            AvailableCategory(
                name=name,
                description=category_config.description,
                model=category_config.model,
            )
        )
    return categories


def _default_skills() -> list[AvailableSkill]:
    return [
        AvailableSkill("stability-checks", "Stability heuristics for explicit/implicit schemes", "plugin"),
        AvailableSkill("uq-report", "Uncertainty quantification report templates", "plugin"),
        AvailableSkill("publication-figures", "Plot-ready output conventions for physics papers", "plugin"),
    ]


# Agent names and their modes
_AGENT_MODES: dict[str, str] = {
    "simulation-engineer": "primary",
    "deep-simulation-engineer": "primary",
    "orchestration-physicist": "primary",
    "solver-specialist": "subagent",
    "parameter-sweeper": "subagent",
    "validation-physicist": "subagent",
    "result-analyst": "subagent",
    "schema-explorer": "subagent",
    "reference-librarian": "subagent",
    "worker": "subagent",
    "visualization": "subagent",
}

# Agents that receive ui_selected_model
_UI_MODEL_AGENTS = {"simulation-engineer", "orchestration-physicist"}

# Agents that use category-default model
_CATEGORY_MODEL_AGENTS = {"simulation-engineer", "deep-simulation-engineer"}


def create_builtin_agents(
    config: AiPhysicistConfig,
    available_models: frozenset[str],
    connected_providers: tuple[str, ...],
    ui_selected_model: str | None = None,
) -> dict[str, AgentConfig]:
    disabled = {name.lower() for name in config.disabled_agents}
    metadata_map = _metadata()
    categories = _build_available_categories(config)
    skills = _default_skills()

    available_agents: list[AvailableAgent] = []
    for name, metadata in metadata_map.items():
        if name.lower() in disabled:
            continue
        alias = metadata.prompt_alias or name
        available_agents.append(
            AvailableAgent(name=name, description=f"{alias} — {name.replace('-', ' ')}", metadata=metadata)
        )

    prompts = _build_prompts(available_agents, categories, skills)

    built: dict[str, AgentConfig] = {}
    for name, mode in _AGENT_MODES.items():
        if name.lower() in disabled:
            continue

        category_default_model = None
        if name in _CATEGORY_MODEL_AGENTS:
            category_default_model = config.categories.get("high-fidelity", SimulationCategoryConfig()).model

        resolved = _resolve_model(
            config=config,
            agent_name=name,
            ui_selected_model=ui_selected_model if name in _UI_MODEL_AGENTS else None,
            available_models=available_models,
            connected_providers=connected_providers,
            category_default_model=category_default_model,
        )
        if resolved is None:
            continue

        model, variant = resolved
        metadata = metadata_map.get(name)
        alias = metadata.prompt_alias if metadata else name.replace("-", " ").title()

        override = config.agents.get(name)
        prompt = prompts.get(name, f"You are {alias}.")
        if override and override.prompt_append:
            prompt = f"{prompt}\n\n{override.prompt_append}"

        built[name] = AgentConfig(
            name=name,
            description=f"{alias} agent for numerical simulation workflows.",
            mode=mode,
            model=model,
            prompt=prompt,
            temperature=0.1,
            variant=variant,
            permission={
                tool_name: "deny"
                for tool_name, allowed in get_agent_tool_restrictions(name).items()
                if not allowed
            },
            metadata=metadata,
        )

    return built


def summarize_agents_for_prompt(agents: dict[str, AgentConfig]) -> list[dict[str, str]]:
    return [
        {
            "name": agent.name,
            "alias": agent.metadata.prompt_alias if agent.metadata and agent.metadata.prompt_alias else agent.name,
            "mode": agent.mode,
            "model": agent.model,
            "variant": agent.variant or "default",
        }
        for agent in agents.values()
    ]
