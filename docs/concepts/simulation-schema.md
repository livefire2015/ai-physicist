---
title: Simulation Schema
summary: Pydantic models that define, validate, and serialize simulation configurations.
read_when:
  - Adding a new simulation domain
  - Understanding schema validation (dimensional analysis, bounds)
  - Working with YAML schema files
---

# Simulation Schema

Every simulation in ai-physicist starts with a `SimulationSchema` -- a Pydantic `BaseModel` that describes what to simulate, with what parameters, using which numerical method, under which boundary and initial conditions.

Schemas are the execution primitive. Where a coding agent edits files, this system defines and runs schemas.

## Core Schema

Defined in `ai_physicist/schemas/base.py`:

```python
class SimulationSchema(BaseModel):
    kind: str                     # "harmonic_oscillator", "heat_diffusion_1d", etc.
    description: str | None = None
    unit_system: UnitSystem = UnitSystem.SI
    parameters: dict[str, DimensionalQuantity | float | int]
    equations: list[str] = []     # LaTeX or symbolic
    boundary_conditions: list[BoundaryCondition] = []
    initial_conditions: InitialCondition | None = None
    method: NumericalMethod | None = None
    convergence: ConvergenceCriteria | None = None
    domain: dict[str, Any] = {}   # Spatial/temporal domain spec
    metadata: dict[str, Any] = {} # Version, author, tags
```

The schema is intentionally flat: `parameters` is a dict of names to values (or `DimensionalQuantity` for unit-aware values), not nested domain-specific types. This keeps the LLM interface simple -- agents construct schemas as JSON dicts.

## Supporting Types

### DimensionalQuantity

A value with optional unit and dimension annotations:

```python
class DimensionalQuantity(BaseModel):
    value: float
    unit: str | None = None         # "m/s", "kg", "J"
    dimensions: str | None = None   # "[length]/[time]", "[mass]"
```

Used by `dimensional_analysis` to check unit consistency across parameters.

### NumericalMethod

```python
class NumericalMethod(BaseModel):
    type: str          # "explicit_euler", "rk4", "crank_nicolson", "verlet", "bdf"
    order: int | None = None
    adaptive: bool = False
    stability_limit: float | None = None  # CFL number
```

The `stability-guard` hook reads `method.type` to determine CFL thresholds.

### BoundaryCondition and InitialCondition

```python
class BoundaryCondition(BaseModel):
    type: Literal["dirichlet", "neumann", "periodic", "absorbing", "reflecting"]
    location: str    # "left", "right", "all"
    value: float = 0.0

class InitialCondition(BaseModel):
    type: str        # "gaussian", "step", "sinusoidal", "uniform"
    parameters: dict[str, Any]
```

### ConvergenceCriteria

```python
class ConvergenceCriteria(BaseModel):
    metric: str = "residual"     # "residual", "energy_drift", "steady_state"
    tolerance: float = 1e-6
    max_iterations: int = 10000
    check_interval: int = 100
```

## SimulationResult

The output counterpart to `SimulationSchema`:

```python
class SimulationResult(BaseModel):
    kind: str
    schema_hash: str | None = None
    summary: str
    metrics: dict[str, float] = {}
    samples: list[float] = []
    timeseries: dict[str, list[float]] = {}
    convergence_history: list[float] = []
    conservation_checks: dict[str, float] = {}
    warnings: list[str] = []
    solver_info: dict[str, Any] = {}
```

Results carry `conservation_checks` (energy drift, mass balance) that the `conservation-laws` hook inspects after execution.

## Domain-Specific Factories

Rather than requiring agents to construct full schemas from scratch, factory functions create pre-configured schemas for common simulation types:

| Factory | Module | Kind |
|---------|--------|------|
| `HarmonicOscillatorSchema()` | `domains/classical.py` | `harmonic_oscillator` |
| `PendulumSchema()` | `domains/classical.py` | `pendulum` |
| `NBodySchema()` | `domains/classical.py` | `n_body` |
| `HeatEquationSchema()` | `domains/thermodynamics.py` | `heat_diffusion_1d` |
| `DiffusionSchema()` | `domains/thermodynamics.py` | `diffusion` |
| `WavePropagationSchema()` | `domains/electromagnetic.py` | `wave_propagation` |
| `SchrodingerSchema()` | `domains/quantum.py` | `schrodinger` |
| `IsingModelSchema()` | `domains/statistical.py` | `ising_model` |
| `MonteCarloSchema()` | `domains/statistical.py` | `monte_carlo_pi` |

Example:

```python
schema = HarmonicOscillatorSchema(omega=2.0, damping=0.1, steps=2000)
# Returns SimulationSchema with kind="harmonic_oscillator",
# parameters={"omega": 2.0, "damping": 0.1, "dt": 0.01, ...},
# method=NumericalMethod(type="rk4"), etc.
```

## Validation Pipeline

Schemas pass through two validators before execution:

### Parameter Bounds Checking

`ParameterBoundsChecker` enforces physical sanity:

```python
_PARAMETER_BOUNDS = {
    "dt":      (1e-15, 1e6,  "Time step"),
    "dx":      (1e-15, 1e6,  "Spatial step"),
    "omega":   (0.0,   1e18, "Angular frequency"),
    "damping": (0.0,   1e12, "Damping coefficient"),
    "alpha":   (0.0,   1e12, "Diffusivity"),
}
```

### Dimensional Analysis

`DimensionalAnalyzer` checks that parameter dimensions are consistent with expected physical dimensions:

```python
_EXPECTED_DIMENSIONS = {
    "dt":    "[time]",
    "dx":    "[length]",
    "omega": "1/[time]",
    "mass":  "[mass]",
}
```

Both validators run as `tool_before` hooks (see [Hooks](/docs/concepts/hooks)) and as standalone tools (`define_simulation`, `dimensional_analysis`).

## YAML Serialization

Schemas serialize to/from YAML for file-based workflows:

```python
save_schema(schema, Path("my_sim.yaml"))     # Write with content hash in metadata
schema = load_schema(Path("my_sim.yaml"))     # Read and validate
yaml_str = schema_to_yaml(schema)             # In-memory conversion
```

The `metadata.schema_hash` field is a content-addressed hash computed from the schema data (excluding metadata itself), used by [Experiment Tracking](/docs/concepts/experiment-tracking) for deduplication.

## Unit Systems

```python
class UnitSystem(str, Enum):
    SI = "SI"              # Default
    CGS = "CGS"
    NATURAL = "natural"    # c = hbar = 1
    DIMENSIONLESS = "dimensionless"
```

The `unit-checker` hook skips dimensional analysis for `NATURAL` and `DIMENSIONLESS` unit systems where dimensions are intentionally suppressed.
