---
title: Agent Loop
summary: How the LLM-tool execution cycle works, from user message to final response.
read_when:
  - Debugging why an agent produced unexpected output
  - Understanding the tool execution pipeline
  - Adding a new tool or modifying tool execution behavior
---

# Agent Loop

The agent loop is the core execution cycle: send messages to the LLM, receive tool calls, execute them with hooks, feed results back, and repeat until the LLM produces a final text response.

## Entry Points

There are two ways into the loop:

1. **Interactive chat**: `runtime.chat_message(message, session_id)` resolves the primary agent (Newton by default) and enters the loop.
2. **Delegation**: `DelegateSimulationTool.execute()` spawns a subagent with its own loop, incrementing `delegation_depth`.

Both paths converge on `LLMClient.run_agent_loop()`.

## How It Works

```
User message
  |
  v
run_agent_loop(system_prompt, user_message, tools, tool_executor)
  |
  v
+---> LLM call (litellm.completion)
|       |
|       v
|     Response has tool_calls?
|       |            |
|      Yes           No --> return final content
|       |
|       v
|     For each tool_call:
|       parse (id, name, arguments)
|       |
|       v
|       tool_executor(fn_name, fn_args, session_id)
|         |
|         v
|       tool_before hooks (can raise ValueError to block)
|         |
|         v
|       execute handler
|         |
|         v
|       tool_after hooks (can transform output)
|         |
|         v
|       append {"role": "tool", "tool_call_id": id, "content": result}
|       |
+-------+ (loop back to LLM)
```

## LLM Call

`LLMClient.chat_completion()` calls `litellm.completion()` with:

- `messages`: accumulated conversation (system + user + assistant + tool results)
- `tools`: JSON schema for each available tool
- `model`: resolved per-agent (see [Agents](/docs/concepts/agent))
- `temperature`: agent-specific (default `0.1`)
- `max_tokens`: `16384`

## Tool Execution

When the LLM returns `tool_calls`, each call is processed sequentially:

1. **Parse arguments**: JSON string from `function.arguments` is decoded.
2. **Run `tool_before` hooks**: Any hook can `raise ValueError` to block execution. The error message becomes the tool result, so the LLM can adjust.
3. **Execute the handler**: The tool function runs with `(args, session_id)`.
4. **Run `tool_after` hooks**: Each hook receives `(tool_name, args, output, session_id)` and returns the (possibly transformed) output.
5. **Append result**: The output string is added to `messages` as a tool role message.

See [Hooks](/docs/concepts/hooks) for the three-tier hook system.

## Termination

The loop ends when:

- The LLM response contains no `tool_calls` (final text answer).
- `max_turns` (default `20`) is reached.
- A tool raises an unrecoverable exception.

## Delegation

When Newton decides to delegate (e.g., "ask Euler about solver stability"), it calls the `delegate_simulation` tool, which:

1. Resolves the target agent from `category` or `subagent_type`.
2. Resolves the solver MCP backend.
3. Checks `delegation_depth < 4`.
4. Starts a new agent loop with the subagent's system prompt and tools.
5. Returns the subagent's final response as the tool result.

Primary agents (`simulation-engineer`, `deep-simulation-engineer`, `orchestration-physicist`) can delegate. Subagents cannot delegate further unless their depth budget allows it.

## Background Execution

The delegation tool supports `run_in_background: true`, which:

1. Launches the subagent loop in a separate thread via `BackgroundManager`.
2. Returns a `task_id` immediately.
3. The user (or agent) can poll with `background_output` or cancel with `background_cancel`.

## Session History

Each agent loop appends to a `SessionStore` keyed by `session_id`. The store keeps the last ~10 messages for context window management. Sessions are created lazily via `session_store.ensure(session_id, agent, model)`.

See [Sessions](/docs/concepts/session) for session lifecycle details.

## The 9 Tools

These are the tools available to agents (subject to per-agent restrictions):

| Tool | Description |
|------|-------------|
| `run_simulation` | Run a simulation with MCP-aware solver routing |
| `define_simulation` | Create a schema with dimensional + bounds validation |
| `modify_parameters` | Targeted parameter updates with re-validation |
| `validate_results` | Conservation laws, convergence, NaN/Inf checks |
| `dimensional_analysis` | Unit consistency checking |
| `search_results` | Search past experiments by kind/query/metric |
| `solver_mcp` | Direct MCP tool/resource/prompt operations |
| `background_output` | Read background task output |
| `background_cancel` | Cancel background tasks |

Subagents see all tools except `run_simulation` (see [Agents](/docs/concepts/agent#tool-restrictions)).
