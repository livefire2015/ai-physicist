"""Classical mechanics simulation schemas."""

from __future__ import annotations

from ai_physicist.schemas.base import (
    DimensionalQuantity,
    NumericalMethod,
    SimulationSchema,
)


def HarmonicOscillatorSchema(
    omega: float = 1.0,
    x0: float = 1.0,
    v0: float = 0.0,
    damping: float = 0.0,
    dt: float = 0.01,
    steps: int = 1000,
) -> SimulationSchema:
    return SimulationSchema(
        kind="harmonic_oscillator",
        description="1D damped harmonic oscillator: d²x/dt² + 2γ dx/dt + ω²x = 0",
        equations=["d^2x/dt^2 + 2*gamma*dx/dt + omega^2*x = 0"],
        parameters={
            "omega": DimensionalQuantity(value=omega, unit="rad/s", dimensions="1/[time]"),
            "x0": DimensionalQuantity(value=x0, unit="m", dimensions="[length]"),
            "v0": DimensionalQuantity(value=v0, unit="m/s", dimensions="[length]/[time]"),
            "damping": DimensionalQuantity(value=damping, unit="1/s", dimensions="1/[time]"),
            "dt": DimensionalQuantity(value=dt, unit="s", dimensions="[time]"),
            "steps": steps,
        },
        method=NumericalMethod(type="explicit_euler", order=1),
        domain={"t_start": 0.0, "t_end": dt * steps},
    )


def PendulumSchema(
    length: float = 1.0,
    g: float = 9.81,
    theta0: float = 0.5,
    omega0: float = 0.0,
    dt: float = 0.001,
    steps: int = 10000,
) -> SimulationSchema:
    return SimulationSchema(
        kind="pendulum",
        description="Simple pendulum with full nonlinear dynamics: d²θ/dt² + (g/L)sin(θ) = 0",
        equations=["d^2theta/dt^2 + (g/L)*sin(theta) = 0"],
        parameters={
            "length": DimensionalQuantity(value=length, unit="m", dimensions="[length]"),
            "g": DimensionalQuantity(value=g, unit="m/s^2", dimensions="[length]/[time]^2"),
            "theta0": theta0,
            "omega0": omega0,
            "dt": DimensionalQuantity(value=dt, unit="s", dimensions="[time]"),
            "steps": steps,
        },
        method=NumericalMethod(type="rk4", order=4),
    )


def NBodySchema(
    n_bodies: int = 3,
    G: float = 6.674e-11,
    dt: float = 1.0,
    steps: int = 10000,
) -> SimulationSchema:
    return SimulationSchema(
        kind="n_body",
        description="Gravitational N-body problem with Newtonian gravity",
        equations=["F_ij = -G * m_i * m_j / |r_ij|^2 * r_hat_ij"],
        parameters={
            "n_bodies": n_bodies,
            "G": DimensionalQuantity(
                value=G, unit="m^3/(kg*s^2)", dimensions="[length]^3/([mass][time]^2)"
            ),
            "dt": DimensionalQuantity(value=dt, unit="s", dimensions="[time]"),
            "steps": steps,
        },
        method=NumericalMethod(type="verlet", order=2, description="Symplectic Stormer-Verlet"),
    )
