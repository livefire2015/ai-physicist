# Agents Knowledge Base

## Overview

Agent registry for numerical simulation workflows. 11 named agents organized into four tiers, each with dedicated prompt modules, model fallback chains, and tool restriction policies.

## Agent Hierarchy

### Primary Agents (orchestrators, expensive models)

| Agent | Alias | oh-my-opencode analog | Role |
|-------|-------|----------------------|------|
| `simulation-engineer` | Newton | Sisyphus | Primary orchestrator — intent gate, physics pre-check, delegation, verification |
| `deep-simulation-engineer` | Feynman | Hephaestus | Autonomous iterative worker — EPDEX loop (Explore/Plan/Decide/Execute/Verify) |
| `orchestration-physicist` | Laplace | Atlas | Campaign orchestrator — checkbox plans, parallel execution groups |

### Consultant Agents (specialists, mixed costs)

| Agent | Alias | oh-my-opencode analog | Role |
|-------|-------|----------------------|------|
| `solver-specialist` | Euler | Prometheus | Numerical method selection, CFL analysis, stability |
| `parameter-sweeper` | Noether | Metis | Symmetry identification, dimensional pre-flight, "AI slop" detection |
| `validation-physicist` | Dirac | Momus | Approval-biased validator — BLOCK/OKAY verdict |
| `result-analyst` | Einstein | Oracle | Advisory — Bottom Line / Analysis / Action Plan / Effort Estimate |

### Exploration Agents (search & retrieval)

| Agent | Alias | oh-my-opencode analog | Role |
|-------|-------|----------------------|------|
| `schema-explorer` | Maxwell | Explore | Fast data search with structured XML results |
| `reference-librarian` | Curie | Librarian | Literature references, citations, published benchmarks |

### Worker / Utility Agents

| Agent | Alias | oh-my-opencode analog | Role |
|-------|-------|----------------------|------|
| `worker` | Boltzmann | Sisyphus-Junior | Single-task executor — cannot delegate further |
| `visualization` | Hubble | Multimodal Looker | Output analysis, plot descriptions, anomaly detection |

## Prompt Modules

Each agent has a dedicated prompt file:

- `newton/prompt.py` — Phase 0 intent gate (trivial/exploratory/campaign/deep/ambiguous), Phase 1 physics pre-check, Phase 2 delegation (6-section format: TASK/EXPECTED OUTCOME/REQUIRED TOOLS/MUST DO/MUST NOT DO/CONTEXT), Phase 3 verification. Uses `.format()` for dynamic sections.
- `feynman/prompt.py` — EPDEX loop, 3-attempt failure recovery, keep-going-until-done methodology
- `laplace/prompt.py` — Checkbox plan decomposition, parallel execution groups, notepad persistence
- `einstein.py` — Read-only advisor, bias toward simplicity
- `noether.py` — Conservation law checklist, dimensional analysis, parameter sanity checks
- `dirac.py` — Blocking issues only (missing schema, contradictory BCs, impossible convergence)
- `euler.py` — Method selection matrix (explicit vs implicit, RK4 vs BDF), adaptive step size
- `maxwell.py` — Parallel tool execution, `<results>` XML blocks
- `curie.py` — Physics reference library with numerical values, date-aware searches
- `boltzmann.py` — Per-category config, can use Maxwell/Curie in background
- `hubble.py` — Timeseries/spatial/statistical analysis patterns

## Core Files

- `builtin_agents.py` — 11-agent factory: metadata, prompt assembly, model fallback resolution, `AGENT_ALIASES` mapping
- `types.py` — `AgentConfig`, `AgentPromptMetadata`, `AvailableAgent`, `AvailableCategory`, `AvailableSkill`, `DelegationTrigger`
- `dynamic_prompt_builder.py` — Reusable prompt sections: `build_key_triggers_section`, `build_tool_selection_table`, `build_delegation_table`, `build_category_skill_guide`

## Tool Restrictions

Enforced through `shared/agent_tool_restrictions.py`:

- `worker` (Boltzmann): cannot use `delegate_simulation`
- `visualization` (Hubble): cannot use `run_simulation` or `delegate_simulation`
- All other agents: full tool access

## MCP-Aware Delegation

- `run_simulation` routes by explicit `solver_mcp` or by category-level defaults
- Default category mapping:
  - `quick-scan` -> `solver_core`
  - `high-fidelity` -> `solver_stability`
  - `uncertainty` -> `solver_uq`
- `solver_mcp` tool available for direct MCP tool/resource/prompt operations

## Key Patterns

- Factory-like registry with per-agent model fallback chains
- Primary vs subagent mode split
- Named aliases (Newton, Feynman, etc.) for prompt-friendly references
- Dynamic prompt sections generated from runtime context (injected into Newton's template)
- Backward compatibility: old agent names used internally, new aliases in prompts
