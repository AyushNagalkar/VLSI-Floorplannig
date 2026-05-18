from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

from src.ai.base import FloorplanAIProvider, OpenAICompatibleProvider
from src.ai.gemini import GeminiProvider


CONFIG_PATH = Path(__file__).resolve().parent.parent.parent / "config" / "providers.yaml"
APP_ROOT = CONFIG_PATH.parent.parent
DEFAULT_PROVIDER = "gemini"
REMOVED_PROVIDERS = frozenset({"rule_based", "openai", "chatgpt"})

load_dotenv(APP_ROOT / ".env")


def _load_config() -> dict:
    with CONFIG_PATH.open(encoding="utf-8") as handle:
        return yaml.safe_load(handle)


def _resolve_api_key(spec: dict) -> str:
    if spec.get("api_key"):
        return str(spec["api_key"])
    api_key_env = spec.get("api_key_env", "")
    if api_key_env:
        return os.environ.get(api_key_env, "")
    return ""


def _build_provider(name: str, spec: dict) -> FloorplanAIProvider:
    provider_type = spec.get("type")

    if provider_type == "gemini":
        api_key = _resolve_api_key(spec)
        if not api_key:
            raise RuntimeError(
                f"Gemini API key missing. Set {spec.get('api_key_env', 'GEMINI_API_KEY')} in .env"
            )
        return GeminiProvider(
            name=name,
            model=spec["model"],
            api_key=api_key,
            base_url=spec.get("base_url", "https://generativelanguage.googleapis.com/v1beta"),
        )

    if provider_type == "openai_compatible":
        api_key = _resolve_api_key(spec)
        if not api_key:
            raise RuntimeError(
                f"API key missing for provider '{name}'. "
                f"Set {spec.get('api_key_env')} in .env"
            )
        return OpenAICompatibleProvider(
            name=name,
            base_url=spec["base_url"],
            model=spec["model"],
            api_key=api_key,
            extra_headers=spec.get("extra_headers"),
        )

    raise ValueError(f"Unsupported provider type: {provider_type}")


def _normalize_provider_name(name: str | None) -> str:
    chosen = (name or DEFAULT_PROVIDER).strip().lower()
    if chosen in REMOVED_PROVIDERS:
        return DEFAULT_PROVIDER
    return chosen


def get_provider(name: str | None = None) -> FloorplanAIProvider:
    config = _load_config()
    provider_name = _normalize_provider_name(name or config.get("active_provider", DEFAULT_PROVIDER))
    providers = config.get("providers", {})

    if provider_name not in providers:
        raise ValueError(
            f"Unknown AI provider: {provider_name}. Available: {', '.join(providers)}"
        )

    return _build_provider(provider_name, providers[provider_name])


def list_providers() -> list[dict]:
    config = _load_config()
    active = config.get("active_provider", DEFAULT_PROVIDER)
    providers = config.get("providers", {})
    return [
        {
            "name": name,
            "type": spec.get("type"),
            "active": name == active,
            "model": spec.get("model"),
        }
        for name, spec in providers.items()
    ]
