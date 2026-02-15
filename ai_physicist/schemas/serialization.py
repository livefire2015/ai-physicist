"""YAML serialization for simulation schemas with content-hash versioning.

Schemas are saved as YAML files for human readability and experiment tracking.
Each save includes a content hash for reproducibility.
"""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import yaml

from .base import SimulationSchema


def _compute_hash(data: dict) -> str:
    """Deterministic content hash of schema data."""
    canonical = json.dumps(data, sort_keys=True, default=str)
    return hashlib.sha256(canonical.encode()).hexdigest()[:12]


def save_schema(schema: SimulationSchema, path: Path, *, auto_version: bool = True) -> Path:
    """Save a simulation schema as YAML with optional version tracking."""
    data = schema.model_dump(mode="json", exclude_none=True)

    if auto_version:
        data.setdefault("metadata", {})
        data["metadata"]["saved_at"] = datetime.now(timezone.utc).isoformat()
        data["metadata"]["schema_hash"] = _compute_hash(data)

    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        yaml.dump(data, f, default_flow_style=False, sort_keys=False, allow_unicode=True)

    return path


def schema_to_yaml(schema: SimulationSchema) -> str:
    """Serialize a schema to a YAML string (no file I/O)."""
    data = schema.model_dump(mode="json", exclude_none=True)
    return yaml.dump(data, default_flow_style=False, sort_keys=False, allow_unicode=True)


def load_schema(path: Path) -> SimulationSchema:
    """Load a simulation schema from a YAML file."""
    with path.open("r", encoding="utf-8") as f:
        data = yaml.safe_load(f)

    if not isinstance(data, dict):
        raise ValueError(f"Schema file must contain a YAML mapping, got {type(data).__name__}")

    return SimulationSchema.model_validate(data)
