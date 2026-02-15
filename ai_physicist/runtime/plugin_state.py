from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class ModelCacheState:
    context_limit_cache: dict[str, int] = field(default_factory=dict)
    anthropic_context_1m_enabled: bool = False


def create_model_cache_state() -> ModelCacheState:
    return ModelCacheState()
