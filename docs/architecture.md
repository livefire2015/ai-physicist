# ai-physicist Architecture Port (from oh-my-opencode)

## Goal

Port orchestration architecture from `oh-my-opencode` into a physics vertical where the execution primitive is a numerical simulation schema.

## Core Mapping

| oh-my-opencode pattern | ai-physicist implementation |
|---|---|
| Plugin bootstrap (`index.ts`) | `ai_physicist/runtime/index.py` |
| Config merge (`plugin-config.ts`) | `ai_physicist/runtime/plugin_config.py` |
| Model cache state (`plugin-state.ts`) | `ai_physicist/runtime/plugin_state.py` |
| Agent registry + fallback chains | `ai_physicist/agents/builtin_agents.py` + `ai_physicist/shared/model_requirements.py` |
| Model resolution pipeline | `ai_physicist/shared/model_resolution.py` |
| Manager composition (`create-managers.ts`) | `ai_physicist/runtime/create_managers.py` |
| Tool registry (`create-tools.ts`) | `ai_physicist/runtime/create_tools.py` |
| Delegation tool (`task`) | `ai_physicist/tools/delegate_simulation.py` (`run_simulation`) |
| Background manager | `ai_physicist/features/background_manager.py` |
| Session continuity | `ai_physicist/features/session_store.py` + `session_id` continuation path |
| Safe hook creation pattern | `ai_physicist/shared/safe_create_hook.py` + `ai_physicist/runtime/create_hooks.py` |
| Plugin interface / hook dispatch | `ai_physicist/runtime/plugin_interface.py` |
| LLM client (litellm) | `ai_physicist/shared/llm_client.py` |
| Pydantic schemas | `ai_physicist/schemas/` (base, validation, serialization, domains) |
| CLI interface | `ai_physicist/cli/` (typer + Rich) |
| Experiment tracking | `ai_physicist/features/experiment_tracker.py` |

## Agent Mapping

| oh-my-opencode | ai-physicist | Alias |
|---|---|---|
| Sisyphus (main orchestrator) | `simulation-engineer` | Newton |
| Hephaestus (autonomous worker) | `deep-simulation-engineer` | Feynman |
| Atlas (plan executor) | `orchestration-physicist` | Laplace |
| Prometheus (specialist) | `solver-specialist` | Euler |
| Metis (pre-analysis) | `parameter-sweeper` | Noether |
| Momus (validator) | `validation-physicist` | Dirac |
| Oracle (advisor) | `result-analyst` | Einstein |
| Explore (data search) | `schema-explorer` | Maxwell |
| Librarian (literature) | `reference-librarian` | Curie |
| Sisyphus-Junior (task executor) | `worker` | Boltzmann |
| Multimodal Looker | `visualization` | Hubble |

## Three-Tier MCP Mapping

| oh-my-opencode MCP layer | ai-physicist mirror |
|---|---|
| Tier 1 Built-in MCPs (`src/mcp`) | `ai_physicist/mcp/index.py` (`solver_core`, `solver_stability`, `solver_uq`) |
| Tier 2 Claude-code MCP loader | `ai_physicist/features/claude_code_mcp_loader.py` |
| Tier 3 Skill MCP loader | `ai_physicist/features/solver_skill_loader.py` |
| Skill MCP manager | `ai_physicist/features/solver_mcp_manager.py` |
| Skill MCP tool surface | `ai_physicist/tools/solver_mcp.py` |

## Sequence: Bootstrap Pipeline

```mermaid
sequenceDiagram
    participant U as User
    participant R as Runtime Factory
    participant C as Config Loader
    participant L as LLMClient
    participant A as Agent Registry
    participant M as Manager Factory
    participant B as Built-in MCP Factory
    participant E as External MCP Loader
    participant S as Skill MCP Loader
    participant T as Tool Factory
    participant H as Hook Factory
    participant I as Runtime Interface

    U->>R: create_ai_physicist_runtime(directory)
    R->>C: load_plugin_config()
    C-->>R: Merged config

    R->>L: discover_available_models()
    L-->>R: available_models, connected_providers
    R->>L: LLMClient(default_model=...)

    R->>A: create_builtin_agents(config, models, providers)
    A-->>R: 11 agents (Newton...Hubble)

    R->>M: create_managers(config, agents, llm_client)
    M->>B: Tier 1 built-ins
    M->>E: Tier 2 .mcp.json compatibility loader
    M->>S: Tier 3 skill MCP loader
    M->>M: Merge precedence: built-ins -> config.mcp -> external -> skill
    M-->>R: session/background/solver-mcp/llm managers

    R->>T: create_tools(config, agents, managers)
    T-->>R: 9 tools (run_simulation...search_results)
    R->>H: create_hooks(config, managers)
    H-->>R: 3-tier hooks (core + continuation + physics)
    R->>I: assemble RuntimeBundle
    I-->>U: AiPhysicistRuntime
```

## Sequence: LLM-Powered Chat Loop

```mermaid
sequenceDiagram
    participant U as User / CLI
    participant RT as AiPhysicistRuntime
    participant SS as SessionStore
    participant LLM as LLMClient (litellm)
    participant TL as Tool Registry
    participant HK as Hooks

    U->>RT: chat_message(message, session_id)
    RT->>RT: _resolve_primary_agent() → Newton
    RT->>SS: get_history(session_id)
    SS-->>RT: recent conversation history
    RT->>RT: _build_user_message(message, history)

    RT->>LLM: run_agent_loop(system_prompt, user_message, tools, tool_executor)

    loop Until LLM returns text (no tool calls)
        LLM-->>RT: tool_call(name, args)
        RT->>HK: tool_before hooks
        RT->>TL: execute tool handler
        RT->>HK: tool_after hooks
        RT->>LLM: feed tool result back
    end

    LLM-->>RT: final text response
    RT->>SS: append(session_id, message, role="user")
    RT->>SS: append(session_id, response, role="assistant")
    RT-->>U: response text
```

## Sequence: MCP-Backed Simulation Execution

```mermaid
sequenceDiagram
    participant O as Orchestrator Agent
    participant IF as AiPhysicistRuntime
    participant HB as Before Hooks
    participant RT as run_simulation Tool
    participant MM as SolverMcpManager
    participant MC as Solver MCP Client
    participant SS as SessionStore
    participant BM as BackgroundManager
    participant HA as After Hooks

    O->>IF: execute_tool(run_simulation, args, session_id)
    IF->>HB: tool_before hooks
    HB-->>IF: validated args

    IF->>RT: execute
    RT->>SS: create/reuse session

    alt run_in_background = false
        RT->>MM: call_tool(run_schema)
        MM->>MC: run_schema(schema, prompt, agent)
        MC-->>MM: metrics + samples
        MM-->>RT: solver payload
        RT-->>IF: sync output + task_metadata(session_id, solver_mcp)
    else run_in_background = true
        RT->>BM: launch/resume task(session_id, prompt)
        BM->>MM: call_tool(run_schema)
        MM->>MC: run_schema
        BM-->>RT: task id + status
        RT-->>IF: background launch output
    end

    IF->>HA: tool_after hooks
    HA-->>IF: verification reminder / transformed output
    IF-->>O: final tool output
```

## Sequence: Multi-Step Campaign (Laplace)

```mermaid
sequenceDiagram
    participant U as User
    participant N as Newton
    participant L as Laplace
    participant BM as BackgroundManager
    participant W as Boltzmann (Worker)
    participant SS as SessionStore

    U->>N: "Run parameter sweep of damping γ from 0 to 2"
    N->>N: Phase 0: classify as "campaign"
    N->>L: delegate to Laplace

    L->>L: Create checkbox plan
    Note over L: - [ ] Define base schema<br/>- [ ] Run γ=0.0 (reference)<br/>- [ ] Run γ=0.5,1.0,1.5,2.0 (parallel)<br/>- [ ] Analyze & compare

    L->>BM: launch parallel group
    par Parallel execution
        BM->>W: run γ=0.0
        BM->>W: run γ=0.5
        BM->>W: run γ=1.0
        BM->>W: run γ=1.5
        BM->>W: run γ=2.0
    end

    W-->>BM: results per γ value
    BM-->>L: all results collected
    L->>L: Verify each result (conservation, convergence)
    L->>SS: Store comparison report
    L-->>N: Final campaign report
    N-->>U: Summary + metrics + comparison
```

## Hook System Architecture

```
Three-Tier Hook Factory:
┌─────────────────────────────────────────────────────────────┐
│ Local (runtime-specific)                                     │
│  tool-argument-guard (validates run_simulation routing)       │
│  continuation-monitor (detects idle sessions with bg tasks)   │
├─────────────────────────────────────────────────────────────┤
│ Tier 1: Core (create_core_hooks.py)                          │
│  parameter-bounds-guard (validate physical ranges)            │
│  result-truncator (cap output at 16K chars)                   │
│  resource-monitor (memory/compute tracking)                   │
├─────────────────────────────────────────────────────────────┤
│ Tier 2: Continuation (create_continuation_hooks.py)          │
│  completion-reminder (remind about bg tasks)                  │
│  stop-guard (max iterations)                                  │
│  background-notify (task completion events)                   │
├─────────────────────────────────────────────────────────────┤
│ Tier 3: Physics (create_physics_hooks.py)                    │
│  conservation-laws (energy/momentum/mass drift)               │
│  convergence-monitor (warn on divergence)                     │
│  stability-guard (CFL check pre-simulation)                   │
│  unit-checker (dimensional analysis pre-simulation)           │
└─────────────────────────────────────────────────────────────┘
```

## Tool System

9 registered tools, filtered by `disabled_tools` config + per-agent restrictions:

| Tool | File | Description |
|------|------|-------------|
| `run_simulation` | `delegate_simulation.py` | MCP-aware simulation delegation |
| `define_simulation` | `define_simulation.py` | Schema creation with validation |
| `modify_parameters` | `modify_parameters.py` | Targeted parameter updates |
| `validate_results` | `validate_results.py` | Conservation + convergence checking |
| `dimensional_analysis` | `dimensional_analysis.py` | Unit consistency |
| `search_results` | `search_results.py` | Search experiments |
| `solver_mcp` | `solver_mcp.py` | Direct MCP operations |
| `background_output` | `background_tools.py` | Read background task output |
| `background_cancel` | `background_tools.py` | Cancel background tasks |

## Architectural Notes

1. Agent-to-model assignment remains dynamic and policy-driven (fallback chains in `model_requirements.py`).
2. MCP solver selection can be explicit (`solver_mcp`) or policy-based (`category.solver_mcp`, `default_solver_mcp`).
3. Session continuity survives sync/background transitions and MCP tool execution.
4. MCP merge precedence directly mirrors `oh-my-opencode`.
5. Numerical simulation schemas replace code generation as the core execution workload.
6. Local/remote transport uses a JSON bridge contract (`op` + payload).
7. `chat_message()` runs a full LLM tool-use loop via litellm — the agent can call tools repeatedly until it produces a final text response.
8. Experiment tracking provides git-like versioning with content-hash addressing for reproducibility.
