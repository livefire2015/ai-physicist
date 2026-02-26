---
title: Hooks
summary: The three-tier hook system that intercepts tool calls for validation, safety, and physics checks.
read_when:
  - Adding a new hook
  - Debugging why a tool call was blocked or output was modified
  - Understanding the physics guardrails
---

# Hooks

Hooks intercept tool execution at two points: **before** (can block) and **after** (can transform output). They are organized into three tiers by concern, plus two local runtime hooks.

## Hook Protocols

Defined in `ai_physicist/hooks/types.py`:

```python
class ToolBeforeHook(Protocol):
    def __call__(self, tool_name: str, args: dict[str, Any], session_id: str) -> None:
        """Raise ValueError to block execution. The error message becomes the tool result."""

class ToolAfterHook(Protocol):
    def __call__(self, tool_name: str, args: dict[str, Any], output: str, session_id: str) -> str:
        """Return the (possibly transformed) output string."""

class EventHook(Protocol):
    def __call__(self, event: dict[str, Any]) -> None:
        """React to session lifecycle events (session.idle, session.error, etc.)."""
```

## Execution Order

During tool execution in the [Agent Loop](/docs/concepts/agent-loop):

1. All `tool_before` hooks run in registration order. Any can `raise ValueError` to block.
2. The tool handler executes.
3. All `tool_after` hooks run in registration order. Each receives and returns the output, forming a pipeline.

## Tier 1: Core Hooks

Defined in `ai_physicist/hooks/create_core_hooks.py`. These enforce fundamental safety regardless of physics domain.

| Hook | Type | What It Does |
|------|------|--------------|
| `parameter-bounds-guard` | before | Blocks `run_simulation` and `define_simulation` if parameters fall outside physical bounds (e.g., `dt < 1e-15` or `omega > 1e18`). |
| `result-truncator` | after | Truncates tool output exceeding 16 KB to prevent context window overflow. |
| `resource-monitor` | after | Warns when simulations take longer than 30 seconds. |

The bounds guard uses `_PARAMETER_BOUNDS` from the validation module. See [Simulation Schema](/docs/concepts/simulation-schema#validation-pipeline).

## Tier 2: Continuation Hooks

Defined in `ai_physicist/hooks/create_continuation_hooks.py`. These manage agent loop behavior and background tasks.

| Hook | Type | What It Does |
|------|------|--------------|
| `completion-reminder` | after | Reminds the agent to complete multi-step tasks after tool results. |
| `stop-guard` | before | Prevents infinite loops by tracking call counts per session. |
| `background-notify` | event | Notifies when a background simulation task completes. |

## Tier 3: Physics Hooks

Defined in `ai_physicist/hooks/create_physics_hooks.py`. These encode domain-specific physics knowledge.

| Hook | Type | What It Does |
|------|------|--------------|
| `conservation-laws` | after | Checks energy, mass, and momentum conservation in simulation results. Appends `<physics-warning>` tags to output when violations exceed thresholds. |
| `convergence-monitor` | after | Inspects `convergence_history` for divergence patterns. Warns if residuals grow instead of shrinking. |
| `stability-guard` | before | Computes CFL numbers for parabolic/wave equations and blocks execution if the chosen `dt`/`dx` violates stability limits for the numerical method. |
| `unit-checker` | before | Runs dimensional analysis on the schema before execution. Warns on inconsistencies but does not block (natural unit systems intentionally suppress dimensions). |

### CFL Stability Check

The stability guard knows method-specific CFL limits:

```python
CFL_LIMITS = {
    "explicit_euler": 0.5,
    "crank_nicolson": 1.0,   # Unconditionally stable but accuracy degrades
    "rk4": 0.5,
    "implicit_euler": float("inf"),  # Unconditionally stable
}
```

For heat/diffusion equations: `CFL = alpha * dt / dx^2`. If `CFL > limit`, the hook raises `ValueError` with a message telling the agent to reduce `dt` or increase `dx`.

### Conservation Law Thresholds

```python
ENERGY_CONSERVING = {"harmonic_oscillator", "pendulum", "n_body"}
MASS_CONSERVING = {"heat_diffusion_1d", "diffusion"}
```

Energy drift > 1% triggers a warning. The warning is appended to the tool output (not blocking), so the agent can decide whether to re-run with tighter parameters.

## Local Runtime Hooks

Defined in `ai_physicist/runtime/create_hooks.py`, these are runtime-specific rather than domain-specific:

| Hook | Type | What It Does |
|------|------|--------------|
| `tool-argument-guard` | before | Ensures `run_simulation` calls include either `category` or `subagent_type` for proper routing. |
| `continuation-monitor` | event | Watches for idle sessions that have pending background tasks. |

## Configuration

Hooks can be disabled per-project in `config.json`:

```json
{
  "disabled_hooks": ["convergence-monitor", "unit-checker"]
}
```

Each hook factory checks `is_hook_enabled(hook_name)` before registering.

## Design Notes

Hooks follow a deliberate pattern: **before hooks that parse schemas silently return on parse failure**. This is intentional -- if the schema can't be parsed, the hook has nothing to guard against, and the tool handler itself will produce the parse error. The hook layer does not duplicate error reporting.

Physics after-hooks (conservation, convergence) **warn but don't block**. They append structured tags to the output so the LLM can reason about the violation. Only before-hooks (bounds, stability, arguments) can block execution.
