"""Batch simulation mode — run a schema YAML file directly."""

from __future__ import annotations

import json
from pathlib import Path

import yaml
from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from ai_physicist.schemas.base import SimulationSchema

console = Console()


def run_batch(
    schema_file: Path,
    directory: Path = Path("."),
    category: str = "quick-scan",
    save_path: Path | None = None,
) -> None:
    """Load a schema YAML, run via the runtime, and display/save results."""
    from ai_physicist.runtime.index import create_ai_physicist_runtime

    if not schema_file.exists():
        console.print(f"[red]Schema file not found: {schema_file}[/red]")
        return

    # Load schema
    with schema_file.open() as f:
        data = yaml.safe_load(f)

    try:
        schema = SimulationSchema.model_validate(data)
    except Exception as e:
        console.print(f"[red]Schema validation failed: {e}[/red]")
        return

    console.print(Panel.fit(
        f"[bold]Kind:[/bold] {schema.kind}\n"
        f"[bold]Parameters:[/bold] {len(schema.parameters)}\n"
        f"[bold]Category:[/bold] {category}",
        title="Running Simulation",
    ))

    # Bootstrap runtime
    runtime = create_ai_physicist_runtime(directory)

    # Execute via run_simulation tool
    with console.status("[bold cyan]Running simulation...[/bold cyan]"):
        result = runtime.execute_tool("run_simulation", {
            "description": f"Batch run: {schema.kind} from {schema_file.name}",
            "schema": schema.model_dump(mode="json", exclude_none=True),
            "category": category,
        }, session_id="batch")

    # Display results
    console.print()
    console.print(Panel(result, title="[bold green]Results[/bold green]", border_style="green"))

    # Save if requested
    if save_path:
        save_path.parent.mkdir(parents=True, exist_ok=True)
        save_path.write_text(json.dumps({
            "schema_file": str(schema_file),
            "category": category,
            "result": result,
        }, indent=2))
        console.print(f"\n[dim]Results saved to {save_path}[/dim]")
