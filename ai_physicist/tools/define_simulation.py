"""Define or modify a simulation schema with validation.

Creates a SimulationSchema from parameters, validates it via
DimensionalAnalyzer and ParameterBoundsChecker, and returns
the schema as YAML with a validation report.
"""

from __future__ import annotations

from typing import Any

from ai_physicist.schemas.base import SimulationSchema
from ai_physicist.schemas.serialization import schema_to_yaml
from ai_physicist.schemas.validation import DimensionalAnalyzer, ParameterBoundsChecker
from ai_physicist.shared.logger import log


_analyzer = DimensionalAnalyzer()
_bounds_checker = ParameterBoundsChecker()

_SUPPORTED_KINDS = {"harmonic_oscillator", "heat_diffusion_1d", "monte_carlo_pi"}


def define_simulation(args: dict[str, Any], session_id: str) -> str:
    """Create or modify a simulation schema with validation."""
    schema_data = args.get("schema")
    if not schema_data:
        return "Error: 'schema' argument is required (dict with kind, parameters, etc.)"

    # Early check: reject unsupported kinds before parsing
    if isinstance(schema_data, dict):
        kind = schema_data.get("kind", "")
        if kind and kind.lower() not in _SUPPORTED_KINDS:
            return (
                f"Error: unsupported kind '{kind}'. "
                f"The local runner only supports: {', '.join(sorted(_SUPPORTED_KINDS))}. "
                "Please use one of these kinds, or specify a solver_mcp backend."
            )

    if isinstance(schema_data, str):
        import json
        try:
            schema_data = json.loads(schema_data)
        except json.JSONDecodeError as e:
            return f"Error: invalid JSON schema: {e}"

    try:
        schema = SimulationSchema.model_validate(schema_data)
    except Exception as e:
        return f"Error: schema validation failed: {e}"

    # Run dimensional analysis
    dim_issues = _analyzer.check_schema(schema)

    # Run parameter bounds check
    bounds_issues = _bounds_checker.check(schema)

    # Build report
    lines = [f"Schema defined: {schema.kind}"]
    lines.append(f"Parameters: {len(schema.parameters)}")
    lines.append(f"Equations: {len(schema.equations)}")

    if dim_issues:
        lines.append(f"\nDimensional issues ({len(dim_issues)}):")
        for issue in dim_issues:
            lines.append(f"  - {issue}")

    if bounds_issues:
        lines.append(f"\nParameter bounds issues ({len(bounds_issues)}):")
        for issue in bounds_issues:
            lines.append(f"  - {issue}")

    if not dim_issues and not bounds_issues:
        lines.append("\nValidation: PASSED (no issues found)")

    # Include YAML representation
    yaml_str = schema_to_yaml(schema)
    lines.append(f"\n--- Schema YAML ---\n{yaml_str}")

    log("[define-simulation] schema defined", {"kind": schema.kind, "issues": len(dim_issues) + len(bounds_issues)})
    return "\n".join(lines)
