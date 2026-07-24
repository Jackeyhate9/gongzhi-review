from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel


ProviderName = Literal["mock", "openai", "ollama"]
SETTINGS_PATH = Path("artifacts") / "provider_settings.json"


class ProviderSettings(BaseModel):
    text_provider: ProviderName = "mock"
    vision_provider: ProviderName = "mock"
    openai_base_url: str = ""
    openai_api_key: str = ""
    openai_text_model: str = "gpt-4o-mini"
    openai_vision_model: str = "gpt-4o-mini"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_text_model: str = "llama3.1"
    ollama_vision_model: str = "llama3.1"
    text_timeout_seconds: int = 180
    vision_timeout_seconds: int = 240
    text_max_retries: int = 1
    vision_max_retries: int = 1


class ProviderSettingsUpdate(BaseModel):
    text_provider: ProviderName | None = None
    vision_provider: ProviderName | None = None
    openai_base_url: str | None = None
    openai_api_key: str | None = None
    openai_text_model: str | None = None
    openai_vision_model: str | None = None
    ollama_base_url: str | None = None
    ollama_text_model: str | None = None
    ollama_vision_model: str | None = None
    text_timeout_seconds: int | None = None
    vision_timeout_seconds: int | None = None
    text_max_retries: int | None = None
    vision_max_retries: int | None = None
    clear_openai_api_key: bool = False


def env_settings() -> ProviderSettings:
    text_provider = (os.getenv("LLM_PROVIDER") or os.getenv("TEXT_PROVIDER") or "mock").strip().lower() or "mock"
    vision_provider = (os.getenv("VLM_PROVIDER") or os.getenv("VISION_PROVIDER") or text_provider).strip().lower() or "mock"
    return ProviderSettings(
        text_provider=text_provider if text_provider in {"mock", "openai", "ollama"} else "mock",
        vision_provider=vision_provider if vision_provider in {"mock", "openai", "ollama"} else "mock",
        openai_base_url=os.getenv("OPENAI_BASE_URL", "").strip(),
        openai_api_key=os.getenv("OPENAI_API_KEY", "").strip(),
        openai_text_model=(os.getenv("OPENAI_TEXT_MODEL") or os.getenv("TEXT_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini").strip(),
        openai_vision_model=(os.getenv("OPENAI_VISION_MODEL") or os.getenv("VISION_MODEL") or os.getenv("OPENAI_MODEL") or "gpt-4o-mini").strip(),
        ollama_base_url=(os.getenv("OLLAMA_BASE_URL") or os.getenv("TEXT_BASE_URL") or os.getenv("VISION_BASE_URL") or "http://127.0.0.1:11434").strip(),
        ollama_text_model=(os.getenv("OLLAMA_TEXT_MODEL") or os.getenv("TEXT_MODEL") or os.getenv("OLLAMA_MODEL") or "llama3.1").strip(),
        ollama_vision_model=(os.getenv("OLLAMA_VISION_MODEL") or os.getenv("VISION_MODEL") or os.getenv("OLLAMA_MODEL") or "llama3.1").strip(),
        text_timeout_seconds=_int_env("TEXT_TIMEOUT_SECONDS", 180),
        vision_timeout_seconds=_int_env("VISION_TIMEOUT_SECONDS", 240),
        text_max_retries=_int_env("TEXT_MAX_RETRIES", 1),
        vision_max_retries=_int_env("VISION_MAX_RETRIES", 1),
    )


def load_provider_settings() -> ProviderSettings:
    settings = env_settings()
    if SETTINGS_PATH.exists():
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        settings = settings.model_copy(update={k: v for k, v in data.items() if v is not None})
    env = env_settings()
    env_overrides = {}
    provider_env_present = bool(os.getenv("LLM_PROVIDER") or os.getenv("TEXT_PROVIDER") or os.getenv("VLM_PROVIDER") or os.getenv("VISION_PROVIDER"))
    if os.getenv("LLM_PROVIDER") or os.getenv("TEXT_PROVIDER"):
        env_overrides["text_provider"] = env.text_provider
    if os.getenv("VLM_PROVIDER") or os.getenv("VISION_PROVIDER"):
        env_overrides["vision_provider"] = env.vision_provider
    for field, names in {
        "openai_base_url": ["OPENAI_BASE_URL"],
        "openai_api_key": ["OPENAI_API_KEY"],
        "openai_text_model": ["OPENAI_TEXT_MODEL", "OPENAI_MODEL"],
        "openai_vision_model": ["OPENAI_VISION_MODEL"],
        "ollama_base_url": ["OLLAMA_BASE_URL", "TEXT_BASE_URL", "VISION_BASE_URL"],
        "ollama_text_model": ["OLLAMA_TEXT_MODEL", "TEXT_MODEL", "OLLAMA_MODEL"],
        "ollama_vision_model": ["OLLAMA_VISION_MODEL", "VISION_MODEL"],
        "text_timeout_seconds": ["TEXT_TIMEOUT_SECONDS"],
        "vision_timeout_seconds": ["VISION_TIMEOUT_SECONDS"],
        "text_max_retries": ["TEXT_MAX_RETRIES"],
        "vision_max_retries": ["VISION_MAX_RETRIES"],
    }.items():
        if provider_env_present or any(os.getenv(name) is not None for name in names):
            env_overrides[field] = getattr(env, field)
    if env_overrides:
        settings = settings.model_copy(update=env_overrides)
    return settings


def save_provider_settings(update: ProviderSettingsUpdate) -> ProviderSettings:
    current = load_provider_settings()
    data = update.model_dump(exclude_unset=True)
    clear_key = bool(data.pop("clear_openai_api_key", False))
    if clear_key:
        data["openai_api_key"] = ""
    elif data.get("openai_api_key") == "":
        data.pop("openai_api_key")
    next_settings = current.model_copy(update=data)
    SETTINGS_PATH.parent.mkdir(parents=True, exist_ok=True)
    SETTINGS_PATH.write_text(next_settings.model_dump_json(indent=2), encoding="utf-8")
    return next_settings


def public_provider_settings(settings: ProviderSettings | None = None) -> dict[str, object]:
    current = settings or load_provider_settings()
    data = current.model_dump()
    data.pop("openai_api_key", None)
    data["openai_api_key_configured"] = bool(current.openai_api_key)
    return data


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default
