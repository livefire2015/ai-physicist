from __future__ import annotations

from collections.abc import Callable
from typing import TypeVar

from .logger import log

HookT = TypeVar("HookT")


def safe_create_hook(name: str, factory: Callable[[], HookT], enabled: bool = True) -> HookT | None:
    if not enabled:
        return factory()
    try:
        return factory()
    except Exception as error:  # noqa: BLE001
        log("[safe-create-hook] Hook creation failed", {"hook": name, "error": str(error)})
        return None
