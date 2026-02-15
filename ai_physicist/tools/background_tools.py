from __future__ import annotations

from ai_physicist.features import BackgroundManager


def background_output(manager: BackgroundManager, task_id: str) -> str:
    task = manager.get_task(task_id)
    if task is None:
        return f"Task not found: {task_id}"

    if task.status in {"pending", "running"}:
        return (
            f"Task is still {task.status}.\n\n"
            f"Task ID: {task.id}\n"
            f"Session ID: {task.session_id}\n"
            f"Description: {task.description}"
        )

    if task.status == "cancelled":
        return f"Task {task.id} was cancelled."

    if task.status == "error":
        return f"Task {task.id} failed: {task.error or 'unknown error'}"

    return task.output or f"Task {task.id} completed with empty output."


def background_cancel(manager: BackgroundManager, task_id: str | None = None, all_tasks: bool = False, parent_session_id: str | None = None) -> str:
    if all_tasks:
        count = manager.cancel_all(parent_session_id=parent_session_id)
        return f"Cancelled {count} background task(s)."

    if task_id is None:
        return "Provide task_id or set all_tasks=True."

    cancelled = manager.cancel(task_id)
    if cancelled:
        return f"Cancelled task: {task_id}"
    return f"Task was not cancellable: {task_id}"
