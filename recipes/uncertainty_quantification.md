---
name: uncertainty-quantification
description: UQ workflows for simulation uncertainty analysis
category: uncertainty
tags: [uq, monte-carlo, sensitivity]
---

# Uncertainty Quantification Recipes

## Monte Carlo Parameter Uncertainty

Propagate parameter uncertainty through a simulation.

### Workflow

1. Define base schema with nominal parameters
2. Define parameter distributions (e.g., ω ~ N(2.0, 0.1))
3. Sample N parameter sets
4. Run simulation for each set
5. Compute output statistics (mean, std, quantiles)

### Example: Oscillator Frequency Uncertainty

```yaml
kind: harmonic_oscillator
parameters:
  omega:
    distribution: normal
    mean: 2.0
    std: 0.1
  amplitude: 1.0
  dt: 0.01
  steps: 1000
uncertainty:
  samples: 100
  seed: 42
```

## Sensitivity Analysis

Identify which parameters most affect the output.

### One-At-a-Time (OAT)

1. Run baseline simulation
2. Perturb each parameter by ±10%
3. Compute sensitivity index: S_i = (∂y/∂x_i) × (x_i/y)

### Sobol Indices

For more rigorous global sensitivity:
1. Generate Sobol sequence of parameter samples
2. Run simulations for all samples
3. Compute first-order and total Sobol indices
