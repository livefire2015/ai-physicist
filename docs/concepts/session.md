---
title: Sessions
summary: How conversation state is tracked per agent interaction, including delegation and background tasks.
read_when:
  - Debugging session isolation between agents
  - Understanding how conversation history is managed
  - Working with background tasks and their session context
---

# Sessions

A session is a conversation thread between a user (or delegating agent) and a specific agent. Sessions track message history and provide context continuity across multiple tool-call rounds within a single agent loop.

## Session Store

`SessionStore` in `ai_physicist/features/session_store.py` manages all sessions:

```python
@dataclass
class SessionContext:
    id: str                    # "ses_000001", auto-generated
    agent: str                 # "simulation-engineer"
    model: str                 # "anthropic/claude-sonnet-4-5"
    parent_id: str | None      # Parent session (for delegation chains)
    history: list[str]         # Message history
```

Sessions are created lazily:

- `session_store.create(agent, model)` -- new session with auto-generated ID.
- `session_store.ensure(session_id, agent, model)` -- return existing or create.

## Session IDs

The interactive CLI uses a fixed `session_id = "interactive"`. Delegated subagent sessions get auto-generated IDs (`ses_NNNNNN`). Background tasks create their own sessions linked to the parent via `parent_id`.

## History Window

`session_store.get_history(session_id)` returns the last ~10 messages. This is a sliding window, not the full history -- it keeps the context window manageable while providing enough recent context for the agent to stay coherent.

Messages are appended via `session_store.append(session_id, message, role)`.

## Delegation and Parent Sessions

When Newton delegates to Euler, the delegation creates a child session:

```
interactive (Newton)
  └── ses_000001 (Euler, parent_id="interactive")
        └── ses_000002 (Boltzmann, parent_id="ses_000001")
```

The `parent_id` chain lets you trace how a task was broken down across agents. Each session maintains its own independent history.

## Background Task Sessions

When `delegate_simulation` runs with `run_in_background: true`:

1. `BackgroundManager` launches the subagent loop in a thread.
2. A new session is created for the background task.
3. The parent session receives the `task_id` immediately.
4. `background_output` reads from the background session when polled.
5. `background_cancel` aborts the background session's execution.

Background sessions are isolated -- they don't append to the parent's history until the result is explicitly retrieved.

## Session and Tool Context

Every tool execution carries a `ToolContext` that includes the session:

```python
@dataclass
class ToolContext:
    session_id: str
    call_id: str
    parent_agent: str | None = None
    delegation_depth: int = 0
```

Hooks receive the `session_id` and can use it for per-session state tracking (e.g., `stop-guard` counts tool calls per session to prevent infinite loops).

## No Persistence Across Restarts

Sessions currently live in memory only. When the process exits, all session history is lost. Experiment results are persisted separately via [Experiment Tracking](/docs/concepts/experiment-tracking), which is the durable record of completed work.
