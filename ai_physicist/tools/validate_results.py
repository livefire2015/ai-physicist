"""Validate simulation results against conservation laws and convergence criteria."""

from __future__ import annotations

from typing import Any

from ai_physicist.shared.logger import log


# Conservation law thresholds
_ENERGY_WARN = 0.01   # 1%
_ENERGY_BLOCK = 0.10  # 10%
_MASS_THRESHOLD = 1e-6


def validate_results(args: dict[str, Any], session_id: str) -> str:
    """Check conservation laws, convergence, and physical plausibility."""
    results = args.get("results", {})
    if isinstance(results, str):
        import json
        try:
            results = json.loads(results)
        except json.JSONDecodeError:
            return "Error: could not parse results JSON"

    checks: list[str] = []
    warnings: list[str] = []
    failures: list[str] = []

    # Conservation law checks
    conservation = results.get("conservation_checks", {})
    for law, drift in conservation.items():
        if not isinstance(drift, (int, float)):
            continue
        abs_drift = abs(drift)
        if abs_drift > _ENERGY_BLOCK:
            failures.append(f"{law}: drift = {abs_drift:.2%} > 10% (BLOCK)")
        elif abs_drift > _ENERGY_WARN:
            warnings.append(f"{law}: drift = {abs_drift:.2%} > 1% (WARNING)")
        else:
            checks.append(f"{law}: drift = {abs_drift:.2%} (OK)")

    # Convergence check
    conv_history = results.get("convergence_history", [])
    if conv_history and len(conv_history) >= 3:
        recent = conv_history[-3:]
        if all(recent[i] > recent[i - 1] for i in range(1, len(recent))):
            failures.append("Convergence: DIVERGING (last 3 values increasing)")
        elif all(recent[i] <= recent[i - 1] for i in range(1, len(recent))):
            checks.append("Convergence: OK (decreasing)")
        else:
            warnings.append("Convergence: oscillating (non-monotonic)")

    # NaN/Inf check
    metrics = results.get("metrics", {})
    for key, value in metrics.items():
        if isinstance(value, float):
            if value != value:  # NaN check
                failures.append(f"Metric '{key}': NaN detected")
            elif abs(value) == float("inf"):
                failures.append(f"Metric '{key}': Inf detected")

    # Build report
    verdict = "BLOCK" if failures else "PASS"
    lines = [f"Validation verdict: {verdict}"]

    if checks:
        lines.append("\nPassed checks:")
        for c in checks:
            lines.append(f"  + {c}")

    if warnings:
        lines.append("\nWarnings:")
        for w in warnings:
            lines.append(f"  ! {w}")

    if failures:
        lines.append("\nFailures:")
        for f in failures:
            lines.append(f"  X {f}")

    log("[validate-results]", {"verdict": verdict, "checks": len(checks), "warnings": len(warnings), "failures": len(failures)})
    return "\n".join(lines)
