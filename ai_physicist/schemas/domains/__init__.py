from .classical import HarmonicOscillatorSchema, NBodySchema, PendulumSchema
from .electromagnetic import WavePropagationSchema
from .quantum import SchrodingerSchema
from .statistical import IsingModelSchema, MonteCarloSchema
from .thermodynamics import DiffusionSchema, HeatEquationSchema

__all__ = [
    "DiffusionSchema",
    "HarmonicOscillatorSchema",
    "HeatEquationSchema",
    "IsingModelSchema",
    "MonteCarloSchema",
    "NBodySchema",
    "PendulumSchema",
    "SchrodingerSchema",
    "WavePropagationSchema",
]
