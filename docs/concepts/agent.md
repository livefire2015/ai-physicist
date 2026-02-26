---
title: Agents
summary: The 11 named agents, their roles, modes, and tool restrictions.
read_when:
  - Adding or modifying an agent
  - Understanding which agent handles a given task
  - Configuring per-agent model or tool restrictions
---

# Agents

ai-physicist ships with 11 built-in agents organized into two modes: **primary** agents that users interact with directly, and **subagents** that primary agents delegate to for specialized work.

Each agent has a physicist alias used in prompts and logs.

## Primary Agents

Primary agents own the user-facing conversation. They receive the initial message, orchestrate tool calls, and decide when to delegate.

| Agent | Alias | Role |
|-------|-------|------|
| `simulation-engineer` | Newton | Default orchestrator. Routes to tools and subagents. |
| `deep-simulation-engineer` | Feynman | Autonomous iterative refinement. Runs multi-step simulation loops without prompting. |
| `orchestration-physicist` | Laplace | Campaign and parameter sweep orchestration. Coordinates multi-run experiments. |

Newton is the default. When you run `uv run python main.py chat`, Newton handles the conversation unless you explicitly select another agent.

## Subagents

Subagents are spawned by primary agents via the `delegate_simulation` tool. They cannot be invoked directly by the user.

| Agent | Alias | Role |
|-------|-------|------|
| `solver-specialist` | Euler | Numerical method selection and stability analysis |
| `parameter-sweeper` | Noether | Symmetry detection and pre-analysis |
| `validation-physicist` | Dirac | Conservation law and convergence validation |
| `result-analyst` | Einstein | Advisory analysis and decision framework |
| `schema-explorer` | Maxwell | Fast schema and data exploration |
| `reference-librarian` | Curie | Literature and reference search |
| `worker` | Boltzmann | Single-task executor (the general-purpose workhorse) |
| `visualization` | Hubble | Output analysis and plot generation |

## Agent Configuration

Agents are defined as `AgentConfig` dataclasses in `ai_physicist/agents/builtin_agents.py`:

```python
@dataclass
class AgentConfig:
    name: str              # "simulation-engineer"
    description: str
    mode: AgentMode        # "primary" or "subagent"
    model: str             # LLM model identifier
    prompt: str            # Full system prompt
    temperature: float = 0.1
    permission: dict[str, str] = {}  # Tool restrictions
    metadata: AgentPromptMetadata | None = None
```

Each agent also carries `AgentPromptMetadata` with delegation triggers, cost tier, and category:

```python
@dataclass(frozen=True)
class AgentPromptMetadata:
    category: AgentCategory   # "exploration", "specialist", "advisor", "utility"
    cost: AgentCost           # "FREE", "CHEAP", "EXPENSIVE"
    triggers: tuple[DelegationTrigger, ...]
    use_when: tuple[str, ...] = ()
    avoid_when: tuple[str, ...] = ()
    prompt_alias: str | None = None
```

## Tool Restrictions

Subagents have restricted tool access defined in `ai_physicist/shared/agent_tool_restrictions.py`. The key restriction: **subagents cannot call `run_simulation` directly**. They must work through a primary agent that delegates to them.

This prevents infinite delegation loops and ensures simulation execution is always orchestrated by a primary agent that manages the full lifecycle (schema creation, execution, validation, experiment tracking).

## Model Resolution

Each agent's model is resolved through a priority pipeline:

1. **UI-selected model** (from `--model` CLI flag)
2. **User config override** (per-agent in `config.json`)
3. **Category default** (e.g., `high-fidelity` uses a stronger model)
4. **Agent fallback chain** (per-agent defaults)
5. **System default** (`openai/gpt-5.2`)

Primary agents (Newton, Laplace) respect the UI-selected model. Feynman and category-specific agents use category defaults.

See [Model Providers](/docs/concepts/model-providers) for provider configuration.

## Delegation Depth

Delegation is capped at `_MAX_DELEGATION_DEPTH = 4` to prevent runaway recursion. Each delegation increments the depth counter passed through `ToolContext`.

See [Agent Loop](/docs/concepts/agent-loop) for the execution flow.
