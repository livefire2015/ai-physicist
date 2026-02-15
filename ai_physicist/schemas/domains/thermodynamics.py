"""Thermodynamics and heat transfer simulation schemas."""

from __future__ import annotations

from ai_physicist.schemas.base import (
    BoundaryCondition,
    DimensionalQuantity,
    InitialCondition,
    NumericalMethod,
    SimulationSchema,
)


def HeatEquationSchema(
    nx: int = 64,
    nt: int = 400,
    alpha: float = 0.01,
    dx: float | None = None,
    dt: float | None = None,
    peak_temperature: float = 1.0,
) -> SimulationSchema:
    actual_dx = dx if dx is not None else 1.0 / max(nx - 1, 1)
    actual_dt = dt if dt is not None else 0.4 * actual_dx**2 / max(alpha, 1e-9)

    return SimulationSchema(
        kind="heat_diffusion_1d",
        description="1D heat equation: ∂u/∂t = α ∂²u/∂x²",
        equations=["du/dt = alpha * d^2u/dx^2"],
        parameters={
            "nx": nx,
            "nt": nt,
            "alpha": DimensionalQuantity(value=alpha, unit="m^2/s", dimensions="[length]^2/[time]"),
            "dx": DimensionalQuantity(value=actual_dx, unit="m", dimensions="[length]"),
            "dt": DimensionalQuantity(value=actual_dt, unit="s", dimensions="[time]"),
            "peak_temperature": DimensionalQuantity(value=peak_temperature, unit="K", dimensions="[temperature]"),
        },
        boundary_conditions=[
            BoundaryCondition(type="dirichlet", location="left", value=0.0),
            BoundaryCondition(type="dirichlet", location="right", value=0.0),
        ],
        initial_conditions=InitialCondition(
            type="gaussian",
            parameters={"center": nx // 2, "amplitude": peak_temperature},
        ),
        method=NumericalMethod(
            type="explicit_euler",
            order=1,
            stability_limit=0.5,
            description="FTCS (Forward Time Centered Space)",
        ),
        domain={"x_min": 0.0, "x_max": 1.0, "t_min": 0.0, "t_max": actual_dt * nt},
    )


def DiffusionSchema(
    nx: int = 100,
    nt: int = 1000,
    D: float = 0.005,
    source_strength: float = 1.0,
) -> SimulationSchema:
    dx = 1.0 / max(nx - 1, 1)
    dt = 0.4 * dx**2 / max(D, 1e-9)

    return SimulationSchema(
        kind="diffusion",
        description="1D diffusion equation with source term: ∂c/∂t = D ∂²c/∂x² + S(x)",
        equations=["dc/dt = D * d^2c/dx^2 + S(x)"],
        parameters={
            "nx": nx,
            "nt": nt,
            "D": DimensionalQuantity(value=D, unit="m^2/s", dimensions="[length]^2/[time]"),
            "dx": DimensionalQuantity(value=dx, unit="m", dimensions="[length]"),
            "dt": DimensionalQuantity(value=dt, unit="s", dimensions="[time]"),
            "source_strength": source_strength,
        },
        boundary_conditions=[
            BoundaryCondition(type="neumann", location="left", value=0.0),
            BoundaryCondition(type="neumann", location="right", value=0.0),
        ],
        method=NumericalMethod(type="crank_nicolson", order=2),
    )
