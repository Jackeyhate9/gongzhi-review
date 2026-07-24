from __future__ import annotations

from pydantic import BaseModel, Field

from .provider import ProviderMetadata


class TitleBlockExtraction(BaseModel):
    title: str | None = None
    sheet_number: str | None = None
    scale: str | None = None
    version: str | None = None
    confidence: float = Field(ge=0, le=1)
    reason: str
    metadata: ProviderMetadata
