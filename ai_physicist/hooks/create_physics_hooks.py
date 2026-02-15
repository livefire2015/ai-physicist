"""Physics-domain hook factory — conservation laws, convergence, stability.

Tier 3 of the three-tier hook system. The distinctive feature that separates
ai-physicist from generic agent systems — physics-specific validation that
catches numerical and physical errors before they propagate.
"""

from __future__ import annotations

import json
from typing import Any

from ai_physicist.shared.logger import log
from ai_physicist.shared.safe_create_hook import safe_create_hook


def create_physics_hooks(
    is_hook_enabled: Any,
    safe_hook_enabled: bool,
) -> dict[str, Any]:
    """Create physics-domain hooks: conservation, convergence, stability, units."""
    hooks: dict[str, Any] = {
        "tool_before": [],
        "tool_after": [],
        "event_hooks": [],
    }

    # --- Conservation Laws Checker (ToolAfter) ---
    if is_hook_enabled("conservation-laws"):
        hook = safe_create_hook(
            "conservation-laws",
            _create_conservation_law_checker,
            enabled=safe_hook_enabled,
        )
        if hook:
            hooks["tool_after"].append(hook)

    # --- Convergence Monitor (ToolAfter) ---
    if is_hook_enabled("convergence-monitor"):
        hook = safe_create_hook(
            "convergence-monitor",
            _create_convergence_monitor,
            enabled=safe_hook_enabled,
        )
        if hook:
            hooks["tool_after"].append(hook)

    # --- Stability Guard (ToolBefore) ---
    if is_hook_enabled("stability-guard"):
        hook = safe_create_hook(
            "stability-guard",
            _create_stability_guard,
            enabled=safe_hook_enabled,
        )
        if hook:
            hooks["tool_before"].append(hook)

    # --- Unit Checker (ToolBefore) ---
    if is_hook_enabled("unit-checker"):
        hook = safe_create_hook(
            "unit-checker",
            _create_unit_checker,
            enabled=safe_hook_enabled,
        )
        if hook:
            hooks["tool_before"].append(hook)

    return hooks


def _create_conservation_law_checker():
    """Check energy, momentum, and mass conservation in simulation results.

    Injected as ToolAfter hook on run_simulation. Parses the output for
    conservation_checks metrics and warns if drift exceeds thresholds.
    """
    ENERGY_THRESHOLD = 0.01  # 1%
    MASS_THRESHOLD = 1e-6

    # Schemas that should conserve energy (Hamiltonian systems)
    ENERGY_CONSERVING = {"harmonic_oscillator", "pendulum", "n_body", "kepler"}
    # Schemas that should conserve mass
    MASS_CONSERVING = {"heat_diffusion_1d", "diffusion", "advection"}

    def check(tool_name: str, args: dict[str, Any], output: str, session_id: str) -> str:
        if tool_name != "run_simulation":
            return output

        # Extract schema kind from args or output
        schema_kind = _extract_schema_kind(args, output)
        if not schema_kind:
            return output

        violations: list[str] = []

        # Check energy conservation
        if schema_kind in ENERGY_CONSERVING:
            drift = _extract_metric(output, "energy_drift")
            if drift is not None and drift > ENERGY_THRESHOLD:
                violations.append(
                    f"Energy conservation violation: {drift:.2%} drift detected. "
                    "Consider: (1) smaller dt, (2) symplectic integrator (Verlet), "
                    "(3) implicit method (BDF)."
                )

        # Check mass conservation
        if schema_kind in MASS_CONSERVING:
            drift = _extract_metric(output, "mass_drift")
            if drift is not None and drift > MASS_THRESHOLD:
                violations.append(
                    f"Mass conservation violation: drift = {drift:.2e}. "
                    "Check boundary conditions and ensure no spurious sources/sinks."
                )

        if violations:
            warning = "\n".join(f"  - {v}" for v in violations)
            return (
                f"{output}\n\n"
                f"<physics-validation>\n"
                f"CONSERVATION LAW WARNINGS:\n{warning}\n"
                f"</physics-validation>"
            )

        return output

    return check


def _create_convergence_monitor():
    """Monitor solver convergence and warn on divergence or slow convergence."""

    def monitor(tool_name: str, args: dict[str, Any], output: str, session_id: str) -> str:
        if tool_name != "run_simulation":
            return output

        # Check for convergence indicators in output
        if "convergence_history" in output:
            # Try to detect divergence from the convergence history
            history = _extract_list(output, "convergence_history")
            if history and len(history) >= 3:
                # Check if values are increasing (diverging)
                recent = history[-3:]
                if all(recent[i] > recent[i - 1] for i in range(1, len(recent))):
                    return (
                        f"{output}\n\n"
                        "<convergence-warning>\n"
                        "DIVERGENCE DETECTED: Convergence metric is increasing.\n"
                        "The simulation may be numerically unstable. Consider:\n"
                        "  1. Reducing the time step (dt)\n"
                        "  2. Using an implicit or semi-implicit method\n"
                        "  3. Checking the CFL condition\n"
                        "</convergence-warning>"
                    )

        return output

    return monitor


def _create_stability_guard():
    """Check CFL condition and basic stability constraints before simulation runs."""
    from ai_physicist.schemas.base import SimulationSchema

    # Stability limits by method type
    CFL_LIMITS = {
        "explicit_euler": 0.5,
        "rk4": 2.0,
        "verlet": 1.0,
    }

    def guard(tool_name: str, args: dict[str, Any], session_id: str) -> None:
        if tool_name not in ("run_simulation", "define_simulation"):
            return

        schema_raw = args.get("schema")
        if not isinstance(schema_raw, (dict, str)):
            return

        try:
            if isinstance(schema_raw, str):
                schema_raw = json.loads(schema_raw)
            schema = SimulationSchema.model_validate(schema_raw)
        except Exception:
            return

        params = schema.to_flat_params()
        method_type = schema.method.type if schema.method else "explicit_euler"

        # CFL check for parabolic equations (heat, diffusion)
        if schema.kind in ("heat_diffusion_1d", "diffusion"):
            alpha = params.get("alpha", params.get("D", 0.01))
            dx = params.get("dx", 0.1)
            dt = params.get("dt", 0.01)
            if dx > 0:
                cfl = alpha * dt / (dx * dx)
                limit = CFL_LIMITS.get(method_type, 0.5)
                if cfl > limit:
                    log(
                        "[stability-guard] CFL violation",
                        {"cfl": cfl, "limit": limit, "method": method_type},
                    )
                    raise ValueError(
                        f"CFL stability violation: CFL = {cfl:.4f} > {limit} "
                        f"(method: {method_type}). Reduce dt or increase dx."
                    )

        # Basic wave equation CFL check
        if schema.kind in ("wave_propagation_1d",):
            c = params.get("c", 1.0)
            dx = params.get("dx", 0.1)
            dt = params.get("dt", 0.01)
            if dx > 0:
                cfl = c * dt / dx
                if cfl > 1.0:
                    raise ValueError(
                        f"CFL stability violation: Courant number = {cfl:.4f} > 1.0. "
                        "Reduce dt or increase dx."
                    )

    return guard


def _create_unit_checker():
    """Check dimensional consistency of simulation schemas before execution."""
    from ai_physicist.schemas.base import SimulationSchema
    from ai_physicist.schemas.validation import DimensionalAnalyzer

    analyzer = DimensionalAnalyzer()

    def check(tool_name: str, args: dict[str, Any], session_id: str) -> None:
        if tool_name not in ("run_simulation", "define_simulation"):
            return

        schema_raw = args.get("schema")
        if not isinstance(schema_raw, (dict, str)):
            return

        try:
            if isinstance(schema_raw, str):
                schema_raw = json.loads(schema_raw)
            schema = SimulationSchema.model_validate(schema_raw)
        except Exception:
            return

        issues = analyzer.check_schema(schema)
        if issues:
            issue_list = "; ".join(issues)
            log("[unit-checker] dimensional issues found", {"issues": issues})
            # Warn but don't block — dimensional issues may be intentional
            # (e.g., natural units where dimensions are suppressed)

    return check


# --- Helper functions ---

def _extract_schema_kind(args: dict[str, Any], output: str) -> str | None:
    """Extract the simulation schema kind from tool args or output."""
    schema = args.get("schema")
    if isinstance(schema, dict):
        kind = schema.get("kind")
        if isinstance(kind, str):
            return kind.lower()
    if isinstance(schema, str):
        try:
            parsed = json.loads(schema)
            if isinstance(parsed, dict):
                kind = parsed.get("kind")
                if isinstance(kind, str):
                    return kind.lower()
        except json.JSONDecodeError:
            pass

    # Try to extract from output
    for line in output.split("\n"):
        if line.startswith("Schema:"):
            return line.split(":", 1)[1].strip().lower()
    return None


def _extract_metric(output: str, metric_name: str) -> float | None:
    """Extract a numeric metric value from simulation output."""
    for line in output.split("\n"):
        if metric_name in line and ":" in line:
            try:
                value_str = line.split(":")[-1].strip()
                return float(value_str)
            except (ValueError, IndexError):
                continue
    return None


def _extract_list(output: str, key: str) -> list[float] | None:
    """Try to extract a list of floats from output."""
    # Simple heuristic — look for the key followed by brackets
    idx = output.find(key)
    if idx < 0:
        return None
    rest = output[idx:]
    bracket_start = rest.find("[")
    if bracket_start < 0:
        return None
    bracket_end = rest.find("]", bracket_start)
    if bracket_end < 0:
        return None
    try:
        return json.loads(rest[bracket_start : bracket_end + 1])
    except (json.JSONDecodeError, ValueError):
        return None
