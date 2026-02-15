"""Core simulation schema definitions — the 'code files' of ai-physicist.

Every numerical simulation is described by a SimulationSchema that captures
the physical system, governing equations, boundary/initial conditions,
numerical method, and convergence criteria. This is the fundamental work
product that agents create, modify, validate, and execute.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator


class UnitSystem(str, Enum):
    SI = "SI"
    CGS = "CGS"
    NATURAL = "natural"
    DIMENSIONLESS = "dimensionless"


class DimensionalQuantity(BaseModel):
    """A physical quantity with value, unit, and optional dimensional formula."""

    value: float
    unit: str | None = None
    dimensions: str | None = None  # e.g., "[length]", "[mass][length]/[time]^2"

    def __float__(self) -> float:
        return self.value


class BoundaryCondition(BaseModel):
    type: Literal["dirichlet", "neumann", "periodic", "absorbing", "reflecting"]
    location: str  # "left", "right", "all", "x=0", etc.
    value: float = 0.0
    description: str | None = None


class InitialCondition(BaseModel):
    type: str  # "gaussian", "step", "sinusoidal", "uniform", "custom"
    parameters: dict[str, Any] = Field(default_factory=dict)
    description: str | None = None


class ConvergenceCriteria(BaseModel):
    metric: str = "residual"  # "residual", "energy_drift", "steady_state"
    tolerance: float = 1e-6
    max_iterations: int = 10000
    check_interval: int = 100  # check every N steps


class NumericalMethod(BaseModel):
    type: str  # "explicit_euler", "rk4", "implicit_euler", "bdf", "crank_nicolson", "verlet"
    order: int | None = None
    adaptive: bool = False
    stability_limit: float | None = None  # CFL number or equivalent
    description: str | None = None


class SimulationSchema(BaseModel):
    """Core simulation schema — the fundamental work product of ai-physicist.

    Analogous to a source code file in oh-my-opencode. Agents create, modify,
    validate, and execute these schemas through the tool and MCP systems.
    """

    kind: str  # Schema type: "harmonic_oscillator", "heat_equation", etc.
    description: str | None = None
    unit_system: UnitSystem = UnitSystem.SI
    parameters: dict[str, DimensionalQuantity | float | int] = Field(default_factory=dict)
    equations: list[str] = Field(default_factory=list)  # LaTeX or symbolic string
    boundary_conditions: list[BoundaryCondition] = Field(default_factory=list)
    initial_conditions: InitialCondition | None = None
    method: NumericalMethod | None = None
    convergence: ConvergenceCriteria | None = None
    domain: dict[str, Any] = Field(default_factory=dict)  # Spatial/temporal domain spec
    metadata: dict[str, Any] = Field(default_factory=dict)  # Version, author, tags, etc.

    @field_validator("kind")
    @classmethod
    def normalize_kind(cls, v: str) -> str:
        return v.lower().strip().replace(" ", "_").replace("-", "_")

    def get_param_value(self, name: str, default: float = 0.0) -> float:
        """Extract the numeric value of a parameter, handling DimensionalQuantity."""
        param = self.parameters.get(name, default)
        if isinstance(param, DimensionalQuantity):
            return param.value
        return float(param)

    def to_flat_params(self) -> dict[str, float]:
        """Flatten all parameters to plain floats for solver consumption."""
        result: dict[str, float] = {}
        for name, param in self.parameters.items():
            if isinstance(param, DimensionalQuantity):
                result[name] = param.value
            else:
                result[name] = float(param)
        return result


class SimulationResult(BaseModel):
    """Result from executing a simulation schema."""

    kind: str
    schema_hash: str | None = None
    summary: str
    metrics: dict[str, float] = Field(default_factory=dict)
    samples: list[float] = Field(default_factory=list)
    timeseries: dict[str, list[float]] = Field(default_factory=dict)
    convergence_history: list[float] = Field(default_factory=list)
    conservation_checks: dict[str, float] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)
    solver_info: dict[str, Any] = Field(default_factory=dict)
