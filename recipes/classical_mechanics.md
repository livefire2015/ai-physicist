---
name: classical-mechanics
description: Common classical mechanics simulations
category: quick-scan
tags: [mechanics, ode, hamiltonian]
---

# Classical Mechanics Recipes

## Harmonic Oscillator Baseline

Standard test: undamped harmonic oscillator with energy conservation check.

```yaml
kind: harmonic_oscillator
parameters:
  omega: 1.0
  amplitude: 1.0
  dt: 0.01
  steps: 1000
equations:
  - "d²x/dt² = -ω²x"
```

**Verification**: energy_drift < 0.01% after 1000 steps with Verlet integrator.

## Damped Oscillator Sweep

Parameter sweep of damping coefficient γ to find critical damping.

```yaml
kind: harmonic_oscillator
parameters:
  omega: 2.0
  gamma: [0.0, 0.5, 1.0, 2.0, 4.0]  # sweep values
  amplitude: 1.0
  dt: 0.005
  steps: 2000
```

**Expected**: Critical damping at γ = 2ω = 4.0.

## Pendulum (Nonlinear)

Large-angle pendulum — tests beyond small-angle approximation.

```yaml
kind: pendulum
parameters:
  length: 1.0
  g: 9.81
  theta0: 2.5  # radians (~143°)
  dt: 0.001
  steps: 10000
```

**Verification**: Energy conservation, period longer than small-angle prediction.
