---
title: Solver MCP System
summary: The three-tier MCP architecture for pluggable numerical solver backends.
read_when:
  - Adding a new solver backend
  - Understanding how simulations are routed to solvers
  - Configuring external or skill-embedded MCP servers
---

# Solver MCP System

ai-physicist uses the Model Context Protocol (MCP) as its solver abstraction. Numerical backends are MCP servers that expose tools (run simulations), resources (supported schemas), and prompts (recipe templates). This makes the solver layer pluggable without changing agent or tool code.

## Three-Tier Architecture

Solvers are loaded from three sources, merged in order:

### Tier 1: Built-in Solvers

Defined in `ai_physicist/mcp/index.py`. These ship with the package and require no configuration.

| Server | Purpose | Supported Schemas |
|--------|---------|-------------------|
| `solver_core` | Primary numerical execution | `harmonic_oscillator`, `heat_diffusion_1d`, `monte_carlo_pi` |
| `solver_stability` | Stability diagnostics | `harmonic_oscillator`, `heat_diffusion_1d` |
| `solver_uq` | Uncertainty quantification | `monte_carlo_pi`, `harmonic_oscillator` |

`solver_core` is the default. It executes schemas directly using NumPy/SciPy solvers.

`solver_stability` adds the `estimate_stability_margin` tool for CFL and eigenvalue analysis.

`solver_uq` adds the `uq_summary` tool for Monte Carlo ensemble statistics (mean, std, confidence intervals).

### Tier 2: External Servers

Loaded from `~/.claude.json` or `<project>/.mcp.json` via `claude_code_mcp_loader.py`. These follow the standard Claude Code MCP configuration format:

```json
{
  "mcp": {
    "my_fenics_solver": {
      "type": "local",
      "command": ["uv", "run", "python", "tools/fenics_bridge.py"],
      "environment": {
        "SOLVER_MODE": "production"
      }
    }
  }
}
```

Types: `local` (subprocess), `remote` (HTTP POST), `stdio` (SSE).

### Tier 3: Skill-Embedded Solvers

Loaded from skill YAML frontmatter or `<skill_dir>/mcp.json` via `solver_skill_loader.py`. This allows simulation recipes to bundle their own solver backends:

```yaml
---
name: lattice-boltzmann
mcp:
  lattice_solver:
    type: local
    command: ["uv", "run", "python", "solvers/lattice.py"]
---
```

## Bridge Contract

Non-builtin MCP servers communicate via a lightweight JSON protocol over stdin (local) or HTTP POST (remote):

### Requests

```json
{"op": "list_tools"}
{"op": "call_tool", "name": "run_schema", "arguments": {"schema": {...}}}
{"op": "read_resource", "uri": "solver://supported_schemas"}
{"op": "get_prompt", "name": "run_schema_prompt", "arguments": {"schema": "..."}}
```

### Responses

```json
{"tools": [{"name": "run_schema", "description": "...", "input_schema": {...}}]}
{"result": {"kind": "harmonic_oscillator", "metrics": {"energy_drift": 0.001}}}
{"error": "Schema kind 'foo' not supported"}
```

For local servers, `SolverMcpManager` spawns the configured command, writes JSON to stdin, and reads the response from stdout. For remote servers, it POSTs to the configured URL.

## Solver Routing

When `run_simulation` or `delegate_simulation` executes, the solver is chosen by:

1. **Explicit override**: `solver_mcp` argument on the tool call.
2. **Category config**: Each simulation category maps to a solver.
3. **Default**: `config.default_solver_mcp` (defaults to `solver_core`).

Category-to-solver mapping in `config.json`:

```json
{
  "default_solver_mcp": "solver_core",
  "categories": {
    "high-fidelity": {
      "solver_mcp": "solver_stability"
    },
    "uncertainty": {
      "solver_mcp": "solver_uq"
    }
  }
}
```

## The `solver_mcp` Tool

Agents access MCP servers directly via the `solver_mcp` tool, which supports four operations:

```python
@dataclass
class SolverMcpArgs:
    mcp_name: str                         # Which MCP server
    tool_name: str | None = None          # Call a tool
    resource_name: str | None = None      # Read a resource
    prompt_name: str | None = None        # Get a prompt
    arguments: str | dict | None = None   # Operation arguments
    grep: str | None = None               # Filter output by regex
```

Exactly one of `tool_name`, `resource_name`, or `prompt_name` must be set.

## Client Types

`SolverMcpManager` creates the appropriate client based on server type:

| Type | Client | Transport |
|------|--------|-----------|
| `builtin` | `BuiltinSolverMcpClient` | Direct Python call |
| `local` | `LocalProcessBridgeClient` | JSON over stdin/stdout |
| `remote` | `RemoteHttpBridgeClient` | JSON over HTTP POST |

## Disabling Servers

```json
{
  "disabled_mcps": ["solver_uq"]
}
```

Disabled servers are excluded from the merged server list and cannot be invoked by agents.

## Compatibility

The `mcp_compat` config controls which loaders run:

```json
{
  "mcp_compat": {
    "claude_code_loader": true,
    "skill_loader": true
  }
}
```

Set either to `false` to skip that tier entirely.
