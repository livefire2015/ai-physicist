from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

AgentMode = Literal["primary", "subagent", "all"]
AgentCategory = Literal["exploration", "specialist", "advisor", "utility"]
AgentCost = Literal["FREE", "CHEAP", "EXPENSIVE"]


@dataclass(frozen=True)
class DelegationTrigger:
    domain: str
    trigger: str


@dataclass(frozen=True)
class AgentPromptMetadata:
    category: AgentCategory
    cost: AgentCost
    triggers: tuple[DelegationTrigger, ...]
    use_when: tuple[str, ...] = ()
    avoid_when: tuple[str, ...] = ()
    prompt_alias: str | None = None
    key_trigger: str | None = None


@dataclass
class AgentConfig:
    name: str
    description: str
    mode: AgentMode
    model: str
    prompt: str
    temperature: float = 0.1
    variant: str | None = None
    permission: dict[str, str] = field(default_factory=dict)
    metadata: AgentPromptMetadata | None = None


@dataclass(frozen=True)
class AvailableAgent:
    name: str
    description: str
    metadata: AgentPromptMetadata


@dataclass(frozen=True)
class AvailableCategory:
    name: str
    description: str
    model: str | None = None


@dataclass(frozen=True)
class AvailableSkill:
    name: str
    description: str
    location: Literal["user", "project", "plugin"] = "plugin"
