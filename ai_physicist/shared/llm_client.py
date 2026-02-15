"""LLM client wrapping litellm for multi-model agent execution.

Provides a consistent interface for calling any LLM provider (Anthropic,
OpenAI, Google, etc.) with tool use support. Handles model discovery,
tool-use loops, and response parsing.
"""

from __future__ import annotations

import json
from typing import Any

from ai_physicist.shared.logger import log

try:
    import litellm

    litellm.suppress_debug_info = True
    _LITELLM_AVAILABLE = True
except ImportError:
    _LITELLM_AVAILABLE = False


def discover_available_models() -> frozenset[str]:
    """Query litellm for all configured models across providers."""
    if not _LITELLM_AVAILABLE:
        return _fallback_models()
    try:
        models = litellm.model_list or []
        if not models:
            models = list(litellm.models_by_provider.get("openai", []))
            models += list(litellm.models_by_provider.get("anthropic", []))
            models += list(litellm.models_by_provider.get("gemini", []))
        return frozenset(models) if models else _fallback_models()
    except Exception:
        return _fallback_models()


def _fallback_models() -> frozenset[str]:
    return frozenset(
        {
            "openai/gpt-5.3-codex",
            "openai/gpt-5.2",
            "openai/gpt-5-mini",
            "openai/gpt-5-nano",
            "anthropic/claude-opus-4-6",
            "anthropic/claude-sonnet-4-5",
            "anthropic/claude-haiku-4-5",
            "google/gemini-3-pro",
            "google/gemini-3-flash",
        }
    )


def providers_from_models(models: frozenset[str]) -> tuple[str, ...]:
    """Extract unique provider names from model identifiers."""
    providers = sorted({m.split("/", 1)[0] for m in models if "/" in m})
    return tuple(providers)


class LLMClient:
    """Multi-model LLM client wrapping litellm."""

    def __init__(self, default_model: str = "anthropic/claude-sonnet-4-5") -> None:
        self._default_model = default_model
        if not _LITELLM_AVAILABLE:
            log("[llm-client] litellm not available, using stub mode")

    def chat_completion(
        self,
        messages: list[dict[str, Any]],
        *,
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        temperature: float = 0.1,
        max_tokens: int = 16384,
    ) -> dict[str, Any]:
        """Send a chat completion request through litellm.

        Returns the raw response dict with 'content' and optionally 'tool_calls'.
        """
        effective_model = model or self._default_model

        if not _LITELLM_AVAILABLE:
            return self._stub_response(messages, effective_model)

        kwargs: dict[str, Any] = {
            "model": effective_model,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if tools:
            kwargs["tools"] = tools

        try:
            response = litellm.completion(**kwargs)
            choice = response.choices[0]
            result: dict[str, Any] = {"content": choice.message.content or ""}

            if choice.message.tool_calls:
                result["tool_calls"] = [
                    {
                        "id": tc.id,
                        "type": "function",
                        "function": {
                            "name": tc.function.name,
                            "arguments": tc.function.arguments,
                        },
                    }
                    for tc in choice.message.tool_calls
                ]

            result["model"] = getattr(response, "model", effective_model)
            result["usage"] = {
                "prompt_tokens": getattr(response.usage, "prompt_tokens", 0),
                "completion_tokens": getattr(response.usage, "completion_tokens", 0),
            }
            return result
        except Exception as e:
            log("[llm-client] completion failed", {"model": effective_model, "error": str(e)})
            return {"content": f"LLM call failed: {e}", "error": str(e)}

    def run_agent_loop(
        self,
        system_prompt: str,
        user_message: str,
        *,
        model: str | None = None,
        tools: list[dict[str, Any]] | None = None,
        tool_executor: Any | None = None,
        temperature: float = 0.1,
        max_turns: int = 20,
        session_id: str = "main",
    ) -> str:
        """Run a full agent loop: system prompt -> LLM -> tool calls -> execute -> repeat.

        Returns the final text response from the agent.
        """
        messages: list[dict[str, Any]] = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_message},
        ]

        for turn in range(max_turns):
            response = self.chat_completion(
                messages, model=model, tools=tools, temperature=temperature
            )

            if "error" in response:
                return response["content"]

            tool_calls = response.get("tool_calls")
            if not tool_calls or not tool_executor:
                return response.get("content", "")

            # Append assistant message with tool calls
            # content must be None (not "") when tool_calls are present for Anthropic
            assistant_content = response.get("content") or None
            messages.append({
                "role": "assistant",
                "content": assistant_content,
                "tool_calls": tool_calls,
            })

            # Execute each tool call and append results
            for tc in tool_calls:
                fn_name = tc["function"]["name"]
                try:
                    fn_args = json.loads(tc["function"]["arguments"])
                except (json.JSONDecodeError, KeyError):
                    fn_args = {}

                log("[llm-client] tool call", {"turn": turn + 1, "tool": fn_name})

                try:
                    result = tool_executor(fn_name, fn_args, session_id)
                except Exception as e:
                    result = f"Tool execution error: {e}"

                result_str = str(result)
                result_preview = result_str[:200] + "..." if len(result_str) > 200 else result_str
                log("[llm-client] tool result", {"tool": fn_name, "preview": result_preview})

                messages.append({
                    "role": "tool",
                    "tool_call_id": tc["id"],
                    "content": result_str,
                })

            log("[llm-client] agent turn", {"turn": turn + 1, "tool_calls": len(tool_calls)})

        # Loop exhausted — return whatever content we have, or a clear message
        final_content = response.get("content", "") if response else ""
        if not final_content:
            final_content = "[Agent reached maximum turns without producing a final answer]"
        return final_content

    @staticmethod
    def _stub_response(messages: list[dict[str, Any]], model: str) -> dict[str, Any]:
        """Return a stub response when litellm is not available."""
        user_msg = next((m["content"] for m in reversed(messages) if m["role"] == "user"), "")
        return {
            "content": (
                f"[Stub mode — litellm not configured]\n"
                f"Model: {model}\n"
                f"User message: {user_msg[:200]}\n\n"
                "To enable real LLM calls, configure API keys:\n"
                "  export ANTHROPIC_API_KEY=...\n"
                "  export OPENAI_API_KEY=...\n"
            ),
            "model": model,
            "usage": {"prompt_tokens": 0, "completion_tokens": 0},
        }
