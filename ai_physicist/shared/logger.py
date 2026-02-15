from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


def log(message: str, payload: dict[str, Any] | None = None) -> None:
    timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    if payload:
        print(f"[{timestamp}] {message} | {payload}")
        return
    print(f"[{timestamp}] {message}")
