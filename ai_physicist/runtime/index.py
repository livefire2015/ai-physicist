from __future__ import annotations

from pathlib import Path

from ai_physicist.agents import create_builtin_agents
from ai_physicist.shared import log
from ai_physicist.shared.llm_client import LLMClient, discover_available_models, providers_from_models

from .create_hooks import create_hooks
from .create_managers import create_managers
from .create_tools import create_tools
from .plugin_config import load_plugin_config
from .plugin_interface import AiPhysicistRuntime
from .plugin_state import create_model_cache_state
from .types import RuntimeBundle, RuntimeContext


def create_ai_physicist_runtime(directory: str | Path, ui_selected_model: str | None = None) -> AiPhysicistRuntime:
    base_dir = Path(directory)
    log("[ai-physicist] runtime bootstrap", {"directory": str(base_dir)})

    config = load_plugin_config(base_dir)
    model_cache_state = create_model_cache_state()

    available_models = discover_available_models()
    connected_providers = providers_from_models(available_models)
    llm_client = LLMClient(default_model=config.system_default_model)

    agents = create_builtin_agents(
        config=config,
        available_models=available_models,
        connected_providers=connected_providers,
        ui_selected_model=ui_selected_model,
    )

    managers = create_managers(
        directory=base_dir,
        config=config,
        model_cache_state=model_cache_state,
        agents=agents,
        llm_client=llm_client,
    )
    tools = create_tools(config=config, agents=agents, managers=managers)
    hooks = create_hooks(config=config, managers=managers)

    bundle = RuntimeBundle(
        context=RuntimeContext(
            directory=base_dir,
            available_models=available_models,
            connected_providers=connected_providers,
        ),
        config=config,
        agents=agents,
        managers=managers,
        tools=tools,
        hooks=hooks,
    )
    return AiPhysicistRuntime(bundle=bundle)
