from __future__ import annotations

from gongzhi_review.ai.providers import BaseProvider, MockProvider, OllamaProvider, OpenAICompatibleProvider
from gongzhi_review.ai.schemas import ProviderStatus
from gongzhi_review.ai.settings import load_provider_settings


def _provider_from_name(name: str, *, modality: str = "text") -> BaseProvider:
    settings = load_provider_settings()
    timeout = settings.vision_timeout_seconds if modality == "vision" else settings.text_timeout_seconds
    max_retries = settings.vision_max_retries if modality == "vision" else settings.text_max_retries
    if name == "openai":
        return OpenAICompatibleProvider(
            base_url=settings.openai_base_url,
            api_key=settings.openai_api_key,
            model=settings.openai_text_model,
            vision_model=settings.openai_vision_model,
            timeout=timeout,
            max_retries=max_retries,
        )
    if name == "ollama":
        return OllamaProvider(
            base_url=settings.ollama_base_url,
            model=settings.ollama_text_model,
            vision_model=settings.ollama_vision_model,
            timeout=timeout,
            max_retries=max_retries,
        )
    return MockProvider()


def configured_text_provider_name() -> str:
    return load_provider_settings().text_provider


def configured_vision_provider_name() -> str:
    return load_provider_settings().vision_provider


def get_text_provider() -> BaseProvider:
    return _provider_from_name(configured_text_provider_name(), modality="text")


def get_vision_provider() -> BaseProvider:
    provider = _provider_from_name(configured_vision_provider_name(), modality="vision")
    return provider if provider.supports_vision else MockProvider()


def get_provider_status() -> ProviderStatus:
    text_name = configured_text_provider_name()
    vision_name = configured_vision_provider_name()
    settings = load_provider_settings()
    missing: list[str] = []
    effective = text_name
    if text_name == "openai" or vision_name == "openai":
        if not settings.openai_base_url.strip():
            missing.append("OPENAI_BASE_URL")
        if not settings.openai_api_key.strip():
            missing.append("OPENAI_API_KEY")
    if missing:
        return ProviderStatus(
            provider="mock",
            configured_provider=text_name,
            text_provider="mock",
            vision_provider="mock" if vision_name == text_name else vision_name,
            fallback_used=True,
            fallback_reason=f"Missing configuration: {', '.join(missing)}",
        )
    if text_name not in {"mock", "openai", "ollama"}:
        effective = "mock"
    return ProviderStatus(
        provider=effective,
        configured_provider=text_name,
        text_provider=effective,
        vision_provider=vision_name if vision_name in {"mock", "openai", "ollama"} else "mock",
    )
