---
name: stability-checks
description: Numerical stability validation workflows
category: high-fidelity
tags: [stability, cfl, convergence]
---

# Stability Check Recipes

## CFL Condition Test

Verify that explicit methods respect the CFL condition for parabolic PDEs.

### Heat Equation CFL

```yaml
kind: heat_diffusion_1d
parameters:
  alpha: 0.01        # thermal diffusivity
  dx: 0.1            # grid spacing
  dt: 0.4            # CFL = α·dt/dx² = 0.4 (stable for explicit Euler)
  length: 1.0
  steps: 100
```

**Test**: Run with dt=0.4 (CFL=0.4, stable) then dt=0.6 (CFL=0.6, unstable).

## Convergence Verification

Run the same simulation at multiple resolutions to verify convergence order.

### Richardson Extrapolation

1. Run with dt = 0.01
2. Run with dt = 0.005
3. Run with dt = 0.0025
4. Compare: error ratio should be ~4 for 2nd-order methods, ~2 for 1st-order.

## Symplectic Integrator Test

Long-time energy conservation for Hamiltonian systems.

```yaml
kind: harmonic_oscillator
parameters:
  omega: 1.0
  amplitude: 1.0
  dt: 0.01
  steps: 100000  # 1000 periods
method:
  type: verlet
```

**Verification**: Energy drift < 0.001% after 1000 periods.
