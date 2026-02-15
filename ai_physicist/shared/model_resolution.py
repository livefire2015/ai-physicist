from __future__ import annotations

from dataclasses import dataclass

from .logger import log
from .model_requirements import FallbackEntry


@dataclass(frozen=True)
class ModelResolutionResult:
    model: str
    provenance: str
    variant: str | None = None


@dataclass(frozen=True)
class ModelResolutionRequest:
    ui_selected_model: str | None = None
    user_model: str | None = None
    category_default_model: str | None = None
    fallback_chain: tuple[FallbackEntry, ...] = ()
    available_models: frozenset[str] = frozenset()
    connected_providers: tuple[str, ...] = ()
    system_default_model: str | None = None


def _normalize(model: str | None) -> str | None:
    if model is None:
        return None
    normalized = model.strip()
    return normalized or None


def _fuzzy_match(requested: str, available_models: frozenset[str]) -> str | None:
    normalized = requested.lower()
    for model in available_models:
        if model.lower() == normalized:
            return model
    if "/" in normalized:
        provider, model_name = normalized.split("/", 1)
        for model in available_models:
            lower = model.lower()
            if lower.endswith(f"/{model_name}") and lower.startswith(f"{provider}/"):
                return model
    else:
        for model in available_models:
            if model.lower().endswith(f"/{normalized}"):
                return model
    return None


def resolve_model_pipeline(request: ModelResolutionRequest) -> ModelResolutionResult | None:
    ui_model = _normalize(request.ui_selected_model)
    if ui_model:
        log("Model resolved via UI selection", {"model": ui_model})
        return ModelResolutionResult(ui_model, "override")

    user_model = _normalize(request.user_model)
    if user_model:
        log("Model resolved via explicit override", {"model": user_model})
        return ModelResolutionResult(user_model, "override")

    category_model = _normalize(request.category_default_model)
    if category_model:
        if request.available_models:
            category_match = _fuzzy_match(category_model, request.available_models)
            if category_match:
                log("Model resolved via category default", {"requested": category_model, "match": category_match})
                return ModelResolutionResult(category_match, "category-default")
        elif "/" in category_model:
            provider = category_model.split("/", 1)[0]
            if provider in request.connected_providers:
                return ModelResolutionResult(category_model, "category-default")

    if request.fallback_chain:
        if request.available_models:
            for entry in request.fallback_chain:
                for provider in entry.providers:
                    full_model = f"{provider}/{entry.model}"
                    match = _fuzzy_match(full_model, request.available_models)
                    if match:
                        log("Model resolved via fallback chain", {"model": match, "variant": entry.variant})
                        return ModelResolutionResult(match, "provider-fallback", entry.variant)
                cross_provider_match = _fuzzy_match(entry.model, request.available_models)
                if cross_provider_match:
                    return ModelResolutionResult(cross_provider_match, "provider-fallback", entry.variant)
        else:
            connected = set(request.connected_providers)
            for entry in request.fallback_chain:
                provider = next((candidate for candidate in entry.providers if candidate in connected), None)
                if provider:
                    return ModelResolutionResult(f"{provider}/{entry.model}", "provider-fallback", entry.variant)

    system_default = _normalize(request.system_default_model)
    if system_default:
        return ModelResolutionResult(system_default, "system-default")

    return None
