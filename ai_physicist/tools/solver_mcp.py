from __future__ import annotations

from dataclasses import dataclass
import json
import re
from typing import Any

from ai_physicist.features.solver_mcp_manager import (
    SolverMcpClientInfo,
    SolverMcpManager,
    SolverMcpServerContext,
)


@dataclass
class SolverMcpArgs:
    mcp_name: str
    tool_name: str | None = None
    resource_name: str | None = None
    prompt_name: str | None = None
    arguments: str | dict[str, Any] | None = None
    grep: str | None = None


def _validate_operation(args: SolverMcpArgs) -> tuple[str, str]:
    operations: list[tuple[str, str]] = []
    if args.tool_name:
        operations.append(("tool", args.tool_name))
    if args.resource_name:
        operations.append(("resource", args.resource_name))
    if args.prompt_name:
        operations.append(("prompt", args.prompt_name))

    if not operations:
        raise ValueError(
            "Missing operation. Exactly one of tool_name, resource_name, or prompt_name must be provided."
        )

    if len(operations) > 1:
        raise ValueError(
            "Multiple operations provided. Exactly one of tool_name, resource_name, or prompt_name is allowed."
        )

    return operations[0]


def _parse_arguments(raw_args: str | dict[str, Any] | None) -> dict[str, Any]:
    if raw_args is None:
        return {}

    if isinstance(raw_args, dict):
        return raw_args

    encoded = raw_args.strip()
    if encoded.startswith("'") and encoded.endswith("'"):
        encoded = encoded[1:-1]

    parsed = json.loads(encoded)
    if not isinstance(parsed, dict):
        raise ValueError("arguments must decode to a JSON object")
    return parsed


def _apply_grep_filter(output: str, pattern: str | None) -> str:
    if not pattern:
        return output

    try:
        regex = re.compile(pattern, flags=re.IGNORECASE)
    except re.error:
        return output

    lines = output.splitlines()
    filtered = [line for line in lines if regex.search(line)]
    if filtered:
        return "\n".join(filtered)
    return f"[grep] No lines matched pattern: {pattern}"


def execute_solver_mcp(
    args: SolverMcpArgs,
    manager: SolverMcpManager,
    server_contexts: dict[str, SolverMcpServerContext],
    session_id: str,
) -> str:
    operation_type, operation_name = _validate_operation(args)

    context = server_contexts.get(args.mcp_name)
    if context is None:
        available = ", ".join(sorted(server_contexts)) or "none"
        raise ValueError(f'MCP server "{args.mcp_name}" not found. Available: {available}')

    info = SolverMcpClientInfo(server_name=args.mcp_name, session_id=session_id, skill_name=context.skill_name)
    parsed_args = _parse_arguments(args.arguments)

    if operation_type == "tool":
        result = manager.call_tool(info, context, operation_name, parsed_args)
    elif operation_type == "resource":
        result = manager.read_resource(info, context, operation_name)
    else:
        prompt_args = {key: str(value) for key, value in parsed_args.items()}
        result = manager.get_prompt(info, context, operation_name, prompt_args)

    output = json.dumps(result, indent=2, sort_keys=True, default=str)
    return _apply_grep_filter(output, args.grep)
