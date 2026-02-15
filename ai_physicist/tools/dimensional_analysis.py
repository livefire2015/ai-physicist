"""Dimensional analysis tool — LSP analog for physics schemas.

Checks unit consistency of equations and parameters in a simulation schema.
"""

from __future__ import annotations

import json
from typing import Any

from ai_physicist.schemas.base import SimulationSchema
from ai_physicist.schemas.validation import DimensionalAnalyzer
from ai_physicist.shared.logger import log


_analyzer = DimensionalAnalyzer()


def dimensional_analysis(args: dict[str, Any], session_id: str) -> str:
    """Check dimensional consistency of a simulation schema."""
    schema_data = args.get("schema")
    if not schema_data:
        return "Error: 'schema' argument is required"

    if isinstance(schema_data, str):
        try:
            schema_data = json.loads(schema_data)
        except json.JSONDecodeError as e:
            return f"Error: invalid JSON: {e}"

    try:
        schema = SimulationSchema.model_validate(schema_data)
    except Exception as e:
        return f"Error: schema validation failed: {e}"

    issues = _analyzer.check_schema(schema)

    if not issues:
        return f"Dimensional analysis for '{schema.kind}': ALL CONSISTENT\nNo dimensional issues found."

    lines = [f"Dimensional analysis for '{schema.kind}': {len(issues)} issue(s) found"]
    for i, issue in enumerate(issues, 1):
        lines.append(f"  {i}. {issue}")

    log("[dimensional-analysis]", {"kind": schema.kind, "issues": len(issues)})
    return "\n".join(lines)
