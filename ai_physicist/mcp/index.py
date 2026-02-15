from __future__ import annotations

from typing import Any

from .types import McpServerConfig


def _builtin_config(handler: str, description: str, supported_schemas: list[str]) -> McpServerConfig:
    return {
        "type": "builtin",
        "handler": handler,
        "enabled": True,
        "source": "builtin",
        "metadata": {
            "description": description,
            "supported_schemas": supported_schemas,
            "default_tool": "run_schema",
        },
    }


def create_builtin_solver_mcps(disabled_mcps: list[str] | None = None, config: dict[str, Any] | None = None) -> dict[str, McpServerConfig]:
    del config  # reserved for parity with oh-my-opencode factory signature.

    disabled = {name.lower() for name in (disabled_mcps or [])}
    mcps: dict[str, McpServerConfig] = {}

    if "solver_core" not in disabled:
        mcps["solver_core"] = _builtin_config(
            handler="solver_core",
            description="Primary numerical schema execution server",
            supported_schemas=["harmonic_oscillator", "heat_diffusion_1d", "monte_carlo_pi"],
        )

    if "solver_stability" not in disabled:
        mcps["solver_stability"] = _builtin_config(
            handler="solver_stability",
            description="Stability and convergence diagnostics server",
            supported_schemas=["harmonic_oscillator", "heat_diffusion_1d"],
        )

    if "solver_uq" not in disabled:
        mcps["solver_uq"] = _builtin_config(
            handler="solver_uq",
            description="Uncertainty-quantification and Monte Carlo server",
            supported_schemas=["monte_carlo_pi", "harmonic_oscillator"],
        )

    return mcps
