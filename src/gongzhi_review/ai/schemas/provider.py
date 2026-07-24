from __future__ import annotations

from pydantic import BaseModel


class ProviderMetadata(BaseModel):
    provider: str
    fallback_used: bool = False
    raw_error: str | None = None
    model: str | None = None
    modality: str = "text"


class ProviderStatus(BaseModel):
    provider: str
    configured_provider: str
    text_provider: str
    vision_provider: str
    fallback_used: bool = False
    fallback_reason: str | None = None
