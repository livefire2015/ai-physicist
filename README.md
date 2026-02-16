# ai-physicist

Multi-model, multi-agent orchestration system for numerical physics simulations. Ports the architecture from `oh-my-opencode` into a physics vertical where the execution primitive is a simulation schema rather than code.

## Quick Start

```bash
uv sync
uv run python main.py chat          # Interactive chat with Newton agent
uv run python main.py run schema.yaml  # Batch-run a simulation
uv run python main.py validate schema.yaml
uv run python main.py agents        # List agents
uv run python main.py solvers       # List MCP solver backends
uv run python main.py experiments   # List tracked experiments
```

- simulate a harmonic oscillator with omega=2 and damping=0.1 for 2000 steps

- run a heat diffusion simulation on a 1D grid with 128 points

- estimate pi using monte carlo with 50000 samples


## Architecture Overview

### Core Mapping

| oh-my-opencode | ai-physicist |
|----------------|-------------|
| Writing code | Defining & running simulation schemas |
| Code file | `SimulationSchema` (Pydantic/YAML) |
| Build/test | Run simulation / validate results |
| LSP diagnostics | Dimensional analysis, unit checking |
| Categories | Physics domains (quick-scan, high-fidelity, inverse-problem, uncertainty) |
| MCP servers | Pluggable numerical solver backends |
| Skills | Simulation recipes (stability checks, UQ reports) |

### 11 Named Agents

| Agent | Alias | Role | Mode |
|-------|-------|------|------|
| `simulation-engineer` | Newton | Primary orchestrator | `primary` |
| `deep-simulation-engineer` | Feynman | Autonomous iterative worker | `primary` |
| `orchestration-physicist` | Laplace | Campaign/sweep orchestrator | `primary` |
| `solver-specialist` | Euler | Numerical method selection | `subagent` |
| `parameter-sweeper` | Noether | Symmetry & pre-analysis | `subagent` |
| `validation-physicist` | Dirac | Conservation law validator | `subagent` |
| `result-analyst` | Einstein | Advisory / decision framework | `subagent` |
| `schema-explorer` | Maxwell | Fast data exploration | `subagent` |
| `reference-librarian` | Curie | Literature & reference search | `subagent` |
| `worker` | Boltzmann | Single-task executor | `subagent` |
| `visualization` | Hubble | Output analysis & plots | `subagent` |

### 9 Tools

| Tool | Description |
|------|-------------|
| `run_simulation` | Run a simulation with MCP-aware solver routing |
| `define_simulation` | Create a schema with dimensional + bounds validation |
| `modify_parameters` | Targeted parameter updates with re-validation |
| `validate_results` | Conservation laws, convergence, NaN/Inf checks |
| `dimensional_analysis` | Unit consistency checking |
| `search_results` | Search past experiments by kind/query/metric |
| `solver_mcp` | Direct MCP tool/resource/prompt operations |
| `background_output` | Read background task output |
| `background_cancel` | Cancel background tasks |

### Three-Tier Hook System

| Tier | Hooks |
|------|-------|
| Core | `parameter-bounds-guard`, `result-truncator`, `resource-monitor` |
| Continuation | `completion-reminder`, `stop-guard`, `background-notify` |
| Physics | `conservation-laws`, `convergence-monitor`, `stability-guard`, `unit-checker` |

Plus two local hooks: `tool-argument-guard`, `continuation-monitor`.

### Three-Tier MCP Solver System

1. **Tier 1 Built-ins** (`ai_physicist/mcp/`): `solver_core`, `solver_stability`, `solver_uq`
2. **Tier 2 External** (`claude_code_mcp_loader.py`): loads from `~/.claude.json`, `.mcp.json`
3. **Tier 3 Skill-embedded** (`solver_skill_loader.py`): reads skill YAML frontmatter + `mcp.json`

### Pydantic Schemas

Simulation schemas are Pydantic `BaseModel` subclasses with YAML serialization:

- `SimulationSchema` / `SimulationResult` (base)
- Domain schemas: `HarmonicOscillatorSchema`, `PendulumSchema`, `NBodySchema`, `HeatEquationSchema`, `DiffusionSchema`, `WavePropagationSchema`, `SchrodingerSchema`, `IsingModelSchema`, `MonteCarloSchema`
- Validation: `DimensionalAnalyzer`, `ParameterBoundsChecker`

### LLM Integration

Uses `litellm` for multi-provider LLM calls (Anthropic, OpenAI, Google). The `chat_message()` method on `AiPhysicistRuntime` runs a full agent loop: LLM -> tool calls -> execute -> feed results -> repeat.

### Experiment Tracking

Git-like versioning for simulation experiments with content-hash addressing. Save schema + result pairs, list/filter/compare experiments.

## Package Knowledge Base

- [`ai_physicist/AGENTS.md`](ai_physicist/AGENTS.md) — Package structure
- [`ai_physicist/agents/AGENTS.md`](ai_physicist/agents/AGENTS.md) — Agent registry details
- [`docs/architecture.md`](docs/architecture.md) — Architecture mapping and sequence diagrams

## Config

`~/.ai-physicist/config.json` or `<project>/.ai-physicist/config.json`:

```json
{
  "default_solver_mcp": "solver_core",
  "disabled_mcps": [],
  "mcp_compat": {
    "claude_code_loader": true,
    "skill_loader": true
  },
  "categories": {
    "high-fidelity": {
      "solver_mcp": "solver_stability"
    },
    "uncertainty": {
      "solver_mcp": "solver_uq"
    }
  },
  "mcp": {
    "my_local_solver": {
      "type": "local",
      "command": ["uv", "run", "python", "tools/my_solver_bridge.py"],
      "environment": {
        "SOLVER_MODE": "production"
      }
    }
  }
}
```

## Local/Remote Bridge Contract

For non-builtin MCP servers, `SolverMcpManager` uses a lightweight JSON bridge:

- Local servers: execute configured command and send JSON via stdin.
- Remote servers: `POST` JSON to configured `url`.

```json
{ "op": "list_tools" }
{ "op": "call_tool", "name": "run_schema", "arguments": { "...": "..." } }
```
