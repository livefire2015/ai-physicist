from __future__ import annotations

from .types import AvailableAgent, AvailableCategory, AvailableSkill


def build_key_triggers_section(agents: list[AvailableAgent]) -> str:
    triggers = [agent.metadata.key_trigger for agent in agents if agent.metadata and agent.metadata.key_trigger]
    if not triggers:
        return ""
    lines = "\n".join(f"- {trigger}" for trigger in triggers)
    return f"### Key Triggers\n{lines}"


def build_tool_selection_table(agents: list[AvailableAgent]) -> str:
    rows = ["| Resource | Cost | Use When |", "|----------|------|----------|"]
    rows.append("| `run_simulation` | FREE | Schema and parameters are already known |")
    for agent in agents:
        rows.append(f"| `{agent.name}` | {agent.metadata.cost} | {agent.description} |")
    return "\n".join(rows)


def build_delegation_table(agents: list[AvailableAgent]) -> str:
    rows = ["| Domain | Delegate To | Trigger |", "|--------|-------------|---------|"]
    for agent in agents:
        for trigger in agent.metadata.triggers:
            rows.append(f"| {trigger.domain} | `{agent.name}` | {trigger.trigger} |")
    return "\n".join(rows)


def build_category_skill_guide(categories: list[AvailableCategory], skills: list[AvailableSkill]) -> str:
    category_rows = "\n".join(
        f"| `{category.name}` | {category.description} | {category.model or 'inherit'} |"
        for category in categories
    )
    skill_rows = "\n".join(
        f"| `{skill.name}` | {skill.description} | {skill.location} |"
        for skill in skills
    )

    if not category_rows:
        category_rows = "| (none) | No categories configured | inherit |"
    if not skill_rows:
        skill_rows = "| (none) | No skills configured | plugin |"

    return (
        "### Category + Skill Delegation\n"
        "| Category | Domain | Model |\n"
        "|----------|--------|-------|\n"
        f"{category_rows}\n\n"
        "| Skill | Domain | Source |\n"
        "|------|--------|--------|\n"
        f"{skill_rows}"
    )
