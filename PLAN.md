ai-physicist: Multi-Model Multi-Agent Physics Simulation System
Context
ai-physicist ports the multi-model multi-agent orchestration patterns from oh-my-opencode (a TypeScript OpenCode plugin) to a vertical use case for physicists. The core architectural mapping:

oh-my-opencode	ai-physicist
Writing code	Defining & running numerical simulations
Code file	Simulation schema (Pydantic/YAML)
Build/test	Run simulation / validate results
LSP diagnostics	Dimensional analysis, unit checking
Categories	Physics domains (quick-scan, high-fidelity, inverse-problem, uncertainty)
MCP servers	Pluggable numerical solver backends
Skills	Simulation recipes (stability checks, UQ reports, publication figures)
Current State (What Already Exists)
The repo has a substantial foundation:

Runtime pipeline (fully ported from oh-my-opencode):

runtime/index.py — 10-step bootstrap: config → state → agents → managers → tools → hooks → interface
runtime/plugin_config.py — User + project config merge with deep merge
runtime/config_types.py — Config dataclasses with categories, MCP, experimental flags
runtime/plugin_state.py — ModelCacheState
runtime/create_managers.py — SessionStore + BackgroundManager + SolverMcpManager + config handler
runtime/create_tools.py — Tool registry with disabled-tool filtering + MCP tools
runtime/create_hooks.py — Three hooks: tool-argument-guard, simulation-completion-reminder, continuation-monitor
runtime/plugin_interface.py — AiPhysicistRuntime with execute_tool/chat_message/handle_event
Agent system (9 agents, all inline in builtin_agents.py):

simulation-engineer (primary), deep-simulation-engineer (primary), orchestration-physicist (primary)
solver-specialist, parameter-sweeper, validation-physicist, result-analyst (subagent)
schema-explorer, reference-librarian (subagent, exploration)
Full model fallback chains, dynamic prompt builder, agent metadata
MCP system (Phase 6 — fully implemented):

mcp/index.py — 3 builtin solvers: solver_core, solver_stability, solver_uq
mcp/types.py — McpScope, RawClaudeCodeMcpServer, McpLocalConfig, McpRemoteConfig, McpBuiltinConfig, LoadedMcpServer
features/claude_code_mcp_loader.py — Tier 2: loads from ~/.claude.json, .mcp.json (env var expansion)
features/solver_skill_loader.py — Tier 3: loads from skill YAML frontmatter + skill/mcp.json
features/solver_mcp_manager.py — Thread-safe client pool: BuiltinSolverMcpClient, LocalProcessBridgeClient, RemoteHttpBridgeClient
tools/solver_mcp.py — Direct MCP tool/resource/prompt executor
tools/delegate_simulation.py — Enhanced with solver_mcp parameter routing
Execution & features:

features/simulation_runner.py — 3 built-in solvers: harmonic_oscillator, heat_diffusion_1d, monte_carlo_pi
features/background_manager.py — Thread-safe concurrent task queue
features/session_store.py — Session continuity with history
tools/background_tools.py — background_output + background_cancel
Shared utilities:

shared/model_resolution.py — Full fallback pipeline (UI → user → category → fallback → system)
shared/model_requirements.py — Per-agent model requirements with provider fallback
shared/agent_tool_restrictions.py — Per-agent tool deny lists
shared/safe_create_hook.py — Graceful hook creation with error isolation
shared/logger.py — Timestamped logging
Architecture Sequence Diagrams
Bootstrap Pipeline

create_ai_physicist_runtime(directory)
│
├─ Step 1: setup_litellm()              # API keys, provider discovery
├─ Step 2: load_plugin_config()          # User + project YAML merge → Pydantic
├─ Step 3: create_model_cache_state()    # Context limits, model availability
├─ Step 4: discover_available_models()   # litellm.get_model_list()
│
├─ Step 5: create_builtin_agents()       # 11 agents with fallback resolution
│   ├─ Primary: Newton, Feynman, Laplace
│   ├─ Consultants: Einstein, Noether, Dirac, Euler
│   ├─ Exploration: Maxwell, Curie
│   └─ Workers: Boltzmann, Hubble
│
├─ Step 6: create_managers()
│   ├─ SessionStore
│   ├─ BackgroundManager
│   ├─ SolverMcpManager              # ✓ Already implemented (3-tier merge)
│   └─ ExperimentTracker              # NEW
│
├─ Step 7: create_tools()
│   ├─ Built-in tools (define_simulation, run_simulation, etc.)
│   ├─ MCP solver tools               # ✓ Already integrated (solver_mcp)
│   └─ Filter by disabled_tools + per-agent restrictions
│
├─ Step 8: create_hooks()
│   ├─ Core: resource_monitor, checkpoint, parameter_bounds_guard
│   ├─ Continuation: plan_continuation, stop_guard
│   └─ Physics: conservation_laws, convergence, stability, unit_checker
│
└─ Step 9: AiPhysicistRuntime          # CLI handlers + library API
Simulation Execution Flow

User: "Simulate a damped harmonic oscillator with ω=2, γ=0.1"
    │
    ▼
Newton (orchestrator, claude-opus-4-6)
    ├── Phase 0: Intent Gate → classify as "explicit single simulation"
    ├── Phase 1: Physics Pre-Check
    │   └── dimensional_analysis(ω=2 rad/s, γ=0.1 /s) ✓
    ├── Phase 2: Delegate
    │   └── delegate_task(
    │         category="quick-scan",
    │         prompt="6-section delegation prompt...",
    │         schema={kind: "harmonic_oscillator", ...}
    │       )
    │       │
    │       ▼
    │   Boltzmann (worker, claude-sonnet-4-5)
    │       ├── define_simulation(schema)
    │       ├── run_simulation(solver_mcp="solver_core")
    │       │       └── MCP: solver_core.solve_ode()
    │       ├── validate_results(conservation_laws=["energy"])
    │       └── return metrics + timeseries
    │
    ├── Phase 3: Verify
    │   ├── Hook: conservation_laws → energy drift < 1%? ✓
    │   ├── Hook: convergence_monitor → converged? ✓
    │   └── Hook: unit_checker → dimensions consistent? ✓
    │
    └── Return: summary + metrics + session_id for continuation
Multi-Step Campaign (Laplace)

User: "Run a parameter sweep of damping γ from 0 to 2, compare energy decay rates"
    │
    ▼
Newton → classify as "campaign" → delegate to Laplace
    │
    ▼
Laplace (atlas analog, claude-sonnet-4-5)
    ├── Step 0: Register plan in notepad
    ├── Step 1: Create plan
    │   - [ ] Define base schema (harmonic oscillator)
    │   - [ ] Run γ=0.0 (undamped reference)
    │   - [ ] Run γ=0.5, 1.0, 1.5, 2.0 (parallel group)
    │   - [ ] Analyze energy decay rates
    │   - [ ] Generate comparison visualization
    │
    ├── Step 2: Execute (parallel where possible)
    │   ├── delegate_task(Boltzmann, γ=0.0)  ─┐
    │   ├── delegate_task(Boltzmann, γ=0.5)  ─┤ parallel via
    │   ├── delegate_task(Boltzmann, γ=1.0)  ─┤ BackgroundManager
    │   ├── delegate_task(Boltzmann, γ=1.5)  ─┤
    │   └── delegate_task(Boltzmann, γ=2.0)  ─┘
    │
    ├── Step 3: Verify each result
    │   └── Read notepad, check conservation, update learnings
    │
    └── Step 4: Final report with comparison
MCP Solver Architecture (✓ Implemented)

Three-Tier Merge Pipeline:
┌─────────────────────────┐
│ Tier 1: Builtin         │  mcp/index.py
│  solver_core             │  (harmonic_oscillator, heat_diffusion, monte_carlo)
│  solver_stability        │
│  solver_uq              │
├─────────────────────────┤
│ Tier 2: Claude Code MCP │  features/claude_code_mcp_loader.py
│  ~/.claude.json          │  (http/sse/stdio → remote/local)
│  .mcp.json              │  (env var expansion: ${VAR})
├─────────────────────────┤
│ Tier 3: Skill-Embedded  │  features/solver_skill_loader.py
│  SKILL.md frontmatter    │  (skill-user, skill-project scopes)
│  skill/mcp.json          │
└─────────────────────────┘
         │
         ▼
   SolverMcpManager (features/solver_mcp_manager.py)
   ├── BuiltinSolverMcpClient
   ├── LocalProcessBridgeClient
   └── RemoteHttpBridgeClient
         │
         ▼
   Tools: solver_mcp (direct) + run_simulation (integrated)
Implementation Plan (Remaining Work)
Phase 1: Pydantic Schemas + Config Upgrade
Goal: Replace dataclass schemas with Pydantic models, support YAML config.

Files to create:

ai_physicist/schemas/__init__.py
ai_physicist/schemas/base.py — SimulationSchema, SimulationResult, DimensionalQuantity, BoundaryCondition, InitialCondition, NumericalMethod, ConvergenceCriteria as Pydantic BaseModel subclasses
ai_physicist/schemas/validation.py — DimensionalAnalyzer (check unit consistency), ParameterBoundsChecker (physical range validation)
ai_physicist/schemas/serialization.py — YAML save/load with content-hash versioning
ai_physicist/schemas/domains/__init__.py
ai_physicist/schemas/domains/classical.py — HarmonicOscillatorSchema, PendulumSchema, NBodySchema
ai_physicist/schemas/domains/thermodynamics.py — HeatEquationSchema, DiffusionSchema
ai_physicist/schemas/domains/electromagnetic.py — WavePropagationSchema
ai_physicist/schemas/domains/quantum.py — SchrodingerSchema
ai_physicist/schemas/domains/statistical.py — IsingModelSchema, MonteCarloSchema
Files to modify:

runtime/config_types.py — Replace plain dataclasses with Pydantic BaseModel (preserving MCP config types)
runtime/plugin_config.py — Add YAML loading support (.ai-physicist/config.yaml)
features/simulation_runner.py — Use new Pydantic SimulationSchema
pyproject.toml — Add: pydantic, pyyaml, numpy, scipy
Phase 2: litellm Integration
Goal: Real LLM calls through litellm for multi-model agent execution.

Files to create:

ai_physicist/shared/llm_client.py — LLMClient class wrapping litellm: chat_completion(model, messages, tools, temperature, thinking_config), model discovery via litellm.get_model_list(), provider detection
Files to modify:

runtime/index.py — Use litellm for model discovery instead of _default_available_models() hardcoded list
runtime/plugin_interface.py — chat_message() routes through LLM with agent system prompt, tool definitions as JSON schema, and conversation history; implements tool-use loop (LLM → tool call → execute → feed result → repeat)
runtime/types.py — Add LLMClient to Managers and RuntimeBundle
tools/delegate_simulation.py — execute() runs full agent loop: system prompt → LLM → tool calls → execute tools → feed results → repeat until agent says "done"
pyproject.toml — Add: litellm
Phase 3: Agent Prompt System
Goal: Full physics-domain agent prompts with named agents. Refactor from inline to individual modules.

Agent naming (mapping from current generic names):

Current name	New name	oh-my-opencode analog
simulation-engineer	Newton	Sisyphus (main orchestrator)
deep-simulation-engineer	Feynman	Hephaestus (autonomous worker)
orchestration-physicist	Laplace	Atlas (plan executor)
solver-specialist	Euler	Prometheus/specialist (solver selection)
validation-physicist	Dirac	Momus (validator)
result-analyst	Einstein	Oracle (advisor)
parameter-sweeper	Noether	Metis (pre-analysis)
schema-explorer	Maxwell	Explore (data search)
reference-librarian	Curie	Librarian (literature)
NEW: worker agent	Boltzmann	Sisyphus-Junior (task executor)
NEW: visualization	Hubble	Multimodal Looker
Files to create:

ai_physicist/agents/newton/ — __init__.py, agent.py, prompt.py
Prompt: Phase 0 intent gate (trivial/exploratory/campaign/deep/ambiguous), Phase 1 physics pre-check (units, parameter sanity), Phase 2 delegation with mandatory 6-section format (TASK, EXPECTED OUTCOME, REQUIRED TOOLS, MUST DO, MUST NOT DO, CONTEXT), Phase 3 verification
ai_physicist/agents/feynman/ — __init__.py, agent.py, prompt.py
Prompt: Explore-first methodology, keep-going-until-done, EXPLORE→PLAN→DECIDE→EXECUTE→VERIFY loop, max 3 approaches before asking
ai_physicist/agents/laplace/ — __init__.py, agent.py, prompt.py, notepad.py
Prompt: Plan decomposition into checkboxes, notepad system (.ai-physicist/notepads/), parallel execution groups, verification per step, boulder state persistence
ai_physicist/agents/einstein.py — Read-only advisor: decision framework (bias toward simplicity), output structure (Bottom line + Action plan + Effort estimate), triggers: "2+ failed solvers", "numerical instability"
ai_physicist/agents/noether.py — Pre-analysis: symmetry identification, conservation law detection, constraint extraction, dimensional pre-flight, "AI slop" detection (nonsensical parameters)
ai_physicist/agents/dirac.py — Validator: approval-biased (OKAY by default), blocking issues only (schema doesn't exist, contradictory BCs, impossible convergence criteria)
ai_physicist/agents/euler.py — Solver selection: stability analysis (CFL, von Neumann), method recommendations (explicit vs implicit, RK4 vs BDF), adaptive step size
ai_physicist/agents/maxwell.py — Data explorer: search experiments/, structured <results> blocks with <files>, <answer>, <next_steps>, parallel tool execution
ai_physicist/agents/curie.py — Literature: search arXiv, textbooks, benchmarks; cite with equation numbers and parameter values; date-aware (current year in searches)
ai_physicist/agents/boltzmann.py — Task executor: per-category config, single-task focus, can use Maxwell/Curie in background, cannot delegate further
ai_physicist/agents/hubble.py — Visualization: analyze simulation output, describe plot patterns, detect anomalies