---
title: Experiment Tracking
summary: Git-like versioning for simulation experiments with content-hash addressing.
read_when:
  - Understanding how simulation results are persisted
  - Searching or comparing past experiments
  - Working with the experiment directory structure
---

# Experiment Tracking

Every completed simulation can be saved as a versioned experiment. The tracking system uses content-hash addressing -- the same schema and result always produce the same experiment hash, making experiments deduplicated and reproducible.

## How It Works

`ExperimentTracker` in `ai_physicist/features/experiment_tracker.py` manages the experiment lifecycle:

```python
tracker = ExperimentTracker(base_dir=Path("."))

# Save
experiment_dir = tracker.save(schema, result, name="my_oscillator", tags=["demo"])

# List
experiments = tracker.list_experiments(kind="harmonic_oscillator", tag="demo")

# Load
schema, result = tracker.load("harmonic_oscillator_abc123def45")

# Compare
diff = tracker.compare("experiment_a", "experiment_b")
```

## Directory Structure

```
.ai-physicist/experiments/
  harmonic_oscillator_abc123def45/
    schema.json       # Full SimulationSchema
    result.json       # Full SimulationResult
    metadata.json     # Name, kind, hash, timestamps, tags
  heat_diffusion_xyz789uv/
    schema.json
    result.json
    metadata.json
```

Each experiment is a directory named `{kind}_{content_hash}` (or a custom name if provided).

## Content-Hash Addressing

The content hash is computed from the combined schema + result data:

```python
content_hash = hash({
    "schema": schema.model_dump(mode="json", exclude_none=True),
    "result": result.model_dump(mode="json", exclude_none=True),
})
```

This means:
- Re-running the same schema with the same result produces the same hash (deduplication).
- Changing any parameter or result metric produces a different hash.
- The `schema_hash` and `result_hash` are also stored separately for partial matching.

## Metadata

Each experiment's `metadata.json` contains:

```json
{
  "name": "harmonic_oscillator_abc123def45",
  "kind": "harmonic_oscillator",
  "content_hash": "abc123def45",
  "created_at": "2026-02-25T10:30:00+00:00",
  "tags": ["demo", "high-fidelity"],
  "schema_hash": "def456...",
  "result_hash": "ghi789..."
}
```

## Searching Experiments

The `search_results` tool exposes experiment search to agents:

```python
def search_results(args, session_id) -> str:
    # Filters:
    #   query: freeform text match on experiment names
    #   kind: simulation type (e.g., "harmonic_oscillator")
    #   metric: filter by metric name
    #   metric_min / metric_max: numeric range filter on metric values
```

Agents use this to find prior runs, compare parameter choices, and avoid re-running simulations that already have results.

## Comparing Experiments

`tracker.compare(name_a, name_b)` returns:

- **Metric differences**: Side-by-side values with deltas for each metric.
- **Parameter differences**: Which parameters changed between the two runs.

This is useful for parameter sensitivity analysis -- run the same simulation with different `dt` values and compare energy drift.

## Relationship to Sessions

Sessions are ephemeral (in-memory, lost on restart). Experiments are durable (on disk). The experiment tracker is the persistent record of completed simulation work. When an agent runs a simulation, the result flows through:

1. Solver executes and returns `SimulationResult`.
2. Physics hooks inspect the result (conservation, convergence).
3. `ExperimentTracker.save()` persists the schema + result pair.
4. The agent receives the result summary and can reference the experiment later.

See [Sessions](/docs/concepts/session) for the ephemeral conversation state.
