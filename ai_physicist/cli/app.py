"""CLI entry point for ai-physicist.

Commands:
  chat       Interactive chat with Newton (primary agent)
  run        Batch-run a simulation from a YAML schema file
  validate   Validate a schema file
  agents     List available agents
  solvers    List available MCP solvers
"""

from __future__ import annotations

from pathlib import Path

import typer
from rich.console import Console

app = typer.Typer(
    name="ai-physicist",
    help="Multi-model multi-agent system for numerical physics simulations.",
    no_args_is_help=True,
)
console = Console()


@app.command()
def chat(
    directory: Path = typer.Option(".", "--dir", "-d", help="Working directory"),
    model: str | None = typer.Option(None, "--model", "-m", help="Override primary agent model"),
) -> None:
    """Interactive chat with the Newton agent."""
    from .interactive import run_interactive

    run_interactive(directory=directory, ui_selected_model=model)


@app.command()
def run(
    schema_file: Path = typer.Argument(..., help="Path to simulation schema YAML file"),
    directory: Path = typer.Option(".", "--dir", "-d", help="Working directory"),
    category: str = typer.Option("quick-scan", "--category", "-c", help="Simulation category"),
    save: Path | None = typer.Option(None, "--save", "-s", help="Save results to JSON file"),
) -> None:
    """Batch-run a simulation from a YAML schema file."""
    from .batch import run_batch

    run_batch(schema_file=schema_file, directory=directory, category=category, save_path=save)


@app.command()
def validate(
    schema_file: Path = typer.Argument(..., help="Path to simulation schema YAML file"),
) -> None:
    """Validate a simulation schema file (dimensional analysis + bounds checking)."""
    from ai_physicist.schemas.base import SimulationSchema
    from ai_physicist.schemas.validation import DimensionalAnalyzer, ParameterBoundsChecker

    import yaml

    if not schema_file.exists():
        console.print(f"[red]File not found: {schema_file}[/red]")
        raise typer.Exit(1)

    with schema_file.open() as f:
        data = yaml.safe_load(f)

    try:
        schema = SimulationSchema.model_validate(data)
    except Exception as e:
        console.print(f"[red]Schema validation failed: {e}[/red]")
        raise typer.Exit(1)

    console.print(f"[bold]Schema:[/bold] {schema.kind}")
    console.print(f"[bold]Parameters:[/bold] {len(schema.parameters)}")

    analyzer = DimensionalAnalyzer()
    dim_issues = analyzer.check_schema(schema)

    checker = ParameterBoundsChecker()
    bounds_issues = checker.check(schema)

    if dim_issues:
        console.print(f"\n[yellow]Dimensional issues ({len(dim_issues)}):[/yellow]")
        for issue in dim_issues:
            console.print(f"  ! {issue}")

    if bounds_issues:
        console.print(f"\n[yellow]Bounds issues ({len(bounds_issues)}):[/yellow]")
        for issue in bounds_issues:
            console.print(f"  ! {issue}")

    if not dim_issues and not bounds_issues:
        console.print("[green]Validation passed — no issues found.[/green]")


@app.command()
def agents(
    directory: Path = typer.Option(".", "--dir", "-d", help="Working directory"),
) -> None:
    """List available agents and their configurations."""
    from rich.table import Table

    from ai_physicist.runtime.index import create_ai_physicist_runtime

    runtime = create_ai_physicist_runtime(directory)

    table = Table(title="Available Agents")
    table.add_column("Name", style="cyan")
    table.add_column("Alias", style="bold")
    table.add_column("Mode", style="green")
    table.add_column("Model", style="yellow")

    for agent in runtime.bundle.agents.values():
        alias = agent.metadata.prompt_alias if agent.metadata and agent.metadata.prompt_alias else "-"
        table.add_row(agent.name, alias, agent.mode, agent.model)

    console.print(table)


@app.command()
def solvers(
    directory: Path = typer.Option(".", "--dir", "-d", help="Working directory"),
) -> None:
    """List available MCP solver backends."""
    from rich.table import Table

    from ai_physicist.runtime.index import create_ai_physicist_runtime

    runtime = create_ai_physicist_runtime(directory)
    servers = runtime.bundle.managers.solver_mcp_servers

    table = Table(title="Available MCP Solvers")
    table.add_column("Name", style="cyan")
    table.add_column("Type", style="green")
    table.add_column("Source", style="yellow")

    for name, ctx in servers.items():
        server_type = ctx.config.get("type", "unknown")
        source = ctx.config.get("source", "builtin")
        table.add_row(name, str(server_type), str(source))

    console.print(table)


@app.command()
def experiments(
    directory: Path = typer.Option(".", "--dir", "-d", help="Working directory"),
    kind: str | None = typer.Option(None, "--kind", "-k", help="Filter by simulation kind"),
    tag: str | None = typer.Option(None, "--tag", "-t", help="Filter by tag"),
) -> None:
    """List tracked experiments."""
    from rich.table import Table

    from ai_physicist.features.experiment_tracker import ExperimentTracker

    tracker = ExperimentTracker(directory)
    exps = tracker.list_experiments(kind=kind, tag=tag)

    if not exps:
        console.print("[dim]No experiments found.[/dim]")
        return

    table = Table(title=f"Experiments ({len(exps)})")
    table.add_column("Name", style="cyan")
    table.add_column("Kind", style="green")
    table.add_column("Hash", style="yellow")
    table.add_column("Created", style="dim")
    table.add_column("Tags")

    for exp in exps:
        created = exp.get("created_at", "")[:19]
        tags_str = ", ".join(exp.get("tags", []))
        table.add_row(
            exp.get("name", "?"),
            exp.get("kind", "?"),
            exp.get("content_hash", "?")[:8],
            created,
            tags_str,
        )

    console.print(table)
