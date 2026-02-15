"""CLI entry point for ai-physicist."""

from __future__ import annotations


def main() -> None:
    from ai_physicist.cli.app import app

    app()


if __name__ == "__main__":
    main()
