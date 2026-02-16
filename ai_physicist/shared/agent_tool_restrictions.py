from __future__ import annotations


AGENT_RESTRICTIONS: dict[str, dict[str, bool]] = {
    "schema-explorer": {
        "run_simulation": False,
    },
    "reference-librarian": {
        "run_simulation": False,
    },
    "solver-specialist": {
        "run_simulation": False,
    },
    "parameter-sweeper": {
        "run_simulation": False,
    },
    "validation-physicist": {
        "run_simulation": False,
    },
    "result-analyst": {
        "run_simulation": False,
    },
    "visualization": {
        "run_simulation": False,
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
