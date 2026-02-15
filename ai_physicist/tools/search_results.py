"""Search past simulation results in the experiments directory."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from ai_physicist.shared.logger import log


def search_results(args: dict[str, Any], session_id: str) -> str:
    """Search past experiment results by query, kind, or metric filters."""
    directory = Path(args.get("directory", "."))
    experiments_dir = directory / "experiments"
    query = args.get("query", "").lower()
    kind_filter = args.get("kind", "").lower()
    metric_name = args.get("metric")
    metric_min = args.get("metric_min")
    metric_max = args.get("metric_max")

    if not experiments_dir.exists():
        return f"No experiments directory found at {experiments_dir}"

    matches: list[dict[str, Any]] = []

    for result_file in sorted(experiments_dir.rglob("*.json")):
        try:
            data = json.loads(result_file.read_text())
        except (json.JSONDecodeError, OSError):
            continue

        # Filter by kind
        result_kind = str(data.get("kind", "")).lower()
        if kind_filter and kind_filter not in result_kind:
            continue

        # Filter by text query
        if query:
            text = json.dumps(data).lower()
            if query not in text:
                continue

        # Filter by metric range
        if metric_name:
            metrics = data.get("metrics", {})
            value = metrics.get(metric_name)
            if value is None:
                continue
            if metric_min is not None and value < metric_min:
                continue
            if metric_max is not None and value > metric_max:
                continue

        matches.append({
            "path": str(result_file.relative_to(directory)),
            "kind": data.get("kind", "unknown"),
            "summary": str(data.get("summary", ""))[:100],
            "metrics": {k: v for k, v in data.get("metrics", {}).items() if isinstance(v, (int, float))},
        })

        if len(matches) >= 20:
            break

    if not matches:
        return "No matching experiment results found."

    lines = [f"Found {len(matches)} result(s):"]
    for m in matches:
        metrics_str = ", ".join(f"{k}={v:.4g}" for k, v in m["metrics"].items())
        lines.append(f"\n  {m['path']}")
        lines.append(f"    kind: {m['kind']}")
        lines.append(f"    summary: {m['summary']}")
        if metrics_str:
            lines.append(f"    metrics: {metrics_str}")

    log("[search-results]", {"matches": len(matches), "query": query})
    return "\n".join(lines)
