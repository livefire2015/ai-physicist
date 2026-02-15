"""Dimensional analysis and parameter bounds checking for simulation schemas.

Analogous to LSP diagnostics in oh-my-opencode — catches dimensional
inconsistencies and physically unreasonable parameter values before
a simulation runs.
"""

from __future__ import annotations

from .base import DimensionalQuantity, SimulationSchema


# Known parameter bounds: (min, max, description)
_PARAMETER_BOUNDS: dict[str, tuple[float, float, str]] = {
    "dt": (1e-15, 1e6, "Time step"),
    "dx": (1e-15, 1e6, "Spatial step"),
    "omega": (0.0, 1e18, "Angular frequency"),
    "frequency": (0.0, 1e18, "Frequency"),
    "temperature": (0.0, 1e12, "Temperature"),
    "pressure": (0.0, 1e18, "Pressure"),
    "mass": (0.0, 1e45, "Mass"),
    "charge": (-1e6, 1e6, "Charge"),
    "damping": (0.0, 1e12, "Damping coefficient"),
    "alpha": (0.0, 1e12, "Diffusivity / coupling"),
    "velocity": (-3e8, 3e8, "Velocity (sub-luminal)"),
    "steps": (1, 1e12, "Number of time steps"),
    "nx": (2, 1e8, "Grid points"),
    "nt": (1, 1e12, "Time steps"),
    "samples": (1, 1e12, "Sample count"),
}

# Expected dimensions per parameter name
_EXPECTED_DIMENSIONS: dict[str, str] = {
    "dt": "[time]",
    "dx": "[length]",
    "omega": "1/[time]",
    "mass": "[mass]",
    "temperature": "[temperature]",
    "pressure": "[mass]/([length][time]^2)",
    "velocity": "[length]/[time]",
    "charge": "[charge]",
    "alpha": "[length]^2/[time]",
}


class DimensionalAnalyzer:
    """Validates dimensional consistency of simulation schemas."""

    def check_schema(self, schema: SimulationSchema) -> list[str]:
        """Return list of dimensional inconsistencies found."""
        issues: list[str] = []

        for name, param in schema.parameters.items():
            if not isinstance(param, DimensionalQuantity):
                continue
            if param.dimensions is None:
                continue

            expected = _EXPECTED_DIMENSIONS.get(name)
            if expected and param.dimensions != expected:
                issues.append(
                    f"Parameter '{name}': expected dimensions {expected}, "
                    f"got {param.dimensions}"
                )

        return issues


class ParameterBoundsChecker:
    """Validates parameter ranges for physical reasonableness."""

    def check(self, schema: SimulationSchema) -> list[str]:
        """Return list of out-of-bounds parameters."""
        issues: list[str] = []

        for name, param in schema.parameters.items():
            value = param.value if isinstance(param, DimensionalQuantity) else float(param)
            bounds = _PARAMETER_BOUNDS.get(name)
            if bounds is None:
                continue

            lo, hi, desc = bounds
            if not (lo <= value <= hi):
                issues.append(
                    f"{desc} '{name}' = {value} is outside reasonable range [{lo}, {hi}]"
                )

        return issues
