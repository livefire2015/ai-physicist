---
title: Model Providers
summary: Multi-provider LLM integration via litellm, model resolution, and per-agent model assignment.
read_when:
  - Configuring which LLM models agents use
  - Adding a new LLM provider
  - Understanding the model resolution priority chain
---

# Model Providers

ai-physicist uses `litellm` as a unified interface to multiple LLM providers. Any model supported by litellm (Anthropic, OpenAI, Google, local endpoints) can be used by any agent.

## Provider Format

Models are identified by `provider/model-name`:

```
anthropic/claude-sonnet-4-5
openai/gpt-5.2
openai/gpt-5-mini
google/gemini-2.5-pro
anthropic/claude-opus-4-6
```

## Model Discovery

At startup, `discover_available_models()` queries litellm for all configured models:

```python
def discover_available_models() -> frozenset[str]:
    models = litellm.model_list or []
    if not models:
        models = list(litellm.models_by_provider.get("openai", []))
        models += list(litellm.models_by_provider.get("anthropic", []))
        models += list(litellm.models_by_provider.get("gemini", []))
    return frozenset(models) if models else _fallback_models()
```

If litellm introspection fails (missing API keys, network issues), a hardcoded fallback list is used so agents can still be constructed.

Connected providers are extracted from model IDs:

```python
providers = providers_from_models(models)
# ("anthropic", "google", "openai")
```

## Model Resolution Pipeline

Each agent's model is resolved through a priority chain defined in `ai_physicist/shared/model_resolution.py`:

```python
@dataclass
class ModelResolutionRequest:
    ui_selected_model: str | None       # 1. --model CLI flag
    user_model: str | None              # 2. Per-agent config override
    category_default_model: str | None  # 3. Category default
    fallback_chain: tuple[str, ...]     # 4. Agent-specific fallbacks
    available_models: frozenset[str]    # Validation set
    connected_providers: tuple[str, ...]
    system_default_model: str           # 5. Last resort
```

Priority order:

1. **UI-selected**: `--model` flag from CLI. Only applies to primary agents (Newton, Laplace).
2. **User config**: Per-agent override in `config.json`.
3. **Category default**: Model assigned to the simulation category (e.g., `high-fidelity` uses a stronger model).
4. **Agent fallback chain**: Built-in per-agent model preferences.
5. **System default**: `openai/gpt-5.2`.

The resolver validates that the chosen model exists in `available_models` and that its provider is in `connected_providers`.

## Category Defaults

Simulation categories can specify their own model:

```json
{
  "categories": {
    "quick-scan": {
      "model": "openai/gpt-5-mini"
    },
    "high-fidelity": {
      "model": "anthropic/claude-opus-4-6"
    },
    "inverse-problem": {},
    "uncertainty": {}
  }
}
```

When an agent runs under a category (via `delegate_simulation` with `category`), the category model overrides the agent's default.

## Per-Agent Overrides

Override any agent's model in `config.json`:

```json
{
  "agents": {
    "simulation-engineer": {
      "model": "anthropic/claude-opus-4-6"
    },
    "worker": {
      "model": "openai/gpt-5-mini"
    }
  }
}
```

## LLM Client

`LLMClient` in `ai_physicist/shared/llm_client.py` wraps litellm:

```python
class LLMClient:
    def chat_completion(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.1,
        max_tokens: int = 16384,
    ) -> dict[str, Any]:
```

Parameters:
- `temperature`: Agent-specific, default `0.1` (low for deterministic physics work).
- `max_tokens`: `16384` for all agents.
- `tools`: JSON schema array for tool-use calls.

The client handles provider-specific quirks transparently via litellm's adapter layer.

## API Key Configuration

litellm reads API keys from environment variables:

```bash
export ANTHROPIC_API_KEY="sk-ant-..."
export OPENAI_API_KEY="sk-..."
export GOOGLE_API_KEY="..."
```

See [litellm documentation](https://docs.litellm.ai/) for provider-specific setup.

## Error Handling

If an LLM call fails, the client returns a structured error:

```python
{"content": f"LLM call failed: {e}", "error": str(e)}
```

The agent loop treats this as a tool-like response and lets the LLM decide how to proceed (retry with different parameters, report the error, etc.).
