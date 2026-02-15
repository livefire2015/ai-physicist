"""Electrodynamics simulation schemas."""

from __future__ import annotations

from ai_physicist.schemas.base import (
    BoundaryCondition,
    DimensionalQuantity,
    InitialCondition,
    NumericalMethod,
    SimulationSchema,
)


def WavePropagationSchema(
    nx: int = 200,
    nt: int = 500,
    c: float = 3e8,
    wavelength: float = 1.0,
    amplitude: float = 1.0,
) -> SimulationSchema:
    dx = wavelength / 20  # 20 points per wavelength
    dt = 0.9 * dx / c  # CFL < 1

    return SimulationSchema(
        kind="wave_propagation_1d",
        description="1D electromagnetic wave propagation: ∂²E/∂t² = c² ∂²E/∂x²",
        equations=["d^2E/dt^2 = c^2 * d^2E/dx^2"],
        parameters={
            "nx": nx,
            "nt": nt,
            "c": DimensionalQuantity(value=c, unit="m/s", dimensions="[length]/[time]"),
            "wavelength": DimensionalQuantity(value=wavelength, unit="m", dimensions="[length]"),
            "amplitude": amplitude,
            "dx": DimensionalQuantity(value=dx, unit="m", dimensions="[length]"),
            "dt": DimensionalQuantity(value=dt, unit="s", dimensions="[time]"),
        },
        boundary_conditions=[
            BoundaryCondition(type="absorbing", location="left"),
            BoundaryCondition(type="absorbing", location="right"),
        ],
        initial_conditions=InitialCondition(
            type="sinusoidal",
            parameters={"wavelength": wavelength, "amplitude": amplitude},
        ),
        method=NumericalMethod(
            type="explicit_euler",
            order=2,
            stability_limit=1.0,
            description="FDTD (Finite-Difference Time-Domain)",
        ),
    )
