"""Built-in numerical simulation execution engine.

Dispatches simulation schemas to the appropriate solver implementation.
This is the local execution path — MCP solver backends provide an alternative.
"""

from __future__ import annotations

import random
from math import pi

from ai_physicist.schemas.base import SimulationResult, SimulationSchema


def _run_harmonic_oscillator(schema: SimulationSchema) -> SimulationResult:
    params = schema.to_flat_params()
    dt = params.get("dt", 0.01)
    steps = int(params.get("steps", 1000))
    omega = params.get("omega", 1.0)
    damping = params.get("damping", 0.0)
    x = params.get("x0", 1.0)
    v = params.get("v0", 0.0)

    trajectory: list[float] = []
    velocities: list[float] = []
    energy_history: list[float] = []
    initial_energy = 0.5 * v**2 + 0.5 * omega**2 * x**2

    for _ in range(steps):
        a = -(omega**2) * x - 2 * damping * v
        v += a * dt
        x += v * dt
        trajectory.append(x)
        velocities.append(v)
        energy = 0.5 * v**2 + 0.5 * omega**2 * x**2
        energy_history.append(energy)

    max_disp = max(abs(s) for s in trajectory)
    mean_disp = sum(trajectory) / len(trajectory)
    final_energy = energy_history[-1] if energy_history else initial_energy
    energy_drift = abs(final_energy - initial_energy) / max(abs(initial_energy), 1e-12)

    return SimulationResult(
        kind="harmonic_oscillator",
        summary=f"Integrated 1D {'damped ' if damping > 0 else ''}harmonic oscillator with explicit Euler ({steps} steps).",
        metrics={
            "max_displacement": max_disp,
            "mean_displacement": mean_disp,
            "initial_energy": initial_energy,
            "final_energy": final_energy,
            "energy_drift": energy_drift,
        },
        samples=trajectory[-10:],
        timeseries={"x": trajectory, "v": velocities},
        convergence_history=energy_history,
        conservation_checks={"energy_drift": energy_drift},
        solver_info={"method": "explicit_euler", "dt": dt, "steps": steps},
    )


def _run_heat_diffusion_1d(schema: SimulationSchema) -> SimulationResult:
    params = schema.to_flat_params()
    nx = int(params.get("nx", 64))
    nt = int(params.get("nt", 400))
    alpha = params.get("alpha", 0.01)
    dx = params.get("dx", 1.0 / max(nx - 1, 1))
    dt = params.get("dt", 0.4 * dx * dx / max(alpha, 1e-9))
    peak = params.get("peak_temperature", 1.0)

    grid = [0.0] * nx
    center = nx // 2
    grid[center] = peak
    initial_mass = sum(grid)

    for _ in range(nt):
        next_grid = grid.copy()
        for i in range(1, nx - 1):
            laplacian = (grid[i + 1] - 2.0 * grid[i] + grid[i - 1]) / (dx * dx)
            next_grid[i] = grid[i] + alpha * dt * laplacian
        grid = next_grid

    total_mass = sum(grid)
    peak_temp = max(grid)
    mass_drift = abs(total_mass - initial_mass) / max(abs(initial_mass), 1e-12)

    return SimulationResult(
        kind="heat_diffusion_1d",
        summary=f"Solved 1D heat equation with explicit finite differences ({nx} points, {nt} steps).",
        metrics={
            "peak_temperature": peak_temp,
            "total_energy": total_mass,
            "initial_mass": initial_mass,
            "total_mass": total_mass,
            "mass_drift": mass_drift,
        },
        samples=grid[:10],
        timeseries={"temperature": grid},
        conservation_checks={"mass_drift": mass_drift},
        solver_info={"method": "FTCS", "dx": dx, "dt": dt, "cfl": alpha * dt / (dx * dx)},
    )


def _run_monte_carlo_pi(schema: SimulationSchema) -> SimulationResult:
    params = schema.to_flat_params()
    samples = int(params.get("samples", 20000))
    seed = int(params.get("seed", 7))
    random.seed(seed)

    inside = 0
    trace: list[float] = []
    for i in range(1, samples + 1):
        px = random.random()
        py = random.random()
        if px * px + py * py <= 1.0:
            inside += 1
        if i % max(samples // 20, 1) == 0:
            trace.append(4.0 * inside / i)

    estimate = 4.0 * inside / max(samples, 1)
    error = abs(estimate - pi)
    return SimulationResult(
        kind="monte_carlo_pi",
        summary=f"Estimated pi using {samples} Monte Carlo samples.",
        metrics={"pi_estimate": estimate, "absolute_error": error, "relative_error": error / pi},
        samples=trace,
        convergence_history=trace,
        solver_info={"method": "rejection_sampling", "seed": seed, "samples": samples},
    )


def run_simulation_schema(schema: SimulationSchema) -> SimulationResult:
    """Route a simulation schema to the appropriate built-in solver."""
    kind = schema.kind.lower()
    if kind == "harmonic_oscillator":
        return _run_harmonic_oscillator(schema)
    if kind == "heat_diffusion_1d":
        return _run_heat_diffusion_1d(schema)
    if kind == "monte_carlo_pi":
        return _run_monte_carlo_pi(schema)
    raise ValueError(
        f"Unsupported simulation schema kind: {schema.kind}. "
        "Available: harmonic_oscillator, heat_diffusion_1d, monte_carlo_pi"
    )
