"""Experiment tracker — git-like versioning for simulation experiments.

Saves schema + results with content hashes, supports listing, comparing,
and versioning experiments in an experiments/ directory.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from ai_physicist.schemas.base import SimulationResult, SimulationSchema
from ai_physicist.shared.logger import log


class ExperimentTracker:
    """Track simulation experiments with content-hash versioning."""

    def __init__(self, base_dir: Path) -> None:
        self._base_dir = base_dir
        self._experiments_dir = base_dir / "experiments"

    def save(
        self,
        schema: SimulationSchema,
        result: SimulationResult,
        *,
        name: str | None = None,
        tags: list[str] | None = None,
    ) -> Path:
        """Save a schema + result pair as a versioned experiment."""
        schema_data = schema.model_dump(mode="json", exclude_none=True)
        result_data = result.model_dump(mode="json", exclude_none=True)

        content_hash = self._compute_hash({
            "schema": schema_data,
            "result": result_data,
        })

        experiment_name = name or f"{schema.kind}_{content_hash}"
        experiment_dir = self._experiments_dir / experiment_name
        experiment_dir.mkdir(parents=True, exist_ok=True)

        # Save schema
        schema_path = experiment_dir / "schema.json"
        schema_path.write_text(json.dumps(schema_data, indent=2))

        # Save result
        result_path = experiment_dir / "result.json"
        result_path.write_text(json.dumps(result_data, indent=2))

        # Save metadata
        metadata = {
            "name": experiment_name,
            "kind": schema.kind,
            "content_hash": content_hash,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "tags": tags or [],
            "schema_hash": self._compute_hash(schema_data),
            "result_hash": self._compute_hash(result_data),
        }
        meta_path = experiment_dir / "metadata.json"
        meta_path.write_text(json.dumps(metadata, indent=2))

        log("[experiment-tracker] saved", {"name": experiment_name, "hash": content_hash})
        return experiment_dir

    def list_experiments(self, *, kind: str | None = None, tag: str | None = None) -> list[dict[str, Any]]:
        """List all experiments, optionally filtered by kind or tag."""
        if not self._experiments_dir.exists():
            return []

        experiments: list[dict[str, Any]] = []
        for meta_path in sorted(self._experiments_dir.rglob("metadata.json")):
            try:
                metadata = json.loads(meta_path.read_text())
            except (json.JSONDecodeError, OSError):
                continue

            if kind and metadata.get("kind", "").lower() != kind.lower():
                continue
            if tag and tag not in metadata.get("tags", []):
                continue

            metadata["path"] = str(meta_path.parent.relative_to(self._base_dir))
            experiments.append(metadata)

        return experiments

    def load(self, name: str) -> tuple[SimulationSchema, SimulationResult] | None:
        """Load a saved experiment by name."""
        experiment_dir = self._experiments_dir / name
        if not experiment_dir.exists():
            return None

        schema_path = experiment_dir / "schema.json"
        result_path = experiment_dir / "result.json"

        if not schema_path.exists() or not result_path.exists():
            return None

        schema = SimulationSchema.model_validate(json.loads(schema_path.read_text()))
        result = SimulationResult.model_validate(json.loads(result_path.read_text()))
        return schema, result

    def compare(self, name_a: str, name_b: str) -> dict[str, Any]:
        """Compare two experiments by their metrics."""
        exp_a = self.load(name_a)
        exp_b = self.load(name_b)

        if exp_a is None:
            return {"error": f"Experiment '{name_a}' not found"}
        if exp_b is None:
            return {"error": f"Experiment '{name_b}' not found"}

        schema_a, result_a = exp_a
        schema_b, result_b = exp_b

        # Compare metrics
        all_keys = set(result_a.metrics.keys()) | set(result_b.metrics.keys())
        metric_comparison: dict[str, dict[str, Any]] = {}
        for key in sorted(all_keys):
            val_a = result_a.metrics.get(key)
            val_b = result_b.metrics.get(key)
            diff = None
            if val_a is not None and val_b is not None:
                diff = val_b - val_a
            metric_comparison[key] = {"a": val_a, "b": val_b, "diff": diff}

        # Compare parameters
        params_a = schema_a.to_flat_params()
        params_b = schema_b.to_flat_params()
        all_params = set(params_a.keys()) | set(params_b.keys())
        param_diff: dict[str, dict[str, Any]] = {}
        for key in sorted(all_params):
            pa = params_a.get(key)
            pb = params_b.get(key)
            if pa != pb:
                param_diff[key] = {"a": pa, "b": pb}

        return {
            "name_a": name_a,
            "name_b": name_b,
            "kind_a": schema_a.kind,
            "kind_b": schema_b.kind,
            "metrics": metric_comparison,
            "parameter_differences": param_diff,
        }

    @staticmethod
    def _compute_hash(data: dict) -> str:
        canonical = json.dumps(data, sort_keys=True, default=str)
        return hashlib.sha256(canonical.encode()).hexdigest()[:12]
