from __future__ import annotations

from pydantic import BaseModel

from .provider import ProviderMetadata


class ReportNarrative(BaseModel):
    summary: str
    metadata: ProviderMetadata
