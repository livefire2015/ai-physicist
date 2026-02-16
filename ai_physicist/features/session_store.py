from __future__ import annotations

from dataclasses import dataclass, field
import itertools
from threading import RLock


@dataclass
class SessionContext:
    id: str
    agent: str
    model: str
    parent_id: str | None
    history: list[str] = field(default_factory=list)


class SessionStore:
    def __init__(self) -> None:
        self._lock = RLock()
        self._sessions: dict[str, SessionContext] = {}
        self._counter = itertools.count(1)

    def create(self, agent: str, model: str, parent_id: str | None = None) -> SessionContext:
        with self._lock:
            session_id = f"ses_{next(self._counter):06d}"
            context = SessionContext(id=session_id, agent=agent, model=model, parent_id=parent_id)
            self._sessions[session_id] = context
            return context

    def ensure(self, session_id: str, agent: str, model: str, parent_id: str | None = None) -> SessionContext:
        with self._lock:
            context = self._sessions.get(session_id)
            if context is not None:
                return context
            context = SessionContext(id=session_id, agent=agent, model=model, parent_id=parent_id)
            self._sessions[session_id] = context
            return context

    def get(self, session_id: str) -> SessionContext | None:
        with self._lock:
            return self._sessions.get(session_id)

    def append(self, session_id: str, message: str, role: str | None = None) -> None:
        with self._lock:
            context = self._sessions.get(session_id)
            if context is None:
                return
            if role:
                context.history.append(f"[{role}] {message}")
            else:
                context.history.append(message)

    def get_history(self, session_id: str) -> list[str]:
        with self._lock:
            context = self._sessions.get(session_id)
            if context is None:
                return []
            return list(context.history)

    def delete(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)
