from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from .provider import ProviderMetadata


class RegionVerification(BaseModel):
    verdict: Literal["supports_issue", "contradicts_issue", "uncertain"]
    confidence: float = Field(ge=0, le=1)
    observations: list[str] = Field(default_factory=list)
    recommendation: str
    metadata: ProviderMetadata
