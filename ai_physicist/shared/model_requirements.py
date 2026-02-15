from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class FallbackEntry:
    providers: tuple[str, ...]
    model: str
    variant: str | None = None


@dataclass(frozen=True)
class ModelRequirement:
    fallback_chain: tuple[FallbackEntry, ...]
    requires_model: str | None = None
    requires_any_model: bool = False
    requires_provider: tuple[str, ...] = field(default_factory=tuple)


AGENT_MODEL_REQUIREMENTS: dict[str, ModelRequirement] = {
    "simulation-engineer": ModelRequirement(
        fallback_chain=(
            FallbackEntry(("anthropic", "openai"), "claude-opus-4-6", "max"),
            FallbackEntry(("openai",), "gpt-5.2", "high"),
            FallbackEntry(("google",), "gemini-3-pro", "high"),
        ),
        requires_any_model=True,
    ),
    "deep-simulation-engineer": ModelRequirement(
        fallback_chain=(
            FallbackEntry(("openai",), "gpt-5.3-codex", "medium"),
            FallbackEntry(("anthropic",), "claude-opus-4-6", "max"),
        ),
        requires_provider=("openai", "anthropic"),
    ),
    "solver-specialist": ModelRequirement(
        fallback_chain=(
            FallbackEntry(("openai",), "gpt-5.2", "medium"),
            FallbackEntry(("anthropic",), "claude-sonnet-4-5", "max"),
        ),
    ),
    "parameter-sweeper": ModelRequirement(
        fallback_chain=(
            FallbackEntry(("openai",), "gpt-5-mini", "medium"),
            FallbackEntry(("google",), "gemini-3-flash", "high"),
        ),
    ),
    "validation-physicist": ModelRequirement(
        fallback_chain=(
            FallbackEntry(("anthropic",), "claude-opus-4-6", "max"),
            FallbackEntry(("openai",), "gpt-5.2", "high"),
        ),
    ),
    "result-analyst": ModelRequirement(
        fallback_chain=(
            FallbackEntry(("openai",), "gpt-5.2", "medium"),
            FallbackEntry(("google",), "gemini-3-pro", "high"),
        ),
    ),
    "schema-explorer": ModelRequirement(
        fallback_chain=(
            FallbackEntry(("openai",), "gpt-5-nano", "medium"),
            FallbackEntry(("anthropic",), "claude-haiku-4-5", "max"),
        ),
    ),
    "reference-librarian": ModelRequirement(
        fallback_chain=(
            FallbackEntry(("google",), "gemini-3-flash", "high"),
            FallbackEntry(("openai",), "gpt-5-mini", "medium"),
        ),
    ),
    "orchestration-physicist": ModelRequirement(
        fallback_chain=(
            FallbackEntry(("anthropic",), "claude-sonnet-4-5", "max"),
            FallbackEntry(("openai",), "gpt-5.2", "high"),
        ),
    ),
    "worker": ModelRequirement(
        fallback_chain=(
            FallbackEntry(("anthropic",), "claude-sonnet-4-5", "medium"),
            FallbackEntry(("openai",), "gpt-5-mini", "medium"),
            FallbackEntry(("google",), "gemini-3-flash", "high"),
        ),
    ),
    "visualization": ModelRequirement(
        fallback_chain=(
            FallbackEntry(("anthropic",), "claude-haiku-4-5", "medium"),
            FallbackEntry(("openai",), "gpt-5-mini", "medium"),
            FallbackEntry(("google",), "gemini-3-flash", "medium"),
        ),
    ),
}
