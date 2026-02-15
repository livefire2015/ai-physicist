from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
import itertools
from threading import RLock, Thread
from typing import Callable, Any

from ai_physicist.shared import log


@dataclass
class BackgroundTask:
    id: str
    description: str
    prompt: str
    agent: str
    parent_session_id: str
    session_id: str
    status: str
    queued_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    output: str | None = None
    error: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class LaunchInput:
    description: str
    prompt: str
    agent: str
    parent_session_id: str
    session_id: str
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class ResumeInput:
    session_id: str
    prompt: str
    parent_session_id: str


class BackgroundManager:
    def __init__(self, max_parallel_per_key: int = 2) -> None:
        self._lock = RLock()
        self._counter = itertools.count(1)
        self._tasks: dict[str, BackgroundTask] = {}
        self._session_index: dict[str, str] = {}
        self._max_parallel_per_key = max_parallel_per_key

    def launch(self, launch_input: LaunchInput, run_fn: Callable[[str], str]) -> BackgroundTask:
        with self._lock:
            task_id = f"bg_{next(self._counter):06d}"
            task = BackgroundTask(
                id=task_id,
                description=launch_input.description,
                prompt=launch_input.prompt,
                agent=launch_input.agent,
                parent_session_id=launch_input.parent_session_id,
                session_id=launch_input.session_id,
                status="pending",
                queued_at=datetime.now(timezone.utc),
                metadata=launch_input.metadata,
            )
            self._tasks[task_id] = task
            self._session_index[task.session_id] = task.id

        thread = Thread(target=self._run_task, args=(task_id, run_fn), daemon=True)
        thread.start()
        return task

    def resume(self, resume_input: ResumeInput, run_fn: Callable[[str], str]) -> BackgroundTask:
        with self._lock:
            existing_id = self._session_index.get(resume_input.session_id)
            if not existing_id:
                raise ValueError(f"No background task found for session_id={resume_input.session_id}")
            existing = self._tasks[existing_id]
            task_id = f"bg_{next(self._counter):06d}"
            resumed = BackgroundTask(
                id=task_id,
                description=f"Continue: {existing.description}",
                prompt=resume_input.prompt,
                agent=existing.agent,
                parent_session_id=resume_input.parent_session_id,
                session_id=resume_input.session_id,
                status="pending",
                queued_at=datetime.now(timezone.utc),
                metadata={"resumed_from": existing.id},
            )
            self._tasks[task_id] = resumed
            self._session_index[resumed.session_id] = resumed.id

        thread = Thread(target=self._run_task, args=(task_id, run_fn), daemon=True)
        thread.start()
        return resumed

    def _run_task(self, task_id: str, run_fn: Callable[[str], str]) -> None:
        with self._lock:
            task = self._tasks[task_id]
            task.status = "running"
            task.started_at = datetime.now(timezone.utc)

        log("[background-manager] task started", {"task_id": task_id, "session_id": task.session_id, "agent": task.agent})

        try:
            output = run_fn(task.prompt)
            with self._lock:
                task.status = "completed"
                task.output = output
                task.completed_at = datetime.now(timezone.utc)
        except Exception as error:  # noqa: BLE001
            with self._lock:
                task.status = "error"
                task.error = str(error)
                task.completed_at = datetime.now(timezone.utc)
            log("[background-manager] task failed", {"task_id": task_id, "error": str(error)})

    def get_task(self, task_id: str) -> BackgroundTask | None:
        with self._lock:
            return self._tasks.get(task_id)

    def get_tasks_by_parent_session(self, session_id: str) -> list[BackgroundTask]:
        with self._lock:
            return [task for task in self._tasks.values() if task.parent_session_id == session_id]

    def find_by_session(self, session_id: str) -> BackgroundTask | None:
        with self._lock:
            task_id = self._session_index.get(session_id)
            if task_id is None:
                return None
            return self._tasks.get(task_id)

    def cancel(self, task_id: str) -> bool:
        with self._lock:
            task = self._tasks.get(task_id)
            if task is None:
                return False
            if task.status in {"completed", "error", "cancelled"}:
                return False
            task.status = "cancelled"
            task.completed_at = datetime.now(timezone.utc)
            return True

    def cancel_all(self, parent_session_id: str | None = None) -> int:
        with self._lock:
            targets = [
                task for task in self._tasks.values()
                if task.status in {"pending", "running"}
                and (parent_session_id is None or task.parent_session_id == parent_session_id)
            ]
            for task in targets:
                task.status = "cancelled"
                task.completed_at = datetime.now(timezone.utc)
            return len(targets)
