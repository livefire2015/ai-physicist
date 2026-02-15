"""Targeted parameter modification with bounds checking."""

from __future__ import annotations

import json
from typing import Any

from ai_physicist.schemas.base import SimulationSchema
from ai_physicist.schemas.serialization import schema_to_yaml
from ai_physicist.schemas.validation import ParameterBoundsChecker
from ai_physicist.shared.logger import log


_bounds_checker = ParameterBoundsChecker()


def modify_parameters(args: dict[str, Any], session_id: str) -> str:
    """Modify specific parameters in an existing schema."""
    schema_data = args.get("schema")
    updates = args.get("updates", {})

    if not schema_data:
        return "Error: 'schema' argument is required"
    if not updates:
        return "Error: 'updates' argument is required (dict of parameter_name: new_value)"

    if isinstance(schema_data, str):
        try:
            schema_data = json.loads(schema_data)
        except json.JSONDecodeError as e:
            return f"Error: invalid JSON: {e}"
    if isinstance(updates, str):
        try:
            updates = json.loads(updates)
        except json.JSONDecodeError as e:
            return f"Error: invalid updates JSON: {e}"

    try:
        schema = SimulationSchema.model_validate(schema_data)
    except Exception as e:
        return f"Error: schema validation failed: {e}"

    # Apply updates
    changed: list[str] = []
    for key, value in updates.items():
        old_value = schema.parameters.get(key)
        schema.parameters[key] = value
        changed.append(f"  {key}: {old_value} -> {value}")

    # Re-validate bounds
    issues = _bounds_checker.check(schema)

    lines = [f"Modified {len(changed)} parameter(s) in '{schema.kind}':"]
    lines.extend(changed)

    if issues:
        lines.append(f"\nBounds warnings ({len(issues)}):")
        for issue in issues:
            lines.append(f"  ! {issue}")

    lines.append(f"\n--- Updated Schema YAML ---\n{schema_to_yaml(schema)}")

    log("[modify-parameters]", {"kind": schema.kind, "changed": len(changed)})
    return "\n".join(lines)
