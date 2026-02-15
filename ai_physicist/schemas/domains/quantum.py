"""Quantum mechanics simulation schemas."""

from __future__ import annotations

from ai_physicist.schemas.base import (
    BoundaryCondition,
    DimensionalQuantity,
    InitialCondition,
    NumericalMethod,
    SimulationSchema,
    UnitSystem,
)


def SchrodingerSchema(
    nx: int = 256,
    nt: int = 1000,
    hbar: float = 1.0,
    mass: float = 1.0,
    potential_type: str = "harmonic",
    omega: float = 1.0,
) -> SimulationSchema:
    L = 10.0
    dx = L / nx
    dt = 0.5 * mass * dx**2 / hbar  # stability estimate

    return SimulationSchema(
        kind="schrodinger_1d",
        description="1D time-dependent Schrodinger equation: iħ ∂ψ/∂t = -ħ²/2m ∂²ψ/∂x² + V(x)ψ",
        unit_system=UnitSystem.NATURAL,
        equations=["i*hbar*dpsi/dt = -hbar^2/(2*m)*d^2psi/dx^2 + V(x)*psi"],
        parameters={
            "nx": nx,
            "nt": nt,
            "hbar": DimensionalQuantity(value=hbar, unit="J*s"),
            "mass": DimensionalQuantity(value=mass, unit="kg", dimensions="[mass]"),
            "omega": DimensionalQuantity(value=omega, unit="rad/s", dimensions="1/[time]"),
            "potential_type": potential_type,
            "L": DimensionalQuantity(value=L, unit="m", dimensions="[length]"),
            "dx": DimensionalQuantity(value=dx, unit="m", dimensions="[length]"),
            "dt": DimensionalQuantity(value=dt, unit="s", dimensions="[time]"),
        },
        boundary_conditions=[
            BoundaryCondition(type="dirichlet", location="left", value=0.0),
            BoundaryCondition(type="dirichlet", location="right", value=0.0),
        ],
        initial_conditions=InitialCondition(
            type="gaussian",
            parameters={"center": L / 2, "width": 0.5, "momentum": 0.0},
        ),
        method=NumericalMethod(
            type="crank_nicolson",
            order=2,
            description="Crank-Nicolson for unitary time evolution",
        ),
    )
