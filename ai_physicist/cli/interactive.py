"""Interactive chat mode — REPL with the Newton agent."""

from __future__ import annotations

from pathlib import Path

from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel

console = Console()


def run_interactive(
    directory: Path = Path("."),
    ui_selected_model: str | None = None,
) -> None:
    """Run the interactive chat REPL."""
    from ai_physicist.runtime.index import create_ai_physicist_runtime

    console.print(Panel.fit(
        "[bold cyan]ai-physicist[/bold cyan] — Multi-model multi-agent physics simulation system\n"
        "Type your simulation request. Commands: /quit, /agents, /solvers, /tools",
        title="Newton",
    ))

    runtime = create_ai_physicist_runtime(directory, ui_selected_model=ui_selected_model)
    session_id = "interactive"

    # Create a session for history tracking
    runtime.bundle.managers.session_store.create(
        agent="simulation-engineer",
        model=runtime.bundle.agents.get("simulation-engineer", next(iter(runtime.bundle.agents.values()))).model,
    )

    while True:
        try:
            user_input = console.input("\n[bold green]you>[/bold green] ").strip()
        except (EOFError, KeyboardInterrupt):
            console.print("\n[dim]Goodbye.[/dim]")
            break

        if not user_input:
            continue

        if user_input.lower() in ("/quit", "/exit", "/q"):
            console.print("[dim]Goodbye.[/dim]")
            break

        if user_input.lower() == "/agents":
            _show_agents(runtime)
            continue

        if user_input.lower() == "/solvers":
            _show_solvers(runtime)
            continue

        if user_input.lower() == "/tools":
            _show_tools(runtime)
            continue

        # Route through Newton agent
        with console.status("[bold cyan]Newton is thinking...[/bold cyan]"):
            response = runtime.chat_message(user_input, session_id=session_id)

        console.print()
        console.print(Panel(Markdown(response), title="[bold cyan]Newton[/bold cyan]", border_style="cyan"))


def _show_agents(runtime) -> None:
    from rich.table import Table

    table = Table(title="Agents")
    table.add_column("Name", style="cyan")
    table.add_column("Alias", style="bold")
    table.add_column("Mode")
    table.add_column("Model", style="yellow")

    for agent in runtime.bundle.agents.values():
        alias = agent.metadata.prompt_alias if agent.metadata and agent.metadata.prompt_alias else "-"
        table.add_row(agent.name, alias, agent.mode, agent.model)

    console.print(table)


def _show_solvers(runtime) -> None:
    from rich.table import Table

    servers = runtime.bundle.managers.solver_mcp_servers
    table = Table(title="MCP Solvers")
    table.add_column("Name", style="cyan")
    table.add_column("Type")

    for name, ctx in servers.items():
        table.add_row(name, str(ctx.config.get("type", "builtin")))

    console.print(table)


def _show_tools(runtime) -> None:
    from rich.table import Table

    table = Table(title="Tools")
    table.add_column("Name", style="cyan")

    for name in sorted(runtime.bundle.tools.filtered_tools.keys()):
        table.add_row(name)

    console.print(table)
