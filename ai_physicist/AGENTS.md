# AI_PHYSICIST Knowledge Base

## Overview

Main package entry and orchestration layer for `ai-physicist`. Mirrors the control-plane architecture of `oh-my-opencode/src`: bootstrap sequence, manager composition, tool registry, hook pipeline, LLM-powered agent loop, and CLI interface.

## Structure

```
ai_physicist/
|- __init__.py                        # Public runtime factory export
|- runtime/
|  |- index.py                        # Runtime bootstrap (config -> agents -> managers -> tools -> hooks)
|  |- create_managers.py              # Session/background/solver-mcp/llm manager composition
|  |- create_tools.py                 # Tool registry (9 tools) and filtering
|  |- create_hooks.py                 # Three-tier hook factory (core + continuation + physics)
|  |- plugin_interface.py             # Runtime interface (LLM chat loop + tool execution + events)
|  |- plugin_config.py                # User/project config loading and merge
|  |- plugin_state.py                 # Model-cache state
|  |- config_types.py                 # Config datamodel (Pydantic)
|  |- types.py                        # Shared runtime contracts (Managers, RuntimeBundle, hooks)
|- schemas/
|  |- base.py                         # SimulationSchema, SimulationResult (Pydantic BaseModel)
|  |- validation.py                   # DimensionalAnalyzer, ParameterBoundsChecker
|  |- serialization.py                # YAML save/load, schema_to_yaml, content-hash versioning
|  |- domains/
|     |- classical.py                 # HarmonicOscillatorSchema, PendulumSchema, NBodySchema
|     |- thermodynamics.py            # HeatEquationSchema, DiffusionSchema
|     |- electromagnetic.py           # WavePropagationSchema
|     |- quantum.py                   # SchrodingerSchema
|     |- statistical.py               # IsingModelSchema, MonteCarloSchema
|- agents/
|  |- builtin_agents.py               # 11-agent factory with model fallback resolution
|  |- types.py                        # Agent datamodel and metadata contracts
|  |- dynamic_prompt_builder.py       # Reusable prompt sections (triggers/tables/delegation)
|  |- newton/prompt.py                # Primary orchestrator (Phase 0-3 execution flow)
|  |- feynman/prompt.py               # Autonomous worker (EPDEX loop)
|  |- laplace/prompt.py               # Campaign orchestrator (checkbox plans)
|  |- einstein.py                     # Advisory (Bottom Line / Action Plan format)
|  |- noether.py                      # Pre-analysis (symmetry, dimensional, sanity)
|  |- dirac.py                        # Validator (approval-biased BLOCK/OKAY)
|  |- euler.py                        # Solver specialist (method selection, CFL)
|  |- maxwell.py                      # Data explorer (structured XML results)
|  |- curie.py                        # Reference librarian (citations, benchmarks)
|  |- boltzmann.py                    # Worker (single-task, no delegation)
|  |- hubble.py                       # Visualization (output analysis, plots)
|- mcp/
|  |- index.py                        # Tier 1 built-in solver MCP registry
|  |- types.py                        # MCP config contracts shared by loaders/managers
|- features/
|  |- claude_code_mcp_loader.py       # Tier 2 external MCP compatibility loader
|  |- solver_skill_loader.py          # Tier 3 skill-embedded MCP loader
|  |- solver_mcp_manager.py           # Per-session MCP client lifecycle + operations
|  |- background_manager.py           # Async task orchestration and continuation
|  |- session_store.py                # Session state continuity with role-tagged history
|  |- simulation_runner.py            # Numerical schema execution engine (3 built-in solvers)
|  |- experiment_tracker.py           # Git-like experiment versioning with content hashes
|- hooks/
|  |- types.py                        # Hook protocol types
|  |- create_core_hooks.py            # Tier 1: parameter-bounds, result-truncator, resource-monitor
|  |- create_continuation_hooks.py    # Tier 2: completion-reminder, stop-guard, background-notify
|  |- create_physics_hooks.py         # Tier 3: conservation-laws, convergence, stability, units
|- tools/
|  |- delegate_simulation.py          # Main simulation delegation tool (MCP-aware)
|  |- solver_mcp.py                   # Direct MCP operation tool (tool/resource/prompt)
|  |- background_tools.py             # background_output / background_cancel
|  |- define_simulation.py            # Schema creation with validation
|  |- modify_parameters.py            # Targeted parameter updates
|  |- validate_results.py             # Conservation + convergence checking
|  |- dimensional_analysis.py         # Unit consistency wrapper
|  |- search_results.py               # Search experiments by kind/query/metric
|- shared/
|  |- llm_client.py                   # LLMClient wrapping litellm (multi-provider)
|  |- model_requirements.py           # Agent fallback model policy (11 agents)
|  |- model_resolution.py             # Model resolution pipeline
|  |- agent_tool_restrictions.py      # Per-agent tool deny lists
|  |- safe_create_hook.py             # Safe hook construction pattern
|  |- logger.py                       # Timestamped logging
|- cli/
|  |- app.py                          # typer CLI: chat, run, validate, agents, solvers, experiments
|  |- interactive.py                  # Rich REPL with Newton agent
|  |- batch.py                        # Batch-run from YAML schema files
```

## Bootstrap Steps

1. `load_plugin_config()` - user + project config merge
2. `create_model_cache_state()` - shared model cache state
3. `discover_available_models()` / `providers_from_models()` - litellm model discovery
4. `LLMClient(default_model=...)` - create LLM client
5. `create_builtin_agents()` - 11-agent registry with model fallback chains
6. `create_managers()` - compose session/background/solver-mcp/llm managers
7. Three-tier MCP assembly (inside managers):
   - Tier 1: `create_builtin_solver_mcps()`
   - Tier 2: `load_mcp_configs()`
   - Tier 3: `load_skill_mcp_configs()`
8. `create_tools()` - 9-tool registry + disabled tool filter
9. `create_hooks()` - three-tier hook factory (core + continuation + physics)
10. Build runtime interface via `AiPhysicistRuntime`

## Runtime Interface

`AiPhysicistRuntime` exposes:

- `chat_message(message, session_id)` — Routes through primary agent (Newton) with LLM tool-use loop
- `execute_tool(tool_name, args, session_id)` — Direct tool execution with before/after hooks
- `handle_event(event)` — Dispatch to event hooks
- `export_runtime_config()` — Inspect current config

Chat message lifecycle:
1. Resolve primary agent (Newton / simulation-engineer)
2. Build user message with session history context
3. Run LLM agent loop: system prompt -> LLM -> tool calls -> execute -> feed results -> repeat
4. Append user message and response to session history

Tool execution lifecycle:
1. Run `tool_before` hooks
2. Execute tool handler
3. Run `tool_after` hooks
4. Return transformed output

## MCP Merge Order

1. built-ins
2. config `mcp`
3. external `.mcp.json` loaders
4. skill-loaded MCP servers

This is intentionally the same precedence used by `oh-my-opencode`.
