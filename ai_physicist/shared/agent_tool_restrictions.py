from __future__ import annotations


AGENT_RESTRICTIONS: dict[str, dict[str, bool]] = {
    "schema-explorer": {
        "run_simulation": False,
        "delegate_simulation": False,
        "call_physicist": False,
    },
    "reference-librarian": {
        "run_simulation": False,
        "delegate_simulation": False,
        "call_physicist": False,
    },
    "validation-physicist": {
        "delegate_simulation": False,
    },
    "orchestration-physicist": {
        "run_simulation": False,
    },
    "worker": {
        "delegate_simulation": False,  # Workers cannot delegate further
    },
    "visualization": {
        "run_simulation": False,
        "delegate_simulation": False,
    },
}


def get_agent_tool_restrictions(agent_name: str) -> dict[str, bool]:
    direct_match = AGENT_RESTRICTIONS.get(agent_name)
    if direct_match is not None:
        return direct_match
    lower_name = agent_name.lower()
    for key, value in AGENT_RESTRICTIONS.items():
        if key.lower() == lower_name:
            return value
    return {}
