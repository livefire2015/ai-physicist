"""Statistical mechanics simulation schemas."""

from __future__ import annotations

from ai_physicist.schemas.base import (
    ConvergenceCriteria,
    DimensionalQuantity,
    NumericalMethod,
    SimulationSchema,
)


def MonteCarloSchema(
    samples: int = 20000,
    seed: int = 7,
    target: str = "pi",
) -> SimulationSchema:
    return SimulationSchema(
        kind="monte_carlo_pi",
        description="Monte Carlo estimation of pi using random point sampling in unit square",
        parameters={
            "samples": samples,
            "seed": seed,
            "target": target,
        },
        method=NumericalMethod(type="monte_carlo", description="Rejection sampling"),
        convergence=ConvergenceCriteria(
            metric="steady_state",
            tolerance=1e-4,
            max_iterations=samples,
        ),
    )


def IsingModelSchema(
    L: int = 32,
    temperature: float = 2.27,
    J: float = 1.0,
    sweeps: int = 10000,
    thermalization: int = 1000,
) -> SimulationSchema:
    return SimulationSchema(
        kind="ising_2d",
        description="2D Ising model on square lattice with Metropolis algorithm",
        equations=["H = -J * sum_<ij> s_i * s_j"],
        parameters={
            "L": L,
            "temperature": DimensionalQuantity(value=temperature, unit="J/k_B", dimensions="[temperature]"),
            "J": DimensionalQuantity(value=J, unit="J"),
            "sweeps": sweeps,
            "thermalization": thermalization,
        },
        method=NumericalMethod(type="monte_carlo", description="Metropolis-Hastings"),
        convergence=ConvergenceCriteria(
            metric="energy_drift",
            tolerance=1e-3,
            max_iterations=sweeps,
            check_interval=100,
        ),
    )
